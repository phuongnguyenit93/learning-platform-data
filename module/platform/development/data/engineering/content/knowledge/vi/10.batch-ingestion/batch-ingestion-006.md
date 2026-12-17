# Kiểm tra tệp hoàn tất, checksum và điều kiện sẵn sàng

Một tệp xuất hiện trong thư mục tiếp nhận chưa chắc đã được gửi xong. Một tệp gửi xong và có checksum đúng chưa chắc đủ các giao dịch cần cho kỳ báo cáo. Một lô đủ tệp chưa chắc có schema hợp lệ hoặc đã được phép công bố cho người dùng.

Trong thu thập theo lô, cần tách việc phát hiện tệp, xác nhận truyền hoàn tất, kiểm tra tính toàn vẹn và xác nhận dữ liệu sẵn sàng. Những ranh giới này giúp Spark, mô hình dbt, bộ điều phối và các lớp warehouse hoặc lakehouse tránh đọc tệp dở, bỏ sót một phần lô hoặc công bố dữ liệu chưa được đối soát.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt sự tồn tại của tệp, hoàn tất truyền, tính toàn vẹn và độ đầy đủ nghiệp vụ.
- Chọn giao thức bàn giao bằng tên tạm, marker, manifest hoặc snapshot phù hợp nền tảng.
- Định nghĩa chính xác các byte hoặc dữ liệu mà checksum bảo vệ.
- Kiểm tra danh sách tệp, kích thước, checksum, số bản ghi, schema và phạm vi trước khi chấp nhận lô.
- Thiết kế trạng thái, retry, xử lý thay thế và kiểm soát nhiều consumer mà không nhân dữ liệu.
- Gắn điều kiện sẵn sàng với tiến độ nguồn, quyền, deadline và cơ chế công bố trong quy trình DataOps.

## 2. Bốn bằng chứng khác nhau

| Bằng chứng | Câu hỏi trả lời | Điều chưa chứng minh |
|---|---|---|
| Tệp tồn tại | Đã nhìn thấy một tài nguyên theo khóa/đường dẫn nào? | Chưa biết writer đã hoàn tất hoặc đó có đúng phiên bản không |
| Truyền hoàn tất | Producer đã hoàn tất việc bàn giao theo giao thức nào? | Chưa chứng minh nội dung đúng hoặc đủ nghiệp vụ |
| Tính toàn vẹn | Nội dung nhận có khớp căn cứ kích thước/checksum đã thống nhất không? | Chưa chứng minh nguồn đã tạo đúng dữ liệu hoặc gửi đủ mọi tệp |
| Lô sẵn sàng | Mọi điều kiện của phạm vi được cam kết đã đạt chưa? | Chưa đồng nghĩa bảng phục vụ cuối đã được biến đổi, kiểm tra và công bố |

Ví dụ, một file rỗng có checksum đúng có thể là đầu ra hợp lệ của một ngày không phát sinh. Nó cũng có thể là lỗi nguồn xuất dữ liệu. Cần hợp đồng hoặc bằng chứng nguồn để phân biệt; kích thước bằng 0 không tự có một ý nghĩa chung.

Ngược lại, một file lớn đúng định dạng có thể chứa cùng giao dịch lặp nhiều lần. Đủ byte không đồng nghĩa đủ danh tính hoặc đúng tổng tiền.

## 3. Xác định đơn vị bàn giao và phạm vi kỳ vọng

Trước khi kiểm tra tệp, làm rõ nguồn bàn giao:

```text
Một tệp độc lập
Một tập tệp của cùng lô
Một tập phân vùng theo giờ/ngày
Một bộ snapshot đầy đủ
Một delta có insert/update/delete
Hay một tập tệp làm đầu vào cho commit bảng được quản lý
```

Một tệp có thể chứa dữ liệu nhiều ngày nghiệp vụ. Một ngày nghiệp vụ cũng có thể được chia ra nhiều tệp và đến ở các thời điểm khác nhau.

### 3.1. Danh tính lô và tệp

Một hợp đồng có thể dùng:

```text
source_system
source_dataset
batch_id
manifest_version
file_id hoặc object_key
object_version/generation nếu cần và nền tảng hỗ trợ
business_scope
source_cutoff hoặc source_position_range
schema_version
```

Tên tệp là một phần định danh kỹ thuật, không tự thay thế batch ID hay nguồn. Hai nguồn đều có `data.csv` không phải cùng tệp. Một key bị ghi đè có thể chứa nội dung khác, nên key đơn lẻ không đủ tái hiện phiên bản nếu overwrite được phép.

### 3.2. Biết trước tập kỳ vọng bằng cách nào?

Căn cứ có thể là manifest do nguồn công bố, một danh sách phân vùng đã xác nhận hoặc một giao thức có số thứ tự/kết thúc được định nghĩa rõ.

“Thường có ba tệp mỗi ngày” là quan sát vận hành, chưa phải bằng chứng lô hôm nay phải có đúng ba tệp nào. “Không thấy tệp mới trong mười phút” cũng chưa chứng minh producer đã xong.

Nếu nguồn không có căn cứ hoàn tất đáng tin, cần ghi mức bất định, thỏa thuận giao thức bổ sung hoặc giới hạn đầu ra chỉ là tạm. Không để pipeline tự gắn nhãn đầy đủ từ một khoảng chờ tùy ý.

