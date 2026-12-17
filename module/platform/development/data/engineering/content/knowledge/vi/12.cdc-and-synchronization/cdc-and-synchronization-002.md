# Thiết kế snapshot ban đầu kết hợp với tiếp nhận thay đổi

Khi bắt đầu đồng bộ một bảng đang được sử dụng, chỉ đọc lịch sử thay đổi có thể thiếu những hàng đã tồn tại từ trước. Chỉ quét toàn bộ bảng lại bỏ lỡ các thay đổi xảy ra trong hoặc sau lần quét. Một pipeline CDC cần kết hợp hai phần: trạng thái nền từ snapshot và các thay đổi nối tiếp trạng thái đó.

Khó khăn nằm ở điểm nối. Nếu snapshot và luồng thay đổi không chia sẻ một ranh giới có ý nghĩa, dữ liệu có thể bị thiếu, áp dụng hai lần hoặc quay về phiên bản cũ. Bài học này trình bày cách thiết kế quá trình khởi tạo đồng bộ cho kho dữ liệu và lakehouse, bao gồm tính nhất quán, lưu tiến độ, phục hồi và chuyển sang xử lý liên tục.

Sau bài học, bạn có thể:

- Giải thích snapshot ban đầu cung cấp gì và không cung cấp gì.
- Chọn ranh giới snapshot–CDC dựa trên khả năng của nguồn.
- Thiết kế vùng staging, journal thay đổi và checkpoint bền vững.
- Ngăn snapshot cũ ghi đè update mới hoặc khôi phục hàng đã xóa.
- Đặt điều kiện chuyển từ bootstrap sang đồng bộ liên tục.
- Kiểm thử lỗi giữa các giai đoạn và đối soát tại cùng một mốc dữ liệu.

## 1. Snapshot là trạng thái nền, CDC là chuỗi chuyển trạng thái

Snapshot ban đầu là biểu diễn các hàng trong phạm vi được chọn tại một trạng thái nhất quán của nguồn. CDC cung cấp thông tin thay đổi để đưa trạng thái nền ấy tiến tới một trạng thái sau.

Có thể mô tả mục tiêu bằng công thức:

```text
Trạng thái đích tại H
    = áp dụng các thay đổi cần thiết đến H
      lên snapshot tương thích tại C
```

Ở đây:

- `C` là ranh giới nhất quán của quá trình khởi tạo.
- `H` là mốc đã bắt kịp và được công nhận ở đích.
- Cách diễn giải vị trí, transaction và khoảng thay đổi phụ thuộc nguồn/connector.

Snapshot không phải bản sao toàn bộ lịch sử. Một hàng hiện tại chỉ cho biết trạng thái tại snapshot, không phục hồi được mọi lần sửa trước đó. Nếu đích cần lịch sử sự kiện nghiệp vụ từ trước bootstrap, cần một nguồn lịch sử khác hoặc thừa nhận giới hạn dữ liệu.

Bản ghi snapshot cũng không đồng nghĩa với một thao tác tạo mới vừa xảy ra trong nghiệp vụ. Nếu downstream gửi thông báo, trừ tiền hoặc kích hoạt hành động khi nhận “insert”, phải phân biệt dữ liệu khởi tạo với sự kiện thay đổi thực sự.