## 4. Các giao thức xác nhận hoàn tất

### 4.1. Ghi tên tạm rồi bàn giao tên cuối

Một producer có thể ghi vào tên tạm, hoàn tất/đóng tệp, sau đó chuyển sang tên mà consumer được phép đọc:

```text
payment_B001.part
→ thao tác bàn giao được hỗ trợ
→ payment_B001.csv
```

Consumer bỏ qua tên tạm. Cách này chỉ có bảo đảm khi thao tác bàn giao thực sự có semantics phù hợp: cùng hệ thống tệp hay khác hệ thống, có nguyên tử không, có thể ghi đè không và producer còn sửa tên cuối không.

Không mặc định một thao tác move giữa hai vị trí, một lệnh đồng bộ hoặc đổi tên cả prefix object storage là nguyên tử. API có thể hiện thực nó bằng copy/delete nhiều bước. Phải dựa trên bảo đảm nền tảng cụ thể.

### 4.2. Marker hoàn tất

Một nguồn có thể ghi tệp như `B001.done` sau khi các tệp dữ liệu đã được bàn giao. Marker hữu ích khi consumer và producer cùng thực hiện đúng một giao thức.

Marker cần gắn rõ:

- Lô và phiên bản nào được xác nhận.
- Những tệp nào thuộc lô, hoặc tham chiếu tới manifest nào.
- Producer nào có quyền phát hành.
- Sau marker, nội dung tệp có được thay đổi không.
- Marker cũ có thể còn lại từ lần chạy trước không.
- Điều gì xảy ra khi marker xuất hiện nhưng một tệp không đọc được.

Một marker trống cùng tên cố định có thể còn sót từ ngày trước. Đặt marker bên cạnh tệp chưa hoàn tất không làm chúng hoàn tất. Consumer phải kiểm tra phạm vi và nội dung hợp đồng, không chỉ `exists(done_file)`.

### 4.3. Manifest công bố sau cùng

Manifest mô tả tập dữ liệu hữu hạn đã được producer xác nhận. Nó có thể chứa danh sách tệp, phiên bản, kích thước, checksum, schema và các tổng kiểm soát.

Trình tự khái niệm:

```text
Producer tạo tập tệp của một phiên bản
→ hoàn tất bàn giao từng tệp
→ tạo/xác nhận manifest cho đúng nội dung đó
→ công bố manifest bằng cơ chế được hỗ trợ
→ consumer đọc manifest đã công bố và xác minh các thành phần
```

Một consumer không nên tự ghi marker thay nguồn chỉ vì nó đã đọc được vài tệp. Trách nhiệm xác nhận phạm vi nguồn khác với trách nhiệm kiểm tra bản nhận.

### 4.4. Commit hoặc snapshot bảng được quản lý

Nếu nguồn bàn giao một bảng lakehouse theo giao thức, metadata/commit có thể xác định tập tệp thuộc một snapshot. Consumer nên đọc qua giao thức tương thích thay vì LIST mọi object dưới thư mục bảng.

Một file `_SUCCESS` tùy ý không thay thế log/manifest của giao thức bảng. Tệp đang tồn tại có thể thuộc lịch sử, writer chưa commit hoặc lần ghi lỗi.

Snapshot kỹ thuật đúng vẫn cần được kiểm tra theo hợp đồng nghiệp vụ. Bảng có commit không tự chứng minh nguồn đã có đủ giao dịch của kỳ báo cáo.

### 4.5. Quan sát kích thước ổn định chỉ là heuristic

Kiểm tra size/modified time không đổi trong vài lần có thể giúp phát hiện producer còn ghi. Nó không chứng minh hoàn tất nếu producer tạm dừng, truyền chậm, mất kết nối hoặc sẽ ghi tiếp.

Nếu phải dùng heuristic trong một giai đoạn chuyển tiếp, ghi rõ đây là tín hiệu suy đoán, có thời gian chờ và cơ chế phát hiện bổ sung. Không xem nó tương đương một giao thức bàn giao đã được nguồn xác nhận.

## 5. Checksum bảo vệ nội dung nào?

### 5.1. Xác định byte được tính

Checksum là kết quả tính từ một phạm vi nội dung bằng thuật toán đã chọn. Muốn so sánh, hai bên phải tính cùng thứ:

```text
Byte nguyên của object được truyền
Hay byte sau giải nén
Hay nội dung bản ghi đã được chuẩn hóa theo một quy tắc khác
```

Checksum của `data.csv.gz` không phải checksum của `data.csv` sau giải nén. Chuyển encoding, newline hoặc quote có thể làm byte khác dù một parser diễn giải ra cùng dữ liệu.

Đối với kiểm tra truyền tệp, so byte nguyên thường có hợp đồng đơn giản hơn. Đối soát ngữ nghĩa bản ghi là một lớp riêng, cần quy tắc kiểu, null, thứ tự và chuẩn hóa rõ ràng.

### 5.2. Thuật toán, biểu diễn và phạm vi

Một đặc tả checksum cần ghi:

```text
Tên thuật toán, ví dụ SHA-256 theo hợp đồng
Phạm vi byte: object đã nén hay nội dung giải nén
Cách biểu diễn kết quả: hex/base64 hoặc quy ước khác
Có tính header/trailer nào không nếu cơ chế đóng gói liên quan
Định danh object/version mà checksum thuộc về
Nguồn tạo checksum và cách bảo vệ căn cứ đó
```

Không so hai chuỗi digest khác encoding mà kết luận nội dung khác ngay. Cũng không tự bỏ qua khác biệt thuật toán hoặc dùng checksum của một phiên bản khác chỉ vì tên file giống nhau.

Không mặc định ETag hoặc một mã metadata có sẵn luôn là MD5 của nội dung. Ý nghĩa phụ thuộc dịch vụ, loại upload, cấu hình và API. Dùng checksum do dịch vụ cung cấp theo đúng bảo đảm đã xác minh hoặc tính theo hợp đồng riêng.

### 5.3. Khớp checksum chưa chứng minh đúng nghiệp vụ

Nếu nguồn tạo một tệp thiếu giao dịch rồi tính checksum đúng cho chính tệp đó, consumer xác minh thành công vẫn chỉ biết đã nhận đúng tệp mà nguồn mô tả.

Cần thêm số bản ghi, tập khóa, phạm vi nguồn hoặc đối soát chỉ tiêu khi hợp đồng yêu cầu. Checksum không hiểu payment thành công hay thất bại, ngày nghiệp vụ hoặc đơn vị tiền.

Checksum cũng không tự xác thực producer. Nếu một bên không được phép có thể thay cả tệp lẫn checksum kỳ vọng, so hai giá trị mới vẫn có thể khớp. Quyền ghi, kênh bàn giao và cơ chế xác thực/chữ ký khi cần là những vấn đề riêng.

### 5.4. So kích thước trước checksum khi phù hợp

Kích thước lệch là tín hiệu nhanh rằng nội dung chưa khớp. Cùng kích thước không chứng minh cùng byte: thay một chữ số có thể giữ size nhưng đổi dữ liệu.

Với tệp lớn, tính checksum cần đọc nội dung hoặc dùng cơ chế xác minh của hệ thống. Tính chi phí I/O, thời gian và tài nguyên, nhưng không thay bằng size nếu hợp đồng bắt buộc checksum.

Một consumer có thể tính checksum trong lúc tải và ghi bản nhận để tránh đọc thêm một vòng, khi thư viện và giao thức cho phép. Phải bảo đảm các byte được xác minh đúng là các byte được dùng ở bước sau.

## 6. Tránh kiểm tra một phiên bản rồi đọc một phiên bản khác

Một lịch rủi ro:

```text
09:00 consumer tính checksum key K và thấy khớp manifest V1
09:01 producer ghi đè key K bằng nội dung V2
09:02 Spark đọc key K để nạp dữ liệu
```

Checksum ban đầu không bảo vệ nội dung thực sự được Spark đọc lúc 09:02. Đây là sự thay đổi giữa kiểm tra và sử dụng.

Các hướng thiết kế gồm:

- Producer không sửa các key của một phiên bản đã công bố.
- Manifest chỉ định version ID/generation, consumer đọc đúng version đó theo API hỗ trợ.
- Consumer tải vào vùng riêng, xác minh bản nhận rồi dùng chính bản nhận được quản lý đó.
- Dùng snapshot/commit bảng tương thích để cố định phạm vi.

Quyền phải thực thi các điều kiện tương ứng. Tên `immutable/` không tự ngăn tài khoản ghi đè.

Không mặc định bản copy có vòng đời hoàn toàn độc lập nếu nó còn tham chiếu tài nguyên hoặc metadata nguồn theo cơ chế nền tảng. Phải biết bản nào được giữ và cần cho retry/backfill.

## 7. Manifest mẫu cho một lô học tập

Dưới đây là cấu trúc minh họa, không phải một schema chuẩn chung:

```json
{
  "source_system": "SHOP_A",
  "dataset": "payment_events",
  "batch_id": "B001",
  "manifest_version": 1,
  "schema_version": 1,
  "business_dates": ["2026-05-01", "2026-05-02"],
  "checksum_algorithm": "SHA-256",
  "checksum_scope": "stored_object_bytes",
  "files": [
    {
      "file_id": "F1",
      "key": "B001/v1/F1.jsonl",
      "byte_count": 1200,
      "record_count": 2,
      "sha256": "DIGEST_F1_FROM_PRODUCER"
    },
    {
      "file_id": "F2",
      "key": "B001/v1/F2.jsonl",
      "byte_count": 1400,
      "record_count": 2,
      "sha256": "DIGEST_F2_FROM_PRODUCER"
    },
    {
      "file_id": "F3",
      "key": "B001/v1/F3.jsonl",
      "byte_count": 800,
      "record_count": 1,
      "sha256": "DIGEST_F3_FROM_PRODUCER"
    }
  ],
  "expected_file_count": 3,
  "expected_record_count": 5,
  "expected_amount_vnd": 550000
}
```