Ví dụ Debezium PostgreSQL mô tả quá trình snapshot tạo các bản ghi `READ`, ghi nhận mốc log và chuyển sang streaming theo workflow của connector. Cần chọn chế độ và isolation phù hợp thay vì coi mọi chế độ snapshot đều có cùng mức bảo đảm. [Debezium PostgreSQL: Snapshots](https://debezium.io/documentation/reference/stable/connectors/postgresql.html#postgresql-snapshots)

## 2. Vì sao “quét xong rồi đọc thay đổi từ bây giờ” bị hở?

Giả sử quét bảng bắt đầu lúc 10:00, kết thúc lúc 10:20 và CDC chỉ được bắt đầu từ 10:20. Một hàng được đọc lúc 10:01 rồi cập nhật lúc 10:05 sẽ giữ giá trị cũ ở đích. Update không có trong phần snapshot đã đọc, còn log bắt đầu quá muộn để thấy nó.

Đảo thứ tự một cách ngây thơ cũng chưa đủ. Nếu streaming đã ghi update mới vào đích, sau đó một hàng snapshot cũ đến muộn có thể ghi đè update đó.

```text
Thời gian nhận ở đích:

CDC update: A = 12
    ↓
Snapshot cũ: A = 10
    ↓
Ghi đè theo thứ tự đến → đích lùi về A = 10
```

Với delete, lỗi còn khó nhận ra: CDC xóa B, nhưng snapshot B đến sau lại tạo B trở lại. Việc dùng `UPSERT` không tự biết dữ liệu nào cũ hơn.

Những cách không đủ để tạo ranh giới nhất quán gồm:

- Lưu timestamp ứng dụng trước/sau khi quét.
- Lấy `MAX(updated_at)` của bảng làm vị trí CDC.
- Dùng ID lớn nhất làm bằng chứng đã thấy mọi update hoặc delete.
- Bật polling sau khi quét mà không có cơ chế giữ thay đổi trong khoảng quét.
- Chọn bản ghi có thời gian ingest mới nhất, dù nó mang trạng thái nguồn cũ.

Timestamp nghiệp vụ, thứ tự khóa, thời điểm nhận và thứ tự thay đổi trong log là những khái niệm khác nhau.

## 3. Hợp đồng cần có giữa snapshot và nguồn thay đổi

Thiết kế phải bắt đầu từ khả năng của hệ nguồn, không từ tên công cụ xử lý ở đích.

Một adapter bootstrap đáng tin cậy cần cung cấp hoặc phối hợp được:

| Khả năng | Câu hỏi phải trả lời |
|---|---|
| Read view nhất quán | Các truy vấn snapshot cùng nhìn một trạng thái nào? |
| Ranh giới thay đổi | Vị trí/token nào nối read view với CDC? |
| Transaction | Transaction đang mở tại ranh giới được xử lý thế nào? |
| Giữ log | Những thay đổi chưa tiêu thụ được giữ bao lâu, bằng cơ chế gì? |
| Tiếp tục sau lỗi | Token nào còn hợp lệ sau restart hoặc failover? |
| Schema | Schema nào diễn giải snapshot và từng nhóm thay đổi? |
| Khóa và delete | Có đủ thông tin định danh hàng khi cập nhật/xóa không? |
| Phạm vi | Bảng, cột và bộ lọc của snapshot có khớp với CDC không? |

Trong mô hình minh họa của bài, giả sử adapter tạo một *consistent cut* `C` với hợp đồng:

1. Snapshot phản ánh đúng trạng thái đã được xác định tại `C`.
2. Luồng nối tiếp chứa đầy đủ thay đổi committed cần áp dụng sau trạng thái đó.
3. Ranh giới transaction và thứ tự cần thiết được bảo toàn hoặc có đủ metadata để tái lập.
4. Có thể replay mà không tạo tác dụng phụ lặp ở đích.

Đây là hợp đồng trừu tượng để lập luận. Một LSN, binlog offset hoặc token ngoài đời không tự có đầy đủ ý nghĩa ấy nếu bị lấy rời khỏi cơ chế snapshot của nguồn.

Chẳng hạn PostgreSQL có cơ chế exported snapshot gắn với việc tạo logical replication slot qua streaming replication interface. Tài liệu mô tả có thể dùng snapshot đó để đọc trạng thái nền rồi tiếp tục bằng stream của slot mà không mất thay đổi. Không thay cơ chế này bằng hai thao tác đọc snapshot và lấy log position độc lập tùy ý. [PostgreSQL: Exported Snapshots](https://www.postgresql.org/docs/current/logicaldecoding-explanation.html#LOGICALDECODING-EXPORTED-SNAPSHOTS)

### Transaction bắt đầu trước nhưng commit sau ranh giới

Một transaction có thể bắt đầu trước `C`, sửa hàng trong lúc snapshot chạy và commit sau `C`. Snapshot nhất quán có thể chưa thấy những sửa đổi đó, nhưng CDC nối tiếp phải đưa chúng tới đích.

Vì vậy, không tự loại transaction chỉ vì thời điểm bắt đầu nhỏ hơn thời gian snapshot. Connector phải xử lý thông tin transaction và vị trí log cần thiết theo giao thức nguồn. Vị trí bắt đầu đọc vật lý có thể khác mốc logic dùng để mô tả snapshot.

## 4. Ví dụ xuyên suốt: đồng bộ bảng tồn kho

Tình huống sau là ví dụ học tập độc lập. Nguồn chỉ có một miền thứ tự committed, các khóa SKU ổn định và CDC cung cấp after-image đầy đủ cho insert/update.

Dùng các mốc số `100`, `101`… làm thứ tự commit minh họa. Chúng không phải LSN thật, timestamp hay số thứ tự chung cho mọi cơ sở dữ liệu.

Snapshot tại `C=100`:

| SKU | quantity |
|---|---:|
| A | 10 |
| B | 20 |
| C | 30 |

Trong khi snapshot đang được quét và ghi staging, nguồn tiếp tục thay đổi:

| Mốc committed | Transaction | Thay đổi |
|---:|---|---|
| 101 | T101 | Update A: 10 → 12 |
| 102 | T102 | Delete B |
| 103 | T103 | Insert D với quantity 7 |
| 104 | T104 | Update A: 12 → 11 và C: 30 → 29 trong cùng transaction |

Kết quả tại `H=103` phải là:

| SKU | quantity |
|---|---:|
| A | 12 |
| C | 30 |
| D | 7 |

Có ba hàng, tổng quantity 49. Sau khi áp dụng đầy đủ transaction 104, còn A=11, C=29, D=7, tổng 47.

Chỉ so số hàng không đủ: snapshot ban đầu cũng có ba hàng nhưng gồm B thay vì D và A còn giá trị cũ. So tổng cũng chưa chỉ ra chính xác SKU nào sai; cần đối chiếu khóa và giá trị khi điều tra.

Nếu snapshot B được đưa vào đích sau delete 102 mà không có quy tắc thứ tự, B sẽ bị “hồi sinh”. Nếu chỉ áp dụng một nửa transaction 104 rồi công bố, người đọc có thể thấy một trạng thái chưa tương ứng với transaction nguồn đã hoàn tất.

## 5. Hai cách giữ phần thay đổi trong lúc snapshot

Có hai hướng phổ biến, tùy nguồn và connector.

### Giữ log tại nguồn rồi đọc tiếp

Nguồn/connector giữ các thay đổi từ ranh giới cần thiết. Sau khi snapshot hoàn tất, connector bắt đầu hoặc tiếp tục streaming từ vị trí đã phối hợp.

Cách này không đòi mọi sự kiện phải được đẩy vào một journal ngoài ngay trong lúc quét, nhưng log tại nguồn phải còn khả dụng. Snapshot kéo dài hoặc consumer chậm có thể làm tài nguyên giữ log tăng.

### Thu thập song song vào journal bền vững

CDC reader tiếp nhận thay đổi trong khi snapshot đang chạy, ghi vào journal như một log trung gian hoặc vùng raw có commit rõ ràng. Sau đó materializer dùng snapshot làm nền và đọc journal để bắt kịp.

```text
                 ┌→ Snapshot chunks → staging generation ─┐
Nguồn + cut C ────┤                                        ├→ trạng thái tại H
                 └→ CDC capture → durable journal ─────────┘
```

Journal phải đủ bền để phục hồi sau lỗi. Một queue chỉ ở RAM không thay thế cơ chế giữ lịch sử khi tiến trình dừng. Nếu gửi xác nhận cho nguồn rằng đã nhận an toàn, phải hiểu dữ liệu đã bền ở lớp nào và có thể replay từ đó hay chưa.

Hai cách có thể được kết hợp. Điều kiện cốt lõi là không có khoảng thay đổi nào bị giải phóng ở nguồn trước khi đã có một bản sao bền vững, đủ thông tin để tiếp tục pipeline.

Trong PostgreSQL, replication slot có thể giữ tài nguyên cần thiết ngay cả khi consumer không kết nối. Tài liệu cũng nêu khả năng lặp lại thay đổi sau crash, nên phía nhận cần xử lý replay an toàn. [PostgreSQL: Replication Slots](https://www.postgresql.org/docs/current/logicaldecoding-explanation.html#LOGICALDECODING-REPLICATION-SLOTS)

## 6. Quy trình bootstrap dùng staging và journal

Thiết kế minh họa chọn cách tách snapshot với áp dụng CDC để tránh ghi đè theo thứ tự đến.

### Bước 1 — Tạo thế hệ đích mới

Sinh `generation_id` cho lần bootstrap, chẳng hạn `inventory-g1`. Dữ liệu chưa hoàn chỉnh được ghi vào thế hệ này, tách khỏi phiên bản mà người dùng đang đọc.

Ghi nguồn, phạm vi bảng/cột, schema version, connector version, định danh lần chạy và trạng thái `PREPARING`. Nếu đang thay thế một dataset đã có, thế hệ cũ vẫn tiếp tục phục vụ cho đến cutover theo chính sách.

### Bước 2 — Phối hợp read view và CDC

Thông qua cơ chế được nguồn hỗ trợ, lấy read view nhất quán và token tiếp tục CDC tương thích. Ghi nhận cut, source identity/epoch và thông tin giữ lịch sử.

Không đóng read view hoặc giải phóng tài nguyên cần thiết chỉ vì đã lưu chuỗi snapshot ID vào metadata. Một token có tên chưa chắc còn dùng được khi transaction hoặc session sở hữu nó đã kết thúc.

### Bước 3 — Quét snapshot và thu nhận thay đổi

Đọc snapshot theo các chunk xác định, ghi vào staging. CDC được giữ tại nguồn hoặc capture vào journal theo thiết kế.

Đối với snapshot dùng chung read view, mọi worker/chunk phải thực sự nhìn cùng read view. Chỉ dùng cùng câu SQL hoặc cùng mức isolation ở các transaction độc lập chưa chứng minh chúng nhìn cùng một snapshot.

### Bước 4 — Công nhận snapshot hoàn chỉnh

Kiểm tra mọi bảng/chunk trong phạm vi đều hoàn tất, schema và khóa hợp lệ, file/partition đã được ghi bền theo giao thức đích. Ghi manifest snapshot cùng ranh giới `C`.

Không dùng “đã thấy hàng cuối của một chunk” làm bằng chứng cả snapshot hoàn tất nếu còn chunk chưa xử lý. Snapshot của bảng rỗng cũng cần trạng thái hoàn tất, không chỉ biểu diễn bằng thiếu file.

### Bước 5 — Chọn mốc bắt kịp H

Chọn một mốc committed có thể xác nhận tính đầy đủ của tiền tố thay đổi đến đó. `H` phải phù hợp với ranh giới transaction và phạm vi thứ tự của nguồn.

“Đã nhận một event có vị trí lớn” không chứng minh mọi event trước đó đã được ghi hoặc áp dụng. Cần biết journal/capture đã có tiền tố đầy đủ đến `H`.

### Bước 6 — Áp dụng CDC lên nền snapshot

Cài trạng thái snapshot vào generation, sau đó áp dụng các thay đổi nối tiếp đến `H` theo semantics adapter cung cấp.

Trong mô hình `C=100`, áp dụng 101, 102, 103 để có trạng thái tại 103. Không cho các hàng snapshot đến muộn ghi lại trực tiếp vào trạng thái đã tiến qua 103.

### Bước 7 — Đối soát và công bố

Đối chiếu tại cùng mốc `H`, xác nhận trạng thái và checkpoint đích khớp nhau. Công bố generation/snapshot commit ở mốc đó bằng cơ chế chuyển tham chiếu hoặc giao dịch phù hợp.

Không so đích tại 103 với nguồn đã tiếp tục đến 104 rồi tự kết luận pipeline thiếu update. Muốn so chính xác cần nguồn tham chiếu tại cùng cut, khả năng đọc as-of hoặc một đối chứng được xây từ cùng snapshot và log.

### Bước 8 — Tiếp tục đồng bộ liên tục

Sau cutover, consumer tiếp tục từ vị trí chưa áp dụng sau `H`, theo giao thức nguồn/journal. Checkpoint và trạng thái đích phải được cập nhật nhất quán để replay sau lỗi không tạo sai dữ liệu.

Một sự kiện mới tới trong lúc cutover không được rơi vào khoảng trống giữa consumer bootstrap và consumer streaming. Có thể giữ cùng consumer với chế độ chuyển pha, hoặc bàn giao offset có kiểm soát; phải xác định ai sở hữu từng đoạn tiến độ.

## 7. Mã giả điều phối: thể hiện rõ các cam kết

Đoạn sau là mã giả kiến trúc, không phải API của một thư viện cụ thể. Các hàm nguồn phải được triển khai bằng giao thức snapshot/CDC tương ứng; tên hàm không tự tạo ra tính nhất quán.

```text
generation = target.create_unpublished_generation(scope)

bootstrap = source.open_coordinated_bootstrap(scope)
# bootstrap chứa read_view, cut, resume_token, source_identity/epoch

capture = journal.start_durable_capture(
    source=source,
    resume_token=bootstrap.resume_token
)

for chunk in source.scan_chunks(read_view=bootstrap.read_view):
    target.stage_snapshot_chunk(
        generation=generation,
        chunk=chunk,
        snapshot_cut=bootstrap.cut
    )
    control.record_chunk_commit(chunk.id, target.chunk_commit_ref)

target.validate_complete_snapshot(generation, expected_chunk_manifest)
control.mark_snapshot_complete(generation, bootstrap.cut)

H = capture.choose_complete_committed_frontier()
# Không chỉ lấy MAX(position) của những event tình cờ đã nhận.

for transaction in journal.read_required_changes(
    after_snapshot=bootstrap,
    through=H
):
    target.atomic_apply_and_checkpoint(
        generation=generation,
        transaction=transaction,
        applied_frontier=transaction.complete_frontier
    )

target.validate_generation_at_frontier(generation, H)
publication = target.publish_generation_at_frontier(generation, H)
control.record_publication(publication)

stream_from_committed_frontier(generation, H, journal)
```

Có những điều kiện quan trọng ẩn sau mỗi bước:

- `scan_chunks` giữ semantics read view đã thỏa thuận.
- `record_chunk_commit` chỉ ghi hoàn tất sau khi dữ liệu chunk đã được commit ở staging.
- `choose_complete_committed_frontier` biết tính đầy đủ và ranh giới transaction.
- `atomic_apply_and_checkpoint` gắn tiến độ với trạng thái đích thực sự đã commit.
- `publish_generation_at_frontier` công bố một trạng thái có mốc tương ứng, không chỉ đổi một cờ metadata.
- `stream_from_committed_frontier` tiếp tục đúng đoạn chưa áp dụng, với khả năng replay nếu cần.

Nếu metadata và đích thuộc hai hệ thống không dùng chung transaction, lưu bằng chứng commit và có quy trình đối soát/phục hồi. Không coi hai lệnh ghi nối tiếp là một transaction nguyên tử.

Mã giả cũng cần cơ chế hủy, giám sát và giữ tài nguyên nguồn trong suốt thời gian cần thiết. Khi bootstrap bị hủy, không để replication slot hoặc snapshot transaction tồn tại vô thời hạn mà không có chủ sở hữu vận hành.

## 8. Tách các loại checkpoint và mốc hoàn tất

Một trường `last_offset` duy nhất thường không đủ mô tả pipeline nhiều tầng.

| Mốc | Ý nghĩa |
|---|---|
| Snapshot cut | Trạng thái nền và điểm nối CDC đã được phối hợp |
| Snapshot chunk progress | Chunk nào được quét/ghi thành công dưới read view hợp lệ |
| Captured frontier | Tiền tố thay đổi đã được ghi bền vào journal |
| Applied frontier | Tiền tố thay đổi đã commit vào trạng thái đích |
| Published frontier | Mốc trạng thái mà người đọc được phép sử dụng |
| Source acknowledgement | Mốc nguồn được thông báo có thể giải phóng theo hợp đồng |

Một ví dụ metadata tại lúc chuẩn bị cutover:

```json
{
  "bootstrap_id": "inventory-bootstrap-01",
  "generation_id": "inventory-g1",
  "source_id": "inventory-db.public.inventory",
  "source_epoch": "epoch-e1",
  "schema_version": "inventory/v1",
  "snapshot_cut": "p100",
  "snapshot_status": "COMPLETE",
  "captured_through": "p104",
  "applied_through": "p103",
  "published_through": null,
  "state": "VALIDATING"
}
```

Các token `p100`… trong JSON là ký hiệu của ví dụ, không phải định dạng vị trí của một sản phẩm cụ thể.

Ở thời điểm này, nhận tới 104 không có nghĩa đích đã phản ánh 104. Đích mới đủ đến 103 và chưa công bố generation mới. Sau xác nhận và cutover ở 103, có thể ghi `published_through=p103`; sau đó tiếp tục áp dụng transaction 104.

### Captured frontier phải là tiền tố đầy đủ

Nếu event 103 đã đến nhưng 102 chưa được lưu, không ghi `captured_through=103` như một cam kết đầy đủ. Có thể ghi một số đo “vị trí lớn nhất quan sát được”, nhưng nó không phải checkpoint an toàn.

Với nhiều partition hoặc shard, tiến độ có thể là một vector token, không phải một số toàn cục. Chỉ lấy giá trị lớn nhất giữa các partition không xác định được trạng thái nhất quán trên tất cả chúng.

### Xác nhận nguồn có thể khác tiến độ áp dụng

Nếu journal đã ghi bền và có đủ khả năng replay, kiến trúc có thể xác nhận nguồn đến captured frontier dù materializer chưa bắt kịp. Khi đó journal chịu trách nhiệm giữ dữ liệu còn cần.

Nếu chưa có tầng bền vững như vậy, xác nhận quá sớm có thể làm nguồn xóa lịch sử mà đích chưa có. Phải mô tả lớp nào là nơi giữ bằng chứng và điều kiện được phép giải phóng nó.

## 9. Quét snapshot theo chunk mà vẫn giữ đúng trạng thái

Chunk giúp giới hạn bộ nhớ, chia tải và theo dõi tiến độ. Nó không tự tạo tính nhất quán.

Một cách phân trang theo khóa trong read view đã phối hợp:

```sql
SELECT sku, quantity
FROM inventory
WHERE sku > :last_sku
ORDER BY sku
LIMIT :chunk_size;
```

Dấu `:` minh họa tham số bind; cú pháp thực tế tùy driver. Truy vấn phải chạy dưới read view mà thiết kế đã bảo đảm. Với khóa chuỗi, quy tắc so sánh/collation và ranh giới chunk cần thống nhất. Với khóa ghép, phải dùng thứ tự ghép đầy đủ.

So với `OFFSET` trên một bảng thay đổi liên tục, keyset pagination giúp mô tả ranh giới rõ hơn. Tuy nhiên, chỉ đổi `OFFSET` sang `WHERE key > last_key` mà không có snapshot hoặc protocol watermark vẫn chưa giải quyết thay đổi đồng thời.

Metadata chunk nên chứa:

- Bootstrap/generation và bảng nguồn.
- Read view/cut hoặc cửa sổ watermark tương ứng.
- Ranh giới khóa, quy ước bao gồm/loại trừ.
- Artifact/partition output và commit reference.
- Số hàng, schema, thống kê hoặc checksum phù hợp.
- Trạng thái hoàn tất và phiên xử lý.

Một chunk hoàn tất phải có bằng chứng dữ liệu tồn tại, không chỉ có cursor đã tiến. Nếu crash xảy ra sau ghi dữ liệu nhưng trước ghi tiến độ, retry chunk phải có định danh hoặc cơ chế thay thế an toàn để không nhân bản snapshot.

### Read view bị mất giữa chừng

Nếu snapshot transaction hoặc read view không còn hợp lệ, không tiếp tục các chunk còn lại bằng một snapshot mới rồi coi toàn bộ thuộc cùng cut cũ.

Có thể cần tạo generation/bootstrap mới, hoặc dùng cơ chế tiếp tục được nguồn/connector hỗ trợ và đã có protocol nhất quán riêng. Việc đã quét được 90% bảng không cho phép bỏ qua tính đúng của 10% còn lại.

### Khóa thay đổi hoặc phạm vi lọc thay đổi

Nếu khóa chính thay đổi, CDC phải mô tả đủ để loại khóa cũ và tạo/cập nhật khóa mới theo semantics nguồn. Không coi mọi update chỉ tác động một khóa đích cố định.

Nếu snapshot chỉ lấy các hàng thỏa một bộ lọc, luồng thay đổi phải xử lý cả việc hàng đi vào hoặc đi ra khỏi phạm vi. Chỉ lọc after-image rồi bỏ sự kiện không còn thỏa điều kiện có thể để lại hàng cũ ở đích.

## 10. Xử lý thứ tự, bản sao và delete ở sink

Bước áp dụng cần có hợp đồng rõ về kiểu sự kiện.

### After-image và phép thay đổi gia tăng

Với after-image đầy đủ, một update có thể đặt A thành 12. Replay cùng update thường có thể được xử lý bằng ghi lũy đẳng cùng khóa/phiên bản.

Với delta “cộng thêm 2”, replay hai lần thành cộng 4 nếu không có định danh sự kiện hoặc transaction để chống lặp. Không tuyên bố mọi CDC đều an toàn chỉ vì sink hỗ trợ `UPSERT`.

Sự kiện cũng có thể thiếu một số cột hoặc mang patch. Khi ấy cần trạng thái nền đúng, quy tắc biểu diễn trường không đổi và schema phù hợp để tái tạo hàng.

### Thứ tự sự kiện trong cùng transaction

Trong ví dụ, transaction 104 cập nhật cả A và C. Đích cần áp dụng cả hai rồi công nhận mốc 104, nếu hợp đồng yêu cầu phản ánh transaction nguồn nguyên vẹn.

Nếu hai thay đổi có cùng commit position, metadata có thể cần thêm thứ tự trong transaction hoặc định danh event để phân biệt. Không dùng duy nhất commit timestamp làm khóa chống trùng.

Tính nguyên tử trên nhiều bảng ở đích cũng cần được xác định. Một commit nguyên tử của từng bảng riêng lẻ chưa chắc cung cấp snapshot nguyên tử cho một transaction nguồn chạm nhiều bảng.

### Delete cần được giữ trong trạng thái kiểm soát

Một delete phải có đủ thông tin khóa. Nếu sink xóa vật lý cả hàng lẫn mọi dấu vết phiên bản, một snapshot/update cũ tới lại có thể tạo hàng trở lại trong mô hình xử lý lẫn thứ tự.

Có thể dùng tombstone hoặc bảng phiên bản theo khóa để ghi nhận “khóa này đã bị xóa tại vị trí nào”, tùy protocol. Metadata delete cần được giữ đủ lâu so với cửa sổ replay và re-snapshot được hỗ trợ.

Tombstone ở tầng lưu trữ đích và tombstone/null message của một broker có thể có mục đích khác nhau. Không mặc định một null payload là đủ thông tin để áp dụng delete nếu khóa hoặc ngữ cảnh đã bị mất ở bước trước.

### Phiên bản nguồn không phải thời gian nhận

Nếu thiết kế dùng version để chống lùi trạng thái, version phải có thứ tự hợp lệ trong phạm vi nguồn. Một tuple như `(commit_position, event_sequence)` chỉ có ý nghĩa sau khi hiểu semantics connector cung cấp.

Không so token của hai nguồn, hai epoch hoặc hai lịch sử failover không tương thích bằng so sánh chuỗi. Khi đổi nguồn hoặc failover, cần xác minh tính liên tục; nếu không chứng minh được, dừng và tái khởi tạo theo kế hoạch thay vì tùy ý chọn số lớn hơn.

### Checkpoint toàn cục không được vượt qua khoảng trống

Nếu xử lý song song, một khóa có thể đã tới event 104 trong khi transaction 103 chưa hoàn tất. Không ghi applied frontier toàn pipeline là 104 chỉ từ việc một worker đã thấy nó.

Checkpoint biểu thị đoạn đã công nhận đầy đủ. Có thể cần điều phối transaction, commit barrier hoặc watermark theo partition; quy tắc phải khớp với mức nhất quán mà người đọc được hứa.

## 11. Snapshot ban đầu và incremental snapshot khác nhau

Một snapshot dài dùng cùng read view có thể làm tăng chi phí nguồn hoặc khó tiếp tục khi lỗi. Một số connector hỗ trợ snapshot theo chunk với watermark trong khi streaming vẫn chạy.

Trong mô hình này, mỗi chunk có cửa sổ phối hợp với log; snapshot của toàn bảng không nhất thiết là một bức ảnh duy nhất tại cùng một instant đầu tiên. Protocol phải xử lý collision khi một hàng snapshot bị thay đổi trong cửa sổ quét.

Ví dụ Debezium mô tả incremental snapshot theo chunk, dùng watermark và buffer để xử lý trường hợp `READ` của snapshot bị sự kiện streaming cùng khóa thay thế. Không thể thay protocol đó bằng việc ghép hai luồng theo thời gian đến. [Debezium PostgreSQL: Incremental Snapshots](https://debezium.io/documentation/reference/stable/connectors/postgresql.html#postgresql-incremental-snapshots)

| Thiết kế | Điều cần chứng minh |
|---|---|
| Một read view nhất quán + tail từ cut tương thích | Snapshot cùng cut, log nối đủ, transaction đúng |
| Chunk có watermark và giải quyết collision | Mỗi cửa sổ/chunk đóng đúng, không để snapshot cũ thắng CDC |
| Quét từng trang hiện tại không có protocol | Chưa đủ bằng chứng nhất quán |
| Dừng ghi nguồn trong lúc lấy nền | Phải xác nhận ranh giới, thời gian dừng và cách mở ghi/CDC lại |

Việc chọn cơ chế phụ thuộc tải nguồn, khả năng giữ log, yêu cầu độ trễ, kích thước bảng và tính năng thực tế của connector. Tên “incremental” hoặc “parallel” không thay thế việc kiểm tra semantics, phiên bản và các giới hạn schema/transaction.

## 12. Dung lượng giữ lịch sử và tốc độ bắt kịp

Bootstrap không hoàn tất chỉ bằng việc scan nhanh. Sau snapshot, đích còn phải xử lý backlog.

Giả sử:

- Tốc độ thay đổi nguồn trung bình `λ = 12.000 event/giây`.
- Snapshot mất 30 phút.
- Trong thời gian quét, CDC được giữ đầy đủ nhưng chưa materialize.
- Sau snapshot, sink xử lý được `μ = 20.000 event/giây`.
- Tải và chi phí mỗi event được coi ổn định cho phép ước lượng này.

Backlog ban đầu:

```text
B0 = λ × 30 × 60
   = 21.600.000 event
```

Để bắt kịp đầu luồng đang tiếp tục tăng, tốc độ giảm backlog là:

```text
μ - λ = 8.000 event/giây

Thời gian bắt kịp xấp xỉ
    = B0 / (μ - λ)
    = 2.700 giây
    = 45 phút
```

Nếu chỉ đọc tới một `H` cố định đã chốt lúc snapshot xong, có thể hoàn tất đoạn đó sớm hơn, nhưng nguồn vẫn tiếp tục sinh thay đổi phía sau `H`. Không gọi việc đến một mốc cũ cố định là đã bắt kịp đầu luồng hiện tại.

Nếu `μ <= λ` trong trạng thái ổn định, backlog không giảm theo mô hình này. Cần tăng năng lực sink, giảm phạm vi/tải hoặc thay thiết kế; chỉ tăng retention giúp kéo dài thời gian trước khi sự cố, không tạo thêm năng lực bắt kịp.

Đối với dung lượng, ước lượng bằng tốc độ byte và thời gian thực sự phải giữ tại từng tầng, cộng phần dự phòng cho lỗi/retry và dao động. WAL, journal, snapshot staging và state đích là các thành phần khác nhau.

Nếu nguồn chỉ được xác nhận sau khi sink áp dụng, thời gian giữ tại nguồn có thể bao gồm cả snapshot và bắt kịp. Nếu đã offload an toàn sang journal, log nguồn có thể được giải phóng sớm hơn theo hợp đồng, nhưng journal phải tiếp tục giữ phần chưa được áp dụng/phục hồi.

## 13. Phục hồi lỗi theo đúng giai đoạn

Khi khởi động lại, cần biết generation nào đang dựng, snapshot còn hợp lệ không, journal giữ được đến đâu và đích đã commit gì. Không chỉ nhìn một cờ `running=false`.

| Điểm lỗi | Rủi ro | Hướng phục hồi cần thiết |
|---|---|---|
| Chưa có cut/read view hợp lệ | Không có nền tảng nhất quán | Tạo bootstrap mới, chưa công bố dữ liệu dở |
| Đang quét, read view vẫn hợp lệ | Chunk bị ghi lặp hoặc thiếu | Tiếp tục/retry bằng định danh và commit chunk đã kiểm tra |
| Đang quét, read view đã mất | Ghép các trạng thái khác cut | Dùng cơ chế nguồn hỗ trợ hoặc tạo bootstrap/generation mới |
| Snapshot xong, CDC chưa áp dụng hết | Công bố dữ liệu cũ | Giữ chưa công bố hoặc ghi rõ mốc; bắt kịp đến frontier hợp lệ |
| Đã ghi state, chưa lưu checkpoint | Replay có thể lặp tác dụng | Tìm commit đã có hoặc replay lũy đẳng theo event/transaction |
| Đã lưu checkpoint, state chưa commit | Bỏ qua thay đổi khi resume | Đây là thiết kế không an toàn; checkpoint phải gắn với commit |
| Đã công bố, metadata điều khiển chưa cập nhật | Ghi lại bootstrap hoặc bàn giao sai | Đối soát bằng commit/publication reference ở đích |
| Log/journal cần thiết đã bị mất | Không còn đường chứng minh liên tục | Dừng cam kết đồng bộ; phục hồi lịch sử hoặc re-bootstrap |
| Nguồn failover/đổi epoch | So sánh token không còn đúng | Xác minh tính liên tục bằng cơ chế nguồn/connector |

### Crash sau khi state đã thay đổi

Giả sử update A=12 tại 101 đã commit vào đích, nhưng tiến trình lỗi trước ghi checkpoint ngoài hệ thống. Khi nhận lại event 101, sink không được cộng thêm một lần hoặc ghi thêm một bản lịch sử nghiệp vụ nếu đó là hành vi sai hợp đồng.

Nếu state và checkpoint có thể commit cùng transaction, dùng khả năng đó. Nếu không, lưu định danh event/transaction, source position và commit reference đủ để phân biệt “đã áp dụng nhưng chưa ghi nhận” với “chưa áp dụng”.

Một thao tác after-image lặp có thể cho cùng giá trị hiện tại, nhưng các tác dụng phụ như đếm sự kiện, cộng số lượng, phát thông báo hoặc ghi lịch sử vẫn có thể bị lặp. Phải kiểm tra toàn bộ tác động mà pipeline cam kết.

### Log hết thời hạn giữ

Nếu thiếu đoạn 102, chỉ còn snapshot tại 100 và các event 103–104, không thể tự suy ra delete B. Đọc tiếp từ vị trí mới nhất không khôi phục được thay đổi đã mất.

Runbook cần xác định:

1. Đoạn thiếu nằm ở nguồn, journal hay metadata tiến độ.
2. Có bản sao bền vững hoặc bản lưu lịch sử đủ để replay không.
3. Generation nào đã được công bố và mốc nào còn đáng tin.
4. Cần khôi phục đoạn log hay tạo snapshot/bootstrap mới.
5. Người đọc được thông báo trạng thái/chất lượng dữ liệu thế nào trong thời gian phục hồi.

Không báo “đã đồng bộ trở lại” chỉ vì connector đã kết nối và có event mới. Tính liên tục phải được chứng minh hoặc được thiết lập lại bằng một nền tảng mới.

### Re-bootstrap phải thay thế đúng phạm vi

Nếu tạo snapshot mới đầy đủ, những hàng không còn tồn tại ở nguồn phải biến mất khỏi trạng thái hiện tại của phạm vi tương ứng. Chỉ upsert các hàng có trong snapshot mới vào bảng cũ có thể để lại những hàng đã bị xóa.

Generation mới và chuyển tham chiếu là một cách tránh trộn trạng thái. Với cơ chế sửa trực tiếp, phải có protocol xác định hàng vắng trong phạm vi đầy đủ; không suy delete từ một chunk hoặc một snapshot chưa hoàn tất.

Nếu muốn quay lại generation cũ sau cutover, kiểm tra generation đó còn theo kịp nguồn hay không. Một bản cũ đã ngừng áp dụng CDC không phải điểm rollback hiện tại chỉ vì vẫn còn trên đĩa.

## 14. Schema, khóa và tính nhất quán trên nhiều bảng

Snapshot và CDC phải dùng schema tương thích với từng đoạn dữ liệu. Các trường hợp cần được thiết kế trước gồm:

- Thêm cột hoặc đổi giá trị mặc định trong lúc bootstrap.
- Đổi kiểu/precision, đổi tên hoặc bỏ cột.
- Đổi khóa chính, đổi replica identity hoặc cấu hình ghi before-image.
- Thêm bảng mới vào phạm vi capture.
- Thay đổi bộ lọc hoặc logic ánh xạ đích.
- Cột không có mặt trong change event và cột thật sự có giá trị null.

Một cột không được gửi trong patch không nhất thiết có nghĩa cần đặt cột đó thành null. Giữ schema/version và semantics của connector để phân biệt.

Khi connector không hỗ trợ một loại DDL trong quá trình snapshot, cần ngăn thay đổi theo quy trình hoặc có kế hoạch dừng/khởi tạo lại phù hợp. Không mặc định rằng log dữ liệu luôn mang đầy đủ lịch sử schema cho mọi nguồn.

Đối với nhiều bảng, nhất quán từng bảng chưa chắc đủ cho báo cáo join. Ví dụ bảng cha và bảng con đọc ở hai thời điểm khác nhau có thể tạm thời không khớp, dù mỗi lần đọc riêng lẻ hợp lệ.

Nếu hứa một cut chung, cần read view hoặc cơ chế tương đương trên toàn phạm vi và cách áp dụng transaction tương thích ở đích. Với nhiều cơ sở dữ liệu độc lập, có thể không có một cut toàn cục; phải mô tả rõ mức nhất quán, vector tiến độ hoặc quy tắc đọc mà hệ thống thực sự cung cấp.

Spark, dbt và công cụ phân tích cần biết dataset/generation nào đã sẵn sàng. Một task snapshot báo hoàn tất ở nguồn không có nghĩa mọi bảng đích đã đồng loạt sẵn cho một mô hình join.

## 15. Điều kiện để chuyển sang đồng bộ liên tục

Nên dùng một state machine rõ ràng:

```text
PREPARING
    ↓
SNAPSHOTTING
    ↓
CATCHING_UP
    ↓
VALIDATING
    ↓
STREAMING

Bất kỳ pha nào → FAILED / ABORTED / REBOOTSTRAP_REQUIRED
theo nguyên nhân và quy trình phục hồi
```

Các trạng thái là ví dụ thiết kế, không phải tên bắt buộc của một connector. `STREAMING` ở đây có nghĩa generation đã được công bố đúng và phần tiếp nhận liên tục có đường bàn giao an toàn.

Trước cutover, cần xác nhận ít nhất:

1. Nguồn, phạm vi và schema của bootstrap đã được định danh.
2. Snapshot hoàn tất trên mọi bảng/chunk được yêu cầu.
3. Cut và resume token thực sự tương thích theo cơ chế nguồn.
4. Thay đổi cần thiết đến `H` còn đầy đủ và được giải mã đúng.
5. Các transaction cần áp dụng đến `H` đã commit ở đích.
6. Applied frontier và trạng thái generation khớp nhau.
7. Kiểm tra khóa, delete, schema và đối soát tại cùng mốc đạt.
8. Publication có bằng chứng và người đọc dùng đúng generation/snapshot.
9. Consumer sau cutover sở hữu đoạn tiếp tục, không bỏ hở hoặc áp dụng lặp sai.
10. Chính sách giữ lịch sử và phục hồi sau lỗi vẫn đáp ứng yêu cầu.

### Marker kết thúc snapshot không phải barrier của mọi tầng

Một marker “snapshot complete” có thể chỉ cho biết connector đã đọc xong. Hàng snapshot còn có thể đang ở buffer, broker hoặc tác vụ ghi đích.

Nếu dữ liệu đi qua nhiều partition, marker ở một partition không tự chứng minh các partition khác đã được xử lý xong. Cần một barrier/frontier có phạm vi tương ứng, hoặc manifest và checkpoint để xác nhận mọi phần.

### Độ trễ chấp nhận được phải có định nghĩa

Có thể cho phép cutover khi đích ở một `H` đã nhất quán nhưng còn trễ một khoảng trong giới hạn SLA. Khi đó công bố rõ mốc tiến độ và tiếp tục bắt kịp; không gọi `H` là trạng thái nguồn “ngay bây giờ” nếu chưa có bằng chứng.

Nếu người dùng yêu cầu dữ liệu gần thời gian thực, giám sát độ trễ sau cutover phải tiếp tục. Kết thúc bootstrap là một mốc vòng đời, không phải kết thúc vận hành CDC.

## 16. Quan sát pipeline và xử lý dữ liệu không giải mã được

Các số đo hữu ích gồm:

| Nhóm | Ví dụ số đo |
|---|---|
| Snapshot | Bảng/chunk hoàn tất, hàng/byte đã đọc, thời lượng, chunk lỗi |
| Giữ lịch sử | Vị trí cũ nhất cần giữ, WAL/journal byte, thời hạn còn lại |
| Capture | Tiền tố bền vững, lỗi kết nối, khoảng trống chưa xác nhận |
| Apply | Frontier đã commit, transaction đang chờ, tốc độ xử lý |
| Backlog | Event/byte chưa áp dụng, tuổi của event chưa xử lý lâu nhất |
| Publication | Generation công bố, published frontier, thời gian cutover |
| Chất lượng | Xung đột khóa, schema lạ, delete không có khóa, sai lệch đối soát |
| Phục hồi | Số retry, replay, generation bị hủy và lý do |

Không trừ hai token nguồn tùy ý rồi gọi kết quả là số giây trễ. Một số hệ thống hỗ trợ khoảng cách byte hoặc thứ tự log, nhưng cần mapping hoặc timestamp đáng tin để tính độ trễ thời gian.

Một heartbeat có thể giúp xác nhận nguồn/capture còn hoạt động, nhưng không tự chứng minh sink đã áp dụng đủ. Theo dõi cả capture lag và apply lag.

### Quarantine không được che giấu khoảng trống CDC

Nếu một event không giải mã được, có thể lưu raw payload và metadata vào nơi cách ly để điều tra. Tuy nhiên, không âm thầm bỏ event rồi nâng applied frontier qua nó như thể trạng thái đích đã đầy đủ.

Capture có thể tiếp tục ghi bền raw event nếu kiến trúc hỗ trợ; apply có thể phải dừng tại khoảng trống cho đến khi schema/lỗi được xử lý. Trạng thái “đã nhận bền” và “đã áp dụng đúng” phải được phân biệt.

Với một hệ thống chấp nhận bỏ một loại thay đổi có chủ đích, hợp đồng dữ liệu và mức chất lượng phải mô tả điều đó. Nó không còn là bản sao đầy đủ của phạm vi nguồn ban đầu.

### Đối soát phục vụ DataOps

Gắn snapshot manifest, journal range, sink commit, schema và phiên bản chương trình với cùng bootstrap/generation. Khi phát hiện lỗi ở mô hình dbt hoặc báo cáo, có thể truy ngược tới đúng trạng thái và đoạn thay đổi đã tạo nó.

Chạy lại từ cùng snapshot và một đoạn journal đã chốt phải tạo ra cùng trạng thái logic ở frontier tương ứng. So theo khóa và giá trị; checksum file vật lý có thể thay đổi do cách ghi hoặc nén.

## 17. Bộ kiểm thử cho điểm nối snapshot–CDC

Một bộ kiểm thử tốt chủ động đặt thay đổi ở các khoảng dễ lỗi:

| Ca | Kỳ vọng |
|---|---|
| Không có thay đổi trong lúc quét | Đích khớp snapshot, có marker hoàn tất cho cả bảng rỗng |
| Update hàng đã được quét | Giá trị cuối lấy theo CDC, không bị snapshot cũ ghi đè |
| Delete hàng trước khi snapshot row tới sink | Hàng không được hồi sinh |
| Insert sau cut | Không có trong snapshot nhưng xuất hiện qua CDC |
| Transaction bắt đầu trước cut, commit sau cut | Thay đổi vẫn được áp dụng sau nền snapshot |
| Transaction rollback | Không thay đổi trạng thái committed ở đích |
| Nhiều event trong một transaction | Chỉ công nhận frontier khi đủ transaction theo hợp đồng |
| Replay event/transaction | Không lặp tác dụng hoặc làm lùi trạng thái |
| Crash sau ghi chunk, trước metadata | Retry không nhân bản và không bỏ chunk |
| Read view mất giữa quét | Không ghép phần còn lại vào cut cũ một cách ngầm |
| Marker complete tới sớm hơn dữ liệu ở sink | Không cutover trước khi mọi phần cần thiết hoàn tất |
| Log/journal bị thiếu đoạn | Dừng cam kết đầy đủ và khởi động quy trình phục hồi |
| Schema đổi trong lúc quét | Được xử lý theo khả năng/quy tắc đã định, không bỏ event |
| CDC đến trễ hoặc khác partition | Frontier không vượt khoảng trống |
| Re-bootstrap sau delete | Dataset mới không giữ hàng cũ chỉ vì nó từng tồn tại ở đích |

Với ví dụ tồn kho:

- Tại 100: A=10, B=20, C=30.
- Tại 103: A=12, C=30, D=7; B vắng.
- Tại 104: A=11, C=29, D=7; B vắng.
- Replay 101–104 sau khi đã xử lý không được đưa A về 12 hoặc tạo lại B.

Một reducer chỉ giữ trạng thái hiện tại vẫn cần biết cách nhận diện phiên bản cũ hoặc replay transaction. Nếu replay từ nền snapshot mới, hãy dựng lại generation đúng trình tự thay vì trộn tùy ý với state hiện tại.

## 18. Bài tập thực hành

### Bài 1 — Tìm khoảng hở

Một nhóm quét bảng từ 10:00 đến 10:20 rồi bắt đầu CDC tại vị trí log hiện tại lúc 10:20. Hàng A được đọc lúc 10:01, cập nhật lúc 10:05.

Giải thích vì sao A có thể sai ở đích. Đề xuất thông tin và cơ chế cần có để nối snapshot với CDC mà không dựa vào timestamp ứng dụng.

### Bài 2 — Áp dụng ví dụ tồn kho

Dùng snapshot tại 100 và các transaction 101–104 trong bài. Lập trạng thái tại 103 và 104, gồm tập khóa và tổng quantity.

Nếu delete B đến sink trước hàng snapshot B, nêu kết quả sai của cách ghi theo thứ tự đến và cách thiết kế staging/journal ngăn nó.

### Bài 3 — Đọc metadata tiến độ

Một bootstrap có snapshot hoàn tất, captured frontier 104, applied frontier 103, chưa có publication. Một dashboard hiển thị “đã đồng bộ tới 104”.

Chỉ ra phát biểu sai, mốc có thể công bố sau kiểm tra và những điều kiện còn thiếu trước khi chuyển sang streaming. Nếu event 103 chưa được ghi bền nhưng đã nhìn thấy 104, có được coi captured frontier là 104 không?

### Bài 4 — Tính thời gian bắt kịp

Nguồn sinh 12.000 event/giây, snapshot mất 30 phút và sink sau đó xử lý 20.000 event/giây. Giả sử chưa materialize trong lúc snapshot, nguồn vẫn tiếp tục thay đổi và các tốc độ ổn định.

Tính backlog ban đầu, thời gian xử lý tới một mốc cố định đã chốt lúc snapshot xong và thời gian bắt kịp đầu luồng đang tăng. Nếu sink chỉ đạt 10.000 event/giây, tăng retention có giải quyết khả năng bắt kịp không?

### Bài 5 — Phục hồi sau hai loại lỗi

Xét độc lập:

1. Snapshot mới hoàn tất 70% chunk nhưng read view đã hết hiệu lực.
2. Đích đã commit transaction 104 nhưng checkpoint ngoài hệ thống còn 103.

Nêu bằng chứng cần kiểm tra và cách phục hồi phù hợp. Vì sao tiếp tục bằng read view mới ở ca 1 hoặc áp dụng delta lặp không kiểm soát ở ca 2 có thể sai?

### Bài 6 — Điều kiện cutover

Connector đã phát marker snapshot complete, nhưng một partition đích chưa ghi xong chunk cuối và một event bị lỗi schema đang ở quarantine. Consumer vẫn có thể nhận thêm event mới.

Hãy xác định trạng thái pipeline, các frontier cần phân biệt và vì sao “connector vẫn hoạt động” chưa đủ để công bố một bản sao đầy đủ.

## 19. Gợi ý tự đối chiếu

### Bài 1

Update lúc 10:05 nằm sau lần đọc A nhưng trước vị trí CDC bắt đầu, nên có thể không thuộc phần dữ liệu nào được áp dụng. Đích giữ A cũ.

Cần read view nhất quán và ranh giới/resume token được phối hợp qua cơ chế nguồn hoặc connector. Thay đổi trong lúc quét phải được giữ ở log nguồn hoặc journal bền vững, rồi áp dụng theo protocol tương thích với snapshot.

### Bài 2

Tại 103: A=12, C=30, D=7, ba hàng và tổng 49. Tại 104: A=11, C=29, D=7, ba hàng và tổng 47.

Ghi theo thứ tự đến có thể khôi phục B từ snapshot sau khi CDC đã xóa nó. Staging tách snapshot và áp dụng CDC nối tiếp sau khi nền hoàn tất tránh việc snapshot cũ chen vào trạng thái đã tiến. Một thiết kế streaming/chunk khác cần watermark và giải quyết collision tương đương.

Transaction 104 có hai thay đổi; không công nhận 104 khi chỉ một thay đổi đã commit nếu hợp đồng yêu cầu nguyên tử theo transaction.

### Bài 3

104 mới là mốc đã capture, không phải mốc đã áp dụng hoặc đã công bố. Sau đối soát và xác nhận giao thức cutover, có thể công bố trạng thái tại 103 trong giới hạn độ trễ được chấp nhận, rồi tiếp tục 104.

Cần xác nhận snapshot đầy đủ, tiền tố CDC tới 103 đầy đủ, transaction đã commit, metadata/state khớp và consumer tiếp tục không bị hở. Chưa có publication thì người đọc chưa được mặc định dùng generation mới.

Nếu thiếu 103 trong phần bền vững, chỉ thấy event 104 không cho phép cam kết captured frontier đầy đủ là 104.

### Bài 4

Backlog là `12000 × 1800 = 21.600.000 event`.

Đến một mốc cố định đã chốt sau snapshot mất `21.600.000 / 20.000 = 1080 giây`, tức 18 phút. Trong 18 phút đó nguồn vẫn tạo thêm thay đổi.

Để bắt kịp đầu luồng đang tăng, tốc độ giảm backlog là 8.000 event/giây, cần 2.700 giây, tức 45 phút theo giả định ổn định. Nếu sink chỉ đạt 10.000 trong khi nguồn sinh 12.000, backlog tiếp tục tăng. Retention lớn hơn tạo thêm thời gian vận hành, không làm tốc độ xử lý vượt nguồn.

### Bài 5

Ca 1 cần xác định read view còn được nguồn/connector tiếp tục hợp lệ không. Nếu không, không ghép 30% còn lại từ một trạng thái mới vào cut cũ. Tạo bootstrap/generation mới hoặc dùng protocol tiếp tục được hỗ trợ, giữ rõ lịch sử phần dở.

Ca 2 cần tìm bằng chứng commit 104, định danh transaction/event và state thực tế. Hoàn thiện checkpoint hoặc replay theo cơ chế lũy đẳng đúng phạm vi. Nếu sự kiện là delta và áp dụng lại không chống lặp, dữ liệu có thể bị cộng/trừ hai lần.

Hai ca độc lập; không coi “cứ dùng lại cursor” là một phương án phục hồi chung cho cả hai.

### Bài 6

Snapshot complete ở connector chưa đồng nghĩa sink đã hoàn tất nền. Partition còn thiếu và event schema lỗi làm chưa đủ bằng chứng áp dụng đầy đủ.

Phân biệt tiến độ đọc snapshot, captured frontier bền vững, applied frontier không có khoảng trống và published frontier. Capture có thể vẫn hoạt động trong khi apply bị chặn; event trong quarantine không được âm thầm bỏ qua để nâng applied frontier.

Chỉ cutover khi các phần cần thiết hoàn tất, lỗi được xử lý theo hợp đồng và trạng thái đích tại mốc công bố được xác nhận. Nếu chấp nhận một sản phẩm dữ liệu giảm phạm vi/chất lượng, phải công bố đúng hợp đồng đó thay vì gọi là bản sao đầy đủ.