Các chuỗi `DIGEST_...` là chỗ giữ chỗ trong ví dụ, không phải SHA-256 hợp lệ để dùng thực tế. Manifest vận hành phải có digest đúng thuật toán/biểu diễn. Kích thước là dữ kiện giả định của những object bàn giao, không suy ra bằng cách đếm ký tự JSON được trình bày trong bài.

Hợp đồng quy định `record_count` là số tài liệu JSON hoàn chỉnh trong JSON Lines, không phải số dòng newline thô. Mỗi tài liệu là một payment độc lập duy nhất trong nguồn; amount là VND nguyên; bộ chuẩn không có cập nhật, gửi lại payment hoặc hoàn tiền.

Tổng tiền kiểm soát là một phần bổ sung của hợp đồng nguồn trong tình huống, không phải metadata mặc định của mọi manifest. Không cần đưa những tổng nhạy cảm vào nơi có quyền rộng hơn phạm vi được phép.

## 8. Tình huống xuyên suốt: marker đã có nhưng lô chưa sẵn sàng

Các dữ kiện dưới đây là giả định học tập, cùng manifest B001 phía trên. Hai ngày nghiệp vụ dùng năm 2026, múi giờ Asia/Ho_Chi_Minh.

### 8.1. Nội dung đúng của ba tệp

| Tệp | Payment | Ngày nghiệp vụ | Tiền, VND |
|---|---|---|---:|
| F1 | P1 | 2026-05-01 | 100000 |
| F1 | P2 | 2026-05-01 | 50000 |
| F2 | P3 | 2026-05-01 | 200000 |
| F2 | P4 | 2026-05-02 | 150000 |
| F3 | P5 | 2026-05-02 | 50000 |

Có năm payment, tổng 550000. Ngày 01/05 có 350000, ngày 02/05 có 200000.

### 8.2. Quan sát lúc 07:00

Producer đã công bố marker B001 và manifest V1, nhưng consumer thấy:

| Tệp | Hiện diện | Kích thước | Checksum | Kết luận |
|---|---|---|---|---|
| F1 | Có | 1200, khớp | Khớp | Đạt kiểm tra byte |
| F2 | Có | 1400, khớp | Không khớp | Chưa được chấp nhận |
| F3 | Chưa có | Chưa đo được | Chưa đo được | Thiếu thành phần bắt buộc |

Kích thước đúng của F2 không cứu được checksum sai. Marker tồn tại không cứu được F3 chưa nhận. Lô chưa READY dù có thể đọc được một phần dữ liệu.

Chưa nên parse/cộng F2 như dữ kiện đã được xác minh. Có thể ghi metadata nhận/lỗi và giữ bản nhận trong vùng hạn chế để điều tra theo chính sách. Không tự sửa digest kỳ vọng bằng digest bản đang có để kiểm tra chuyển sang PASS.

### 8.3. Tệp đến thêm và phần truyền được sửa

Lúc 07:05, F3 đến và đạt size/checksum. B001 vẫn chưa đủ điều kiện vì F2 chưa khớp.

Lúc 07:10, một bản F2 đúng theo manifest được nhận vào vị trí/phiên bản được quản lý phù hợp. Consumer xác minh đúng byte, rồi đọc chính bản đã xác minh. Sau đó kiểm tra schema, số bản ghi, khóa và số tiền toàn lô.

Giả sử tất cả kiểm tra đạt lúc 07:15:

```text
File đủ: 3/3
Tài liệu hợp lệ: 5/5
Khóa payment distinct: 5
Không có payment trùng hoặc xung đột
Tiền: 550000 VND, khớp tổng nguồn
Ngày 01/05: 350000; ngày 02/05: 200000
```

B001 có thể chuyển READY_TO_APPLY theo hợp đồng. Nếu warehouse/lakehouse chưa được nạp, chưa được gọi bảng phục vụ là sẵn sàng. Sau apply, kiểm tra và công bố còn là các ranh giới riêng.

### 8.4. Sửa truyền khác với sửa dữ liệu nguồn

Nếu bản F2 đầu chỉ hỏng trong quá trình truyền và bản đúng khớp manifest gốc, consumer có thể tiếp tục theo V1, giữ dấu vết lần nhận thất bại.

Nếu nguồn chủ động sửa payment hoặc thay nội dung F2, digest kỳ vọng phải thay đổi theo một phiên bản/giao thức điều chỉnh được xác nhận. Không ghi đè nội dung dưới cùng manifest V1 rồi nói đó vẫn là cùng dữ liệu đã công bố.

Một manifest V2 cho cùng batch cần nói rõ nó thay thế V1, bổ sung dữ liệu hay là một batch khác. Consumer phải xử lý ảnh hưởng của V1 nếu đã apply, thay vì append cả hai phiên bản như hai tập giao dịch độc lập.

### 8.5. Điều gì xảy ra nếu công bố theo phần đang thấy?

Nếu chỉ nạp F1/F2 đúng mà thiếu F3, tổng là 500000, thiếu 50000 và một payment. Nếu chỉ nạp F1/F3, tổng là 200000, thiếu 350000 từ F2.

Không dùng số tệp đạt 2/3 để nói đã có 2/3 số tiền. Trong bộ này, F2 nắm phần tiền lớn hơn từng tệp còn lại. Nếu tiền trong tệp lỗi chưa đọc được đáng tin, thậm chí không thể xác định chính xác phần tiền thiếu chỉ từ manifest không có tổng tiền theo tệp.

Các số thiếu vừa nêu dựa trên dữ liệu chuẩn đã được cung cấp của bài, không phải điều consumer luôn biết trước trong sự cố thực tế.

## 9. Pipeline kiểm tra sẵn sàng theo nhiều tầng

### 9.1. Tầng bàn giao

Xác minh danh tính producer/kênh, batch/version, marker/manifest và quyền đọc. Kiểm tra manifest đúng cấu trúc và các key thuộc phạm vi cho phép.

Không để một manifest không tin cậy chỉ định đường đọc tùy ý ngoài nguồn hoặc vùng mà pipeline được phép dùng. Quy tắc đường dẫn/namespace cần được áp ở ranh giới tiếp nhận.

Nếu manifest tự có phiên bản/chữ ký hoặc checksum ngoài, thực hiện theo giao thức đã chọn. Một checksum của manifest cần căn cứ riêng, không thể tự chứng minh bằng một trường bên trong chính nội dung đang được xác thực mà không có quy tắc rõ.

### 9.2. Tầng vật lý

Với từng thành phần:

```text
Có đúng key và version cần đọc không?
Đã hoàn tất upload theo giao thức chưa?
Có thể đọc bằng danh tính pipeline không?
Kích thước đúng phạm vi byte không?
Checksum đúng thuật toán/phạm vi/biểu diễn không?
Bản đã xác minh có được cố định cho bước sau không?
```

Lỗi quyền hoặc endpoint không truy cập được khác với tệp thật sự không tồn tại. Phân loại đúng để retry/điều tra; không tự bỏ tệp đó khỏi danh sách kỳ vọng.

### 9.3. Tầng cấu trúc

Đọc bằng parser/schema đã xác định. Kiểm tra encoding, JSON/CSV/container, tên trường, kiểu, null theo điều kiện, schema version và số bản ghi theo hợp đồng.

Byte khớp có thể đi cùng schema không hỗ trợ. Nếu producer đổi quantity từ số thành chuỗi, checksum chỉ chứng minh đã nhận đúng dữ liệu mới, không làm parser cũ hiểu nó đúng.

Một tài liệu lỗi cần vùng cách ly/provenance, đồng thời tác động tới độ đầy đủ lô. Không tính `accepted_count` làm mẫu số mới rồi báo 100% hợp lệ trên phần đã bỏ lỗi.

### 9.4. Tầng nghiệp vụ và đối soát

Kiểm tra grain, khóa, phiên bản, phạm vi ngày/trạng thái/tiền tệ, quan hệ và các tổng kiểm soát. Tổng khớp có thể che hai lỗi bù nhau; so tập khóa/giá trị khi yêu cầu cần.

Với snapshot đầy đủ, tập key vắng có thể mang ý nghĩa xóa chỉ khi nguồn xác nhận snapshot đủ và cùng phạm vi. Một bộ tệp thiếu không được dùng làm căn cứ xóa hàng loạt ở đích.

### 9.5. Tầng đầu ra và thời gian sẵn sàng

Sau apply, xác minh số dòng/khóa/giá trị ở đích, độ mới, phiên bản và điều kiện truy cập. Nếu báo cáo cần trước 08:00, mốc đo phù hợp là khi người dùng nhận phiên bản đủ điều kiện, không chỉ lúc tải tệp xong.

Có thể READY_TO_APPLY nhưng chưa PUBLISHED. Có thể đã PUBLISHED tạm nhưng chưa FINAL. Tên trạng thái phải tương ứng hợp đồng, tránh một cờ READY dùng cho tất cả các ranh giới.

## 10. Trạng thái và metadata điều khiển

Một mô hình trạng thái khái niệm:

```text
DISCOVERED
→ DELIVERY_CONFIRMED
→ FILES_VERIFIED
→ DATA_VALIDATED
→ READY_TO_APPLY
→ APPLIED
→ PUBLISHED
```

Nhánh WAITING, QUARANTINED, BLOCKED hoặc FAILED cần lý do và phạm vi. Một số thao tác có thể chạy song song; trạng thái lô phải được tính từ những điều kiện thật, không chỉ từ thứ tự gọi hàm.

### 10.1. Bảng theo dõi tệp

```text
source_system, dataset, batch_id, manifest_version
file_id, expected_key/version
expected_size, expected_digest, algorithm, checksum_scope
received_reference, observed_size/digest
physical_verification_status
parse/schema_status, record_count
attempt_count, first_seen_at, last_checked_at
error_code và owner khi cần
```

Không lưu bí mật hoặc toàn payload vào bảng điều khiển chung. Dữ liệu lỗi chi tiết nằm ở vùng phù hợp, tham chiếu bằng định danh được phép.

### 10.2. Bảng theo dõi lô

```text
batch_identity và manifest_reference/version
expected_file_count/record_count theo hợp đồng
điều kiện nguồn/cutoff
validation_rule_version
readiness_status và reason_codes
run/operation_id
raw_commit/target_commit nếu áp dụng
published_product_version và thời điểm
```

`expected_file_count = actual_file_count` chưa đủ nếu hai tệp khác ID bị gộp hoặc có một tệp ngoài danh sách thay cho tệp bắt buộc. Cần kiểm tra tập thành phần, không chỉ số lượng.

## 11. Retry, checkpoint và nhiều consumer

### 11.1. Tách danh tính lô khỏi lần thử

B001 V1 là một đầu vào logic; các lần tải lại F2 là những attempt khác nhau. Nếu mỗi lần thử bị coi là batch mới, consumer có thể nạp lại cả lô và nhân payment.

Giữ attempt để vận hành, nhưng áp dữ liệu bằng danh tính/phiên bản đúng và cơ chế ghi lặp an toàn. Không dùng checksum làm khóa payment: hai file khác nhau có thể chứa cùng payment và một file được đóng gói khác có thể có digest khác dù dữ kiện nghiệp vụ giống nhau.

### 11.2. Tránh checkpoint đi trước bằng chứng tiếp nhận

Nếu tiến cursor nguồn trước khi giữ bền vững manifest/raw cần thiết, lỗi có thể làm tệp bị bỏ. Nếu apply đích xong nhưng trạng thái lô chưa cập nhật, lần sau có thể đọc/apply lại.

Cần biết ranh giới commit, khả năng xác minh hiệu ứng và cách phục hồi. Transaction một bảng không tự bao phủ object storage, nguồn và bộ điều phối ở hệ thống khác.

Một run ID chỉ có trong log không tự tạo idempotency. Nó phải được liên kết với cơ chế ghi hoặc phép đối soát thực sự để hỗ trợ quyết định không tạo hiệu ứng lặp.

### 11.3. Hai consumer cùng nhận một lô

Nếu hai tác vụ cùng thấy B001 READY rồi cùng append, khóa có thể bị lặp. Cần cơ chế claim/lease, điều phối hoặc giao dịch phù hợp, cùng bảo vệ ở đường ghi.

Claim cũng có lỗi giữa chừng: tác vụ giữ quyền có thể chết trước apply hoặc sau apply nhưng trước khi trả trạng thái. Cần timeout/khôi phục và xác minh target, không chỉ thu hồi claim rồi append lại vô điều kiện.

### 11.4. Khi producer gửi dữ liệu cũ sau dữ liệu mới

Một manifest cũ được phát lại không được tự thay đầu ra mới chỉ vì nó được nhận sau. Quy tắc version/source scope phải quyết định nó là gửi lại, backfill hay hiệu chỉnh hợp lệ.

Khi có V2 thay V1, cần biết V1 đã apply chưa và những khóa/kỳ nào bị ảnh hưởng. Đổi tên tệp hoặc batch ID mà không đối soát nội dung không tự tránh dữ liệu trùng.

## 12. Lịch, deadline và ngoại lệ

### 12.1. Đợi có giới hạn và trách nhiệm

Một pipeline có thể poll marker/manifest theo lịch, nhưng cần hạn chờ, phân loại lỗi và người xử lý. Retry lỗi mạng tạm thời khác với tệp thiếu vì nguồn chưa xuất xong.

Không tăng tần suất LIST vô hạn khi nguồn trễ. Request có thể tạo chi phí, tải và log; dùng cơ chế thông báo/sự kiện nếu phù hợp, nhưng vẫn xác minh manifest và dữ liệu trước apply.

Thông báo object mới cũng không tự chứng minh lô đủ hoặc sự kiện chỉ tới một lần. Cần xử lý gửi lại/mất tín hiệu theo khả năng hệ thống và có đối soát khi cần.

### 12.2. Công bố tạm phải có hợp đồng

Nếu đầu ra cho phép phần dữ liệu tạm, hiển thị phạm vi, file/khóa còn thiếu, cutoff, thời điểm cập nhật và mục đích được sử dụng. Không gắn nhãn chốt rồi chỉ ghi một lỗi trong log kỹ thuật.

Nếu không cho phép phần thiếu, giữ phiên bản phục vụ phù hợp hoặc phản hồi chưa sẵn sàng theo hợp đồng. Không tự bỏ một file khỏi manifest để đạt deadline.

### 12.3. Tệp rỗng và không có hoạt động

Có thể có manifest xác nhận lô hợp lệ không có bản ghi hoặc có file 0 byte theo một định dạng/quy ước cho phép. Cần phân biệt:

```text
Đã xác nhận không phát sinh
Producer chưa chạy
Truyền thất bại
Tệp bị cắt còn 0 byte
Không có quyền nhìn thấy dữ liệu
```

Một số định dạng nhị phân/container cần metadata ngay cả khi không có bản ghi; file 0 byte chưa chắc là một file hợp lệ. Kiểm tra theo định dạng và hợp đồng thực tế.

## 13. Phối hợp Spark, dbt, lakehouse và DataOps

### 13.1. Spark đọc một tập đầu vào đã cố định

Truyền danh sách file/manifest hoặc đọc snapshot đã được xác nhận theo khả năng engine. Không để một wildcard rộng kéo vào tệp tạm, file lỗi hoặc phiên bản cũ ngoài scope.

Các tùy chọn bỏ tệp hỏng hoặc dòng lỗi cần được đánh giá theo hợp đồng. Tác vụ hoàn tất sau khi bỏ một phần đầu vào không tự đủ điều kiện gắn nhãn đầy đủ.

Sau khi đọc, đối soát record/khóa và giữ provenance. Ghi lakehouse bằng cơ chế commit tương thích; file đầu vào verified không bảo đảm đường ghi đích không tạo hiệu ứng lặp khi retry.

### 13.2. dbt bắt đầu từ nguồn đủ điều kiện

Trên nền tảng được hỗ trợ, dbt tổ chức biến đổi, phụ thuộc và kiểm tra trên engine đích. Nó không tự chứng minh file đã bàn giao đầy đủ chỉ vì một bảng external đọc được.

Định nghĩa nguồn theo batch/snapshot đã READY, kiểm tra các tổng và điều kiện chất lượng thích hợp. Một mô hình chạy sau task tải cần đúng phiên bản/scope, không chỉ tên job thành công.

Với incremental, xử lý hiệu chỉnh manifest hoặc file thuộc ngày cũ cần đúng tập khóa/kỳ. Chỉ đọc file có ngày nhận hôm nay có thể bỏ phạm vi lịch sử phải sửa hoặc tính lại sai ngày.

### 13.3. Lakehouse quản lý bảng, consumer giữ đúng giao thức

Khi bảng dùng metadata/snapshot, consumer đọc qua giao thức tương thích. Không kiểm tra checksum của mọi file dưới root rồi coi chúng là toàn bộ bảng hiện hành; có thể có file lịch sử hoặc chưa commit.

Checksum đối tượng và kiểm tra snapshot là những bằng chứng khác nhau. Bảo trì tệp, hết hạn snapshot và dọn file cần đi qua cơ chế bảng; không xóa file cũ tùy ý sau khi một batch đã được áp.

### 13.4. DataOps giữ giao thức bàn giao có phiên bản

Lưu manifest schema, parser options, thuật toán/phạm vi checksum, code, quy tắc validation và điều kiện công bố. Khi đổi encoding, compression hoặc cách chia file, xem ảnh hưởng lên digest, record count và reader.

Lineage nên nối product version với batch/manifest version, các bản tệp đã xác minh, code và target commit phù hợp. Khi nguồn báo F2 sai, có thể tìm phạm vi đã dùng F2 mà không quét toàn lake.

Raw, file lỗi, manifest và log có quyền/vòng đời phù hợp. Backfill sau quyết định xóa không được tự đưa dữ liệu đã bị loại trở lại từ một tệp cũ dù checksum còn khớp.

## 14. Chỉ số và bộ kiểm chứng

| Chỉ số/ca | Điều cần thấy |
|---|---|
| Thời gian marker/manifest tới và file cuối đạt kiểm tra | Phân biệt trễ nguồn, truyền và validation |
| File thiếu/thừa/sai version | Tập đầu vào đúng manifest, không chỉ đúng count |
| Size đúng nhưng checksum sai | Không để kiểm tra size che nội dung bị thay |
| Digest byte nén so với giải nén | Thuật toán/phạm vi được áp nhất quán |
| Ghi đè sau xác minh | Bước apply đọc đúng phiên bản đã kiểm tra |
| Marker từ lô trước | Không dùng nó xác nhận lô hiện tại |
| Truyền xong nhưng schema sai | Chặn hoặc công bố tạm đúng chính sách |
| JSON/CSV có newline trong nội dung | Record count theo parser/hợp đồng, không đếm newline máy móc |
| Manifest đầy đủ nhưng nghiệp vụ thiếu nguồn | Đối soát phạm vi bắt buộc phát hiện |
| Apply thành công, checkpoint lỗi | Retry không nhân dữ kiện |
| Hai consumer cùng claim | Một hiệu ứng nghiệp vụ theo hợp đồng |
| Nguồn hiệu chỉnh V1 thành V2 | Thay thế có dấu vết và cập nhật đúng kỳ/khóa |
| Lô rỗng được xác nhận | Không nhầm không phát sinh với producer hỏng |
| Hết hạn bản input | Không báo backfill tái lập được khi bản đã mất |

Bộ thử dùng dữ liệu tổng hợp, phạm vi và trạng thái ban đầu rõ. Không diễn tập ghi đè/xóa trên input đang phục vụ ngoài kế hoạch được phép. Một vài lần chạy thành công không thay thế bảo đảm của dịch vụ và giao thức bàn giao.

Vận hành nên theo dõi số batch chờ theo lý do, tuổi chờ, checksum mismatch, số attempt, phần dữ liệu cách ly và tỷ lệ công bố đạt hạn. Mẫu số phải bao gồm các lô kỳ vọng không đến khi có căn cứ nguồn, không chỉ những lô đã được phát hiện.

## 15. Bài tập tự kiểm tra

### Bài 1: Tệp ổn định có đủ không?

Một file không đổi kích thước trong ba lần quan sát, mỗi lần cách một phút. Producer đang tạm dừng truyền vì mạng, chưa phát marker/manifest hoàn tất.

Có thể coi file đã bàn giao chưa? Hãy phân biệt tín hiệu heuristic với bằng chứng giao thức và nêu cách thiết kế để consumer không đọc dở.

### Bài 2: Marker và checksum

Dùng B001 lúc 07:00: marker đã có, F1 đạt, F2 cùng size nhưng digest sai, F3 thiếu.

Lô có READY_TO_APPLY không? Những điều kiện nào chưa đạt? Có được thay expected digest bằng observed digest rồi tiếp tục không?

### Bài 3: Phân biệt phạm vi checksum

Producer tính digest trên bytes của `payments.csv.gz`. Consumer giải nén, tính trên `payments.csv` rồi thấy khác.

Có đủ cơ sở kết luận truyền hỏng không? Cần thống nhất thuật toán/phạm vi/biểu diễn nào, và khi đổi newline/encoding có thể xảy ra điều gì?

### Bài 4: Cộng phần file đã có

Dùng dữ liệu chuẩn B001. Nếu chỉ có F1/F3 đúng, số payment và tổng phần đó là bao nhiêu? Nếu F1/F2 đúng nhưng thiếu F3 thì sao?

Vì sao 2/3 file không có nghĩa 2/3 số tiền? Trong thực tế chưa đọc được file lỗi, cần trình bày điều chưa biết thế nào?

### Bài 5: Kiểm tra rồi dùng nội dung khác

Consumer xác minh K version V1, producer ghi đè K bằng V2, sau đó tác vụ đọc K không chỉ định version.

Bằng chứng checksum V1 còn chứng minh input của tác vụ không? Nêu hai cách cố định đúng bản đã kiểm tra và những quyền/giao thức cần đi kèm.

### Bài 6: Apply xong nhưng trạng thái chưa cập nhật

B001 đã được ghi đúng vào đích với năm payment/tổng 550000. Client timeout trước cập nhật trạng thái APPLIED. Lần sau thấy B001 READY và muốn append lại.

Nguy cơ là gì? Cần xác minh danh tính batch, payment, version và hiệu ứng commit thế nào? Vì sao một marker hoàn tất ở nguồn không tự giải quyết retry ở đích?

## 16. Gợi ý tự đối chiếu

**Bài 1:** Chưa đủ căn cứ hoàn tất. Size ổn định có thể do writer tạm dừng; cần giao thức bàn giao như tên cuối có bảo đảm phù hợp, manifest/marker gắn scope hoặc commit được hỗ trợ. Consumer chỉ đọc phiên bản đã xác nhận, dùng chính bản cố định sau kiểm tra; heuristic có thể hỗ trợ quan sát nhưng không thay bằng chứng đó.

**Bài 2:** Chưa READY_TO_APPLY. F2 chưa đạt toàn vẹn và F3 chưa hiện diện/được xác minh. Marker không thay các điều kiện còn lại. Không sửa căn cứ digest để khớp bản nhận; cần điều tra/truyền lại hoặc nguồn phát hành hiệu chỉnh có phiên bản theo giao thức.

**Bài 3:** Chưa. Hai bên tính hai phạm vi byte khác nhau. Chốt digest của object nén hay dữ liệu giải nén, thuật toán và encoding kết quả. Đổi newline/encoding có thể giữ dữ liệu diễn giải gần tương tự nhưng đổi bytes/digest; đối soát ngữ nghĩa là phép kiểm tra riêng với hợp đồng rõ.

**Bài 4:** F1/F3 có ba payment tổng 200000. F1/F2 có bốn payment tổng 500000. Hai phần đều có hai file nhưng giá trị khác. Độ bao phủ file không tự là độ bao phủ payment/tiền. Khi chưa có căn cứ số tiền phần lỗi, ghi tổng đã xác định và phần chưa đủ điều kiện, không gán nó bằng 0 hoặc công bố một sai số chắc chắn chưa biết.

**Bài 5:** Không, nếu bước dùng thực sự đọc V2. Có thể giữ key phiên bản bất biến, đọc đúng version/generation trong manifest, hoặc dùng bản nhận riêng đã xác minh/snapshot được quản lý. Quyền ngăn sửa tùy ý và consumer tuân đúng đường đọc là phần bắt buộc của cách thiết kế; tên thư mục immutable không tự thực thi điều đó.

**Bài 6:** Append lại có thể nhân payment và tổng. Tra batch/manifest version, operation/target commit cùng khóa/phiên bản payment, dùng cơ chế ghi lặp an toàn và đối soát đầu ra trước quyết định retry. Marker nguồn chỉ xác nhận bàn giao, không biết đích đã commit gì. Giữ metadata attempt để điều tra mà không coi mọi attempt là batch nghiệp vụ mới.

## 17. Ghi nhớ

Tệp xuất hiện, truyền hoàn tất, checksum khớp và dữ liệu sẵn sàng là những kết luận cần bằng chứng riêng. Manifest/marker chỉ có ích trong giao thức rõ; checksum cần đúng byte/version và không thay thế schema, độ đầy đủ hay ngữ nghĩa nghiệp vụ.

Cố định tập đầu vào đã kiểm tra, giữ trạng thái theo phạm vi, xử lý retry bằng danh tính/phiên bản và công bố sau điều kiện đầu cuối. Cách làm này giúp thu thập theo lô với Spark, dbt, warehouse hoặc lakehouse trong DataOps tránh đọc dở, bỏ sót và nhân dữ liệu dù các tệp trông đã có đủ.