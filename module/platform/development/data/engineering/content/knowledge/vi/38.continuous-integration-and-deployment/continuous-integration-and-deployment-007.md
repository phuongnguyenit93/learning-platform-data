# Lập kế hoạch rollback mã và phục hồi dữ liệu tương ứng

## Mục tiêu học tập

Khi một bản triển khai pipeline gặp lỗi, việc đưa mã nguồn về commit trước đó không nhất thiết đưa **dữ liệu** về trạng thái đúng. Bản mã lỗi có thể đã ghi đè bảng, nhân đôi dữ liệu khi retry, thay đổi schema, làm sai kết quả dbt, hoặc đẩy sự kiện không chính xác đến consumer. Ngược lại, khôi phục toàn bộ bảng về một snapshot cũ có thể làm mất những bản ghi hợp lệ vừa xuất hiện sau thời điểm snapshot.

Bài này thuộc chương **CI và triển khai** của module **DATA_ENGINEERING**: thiết kế kho dữ liệu/lakehouse, xây dựng luồng xử lý batch và real-time, điều phối tác vụ, kiểm tra chất lượng, lineage, và vận hành với dbt, Spark cùng các công cụ DataOps. Trọng tâm là lập một kế hoạch khôi phục có thể **thực thi, kiểm chứng và điều phối** khi mã và dữ liệu thay đổi cùng một đợt phát hành.

Sau bài học, người học có thể:

1. Phân biệt **rollback mã**, **rollback dữ liệu**, **sửa dữ liệu tiến tới (forward repair)**, **replay/backfill** và **compensation**.
2. Gắn một lần phát hành với commit, artifact, job run, schema, snapshot và downstream consumer để xác định phạm vi ảnh hưởng.
3. Chọn chiến lược phục hồi phù hợp cho bảng append, merge/upsert, overwrite, bảng có time travel và pipeline Spark streaming.
4. Thiết kế quy trình chặn ghi, tạo bằng chứng, khôi phục, đối soát, nối lại xử lý và truyền thông.
5. Đặt RPO/RTO, điều kiện kích hoạt, các cổng phê duyệt và diễn tập rollback vào CI/CD.
6. Phân tích tình huống có dữ liệu sai xen lẫn bản ghi hợp lệ để tránh khôi phục làm mất dữ liệu mới.

## 1. Vì sao rollback mã và phục hồi dữ liệu là hai việc khác nhau?

Xét một pipeline:

```mermaid
flowchart LR
    A["raw.orders<br/>amount_cents"] --> B["dbt: stg_orders"]
    B --> C["dbt: fct_revenue"]
    C --> D["Spark: daily_revenue"]
    D --> E["gold.daily_revenue"]
    E --> F["Dashboard / Consumer"]
```

Trong phiên bản ổn định, `amount_cents=85000` được chuyển thành `amount=850.00`. Một lần phát hành mới vô tình bỏ phép chia cho 100, khiến kết quả doanh thu bị phóng đại. Khi phát hiện, nhóm vận hành có thể đưa code về commit trước đó. Tuy nhiên, bảng `gold.daily_revenue` đã chứa kết quả sai, cache BI có thể đã lấy số sai, và job downstream có thể đã lưu snapshot của dữ liệu này.

Cần phân biệt các hành động:

| Hành động | Thay đổi gì? | Khi nào phù hợp? | Điều không tự giải quyết |
| --- | --- | --- | --- |
| **Code rollback** | Triển khai lại mã, image, cấu hình hoặc artifact của phiên bản trước | Bản mới có lỗi và phiên bản cũ còn tương thích | Không xóa dữ liệu đã ghi sai |
| **Data rollback / restore** | Đưa dataset về một trạng thái/snapshot trước đó | Có snapshot hợp lệ và có thể chấp nhận ảnh hưởng lên các ghi sau snapshot | Có thể mất bản ghi hợp lệ về sau; không hoàn tác external side effects |
| **Forward repair** | Ghi dữ liệu sửa đúng lên trạng thái hiện tại | Có dữ liệu đúng và cần giữ các thay đổi mới hợp lệ | Cần logic sửa, kiểm thử và khả năng chạy lặp |
| **Replay / backfill** | Chạy lại có kiểm soát từ nguồn tin cậy trong một phạm vi thời gian/offset | Có lịch sử nguồn còn giữ và phép tính tái lập được | Có thể gây trùng/ghi đè nếu sink không idempotent |
| **Compensation** | Thực hiện hành động bù cho tác dụng phụ đã xảy ra | Đã phát sự kiện, cập nhật hệ thống ngoài hoặc gửi thông báo | Không nhất thiết đảo ngược hoàn toàn trải nghiệm hay giao dịch đã diễn ra |

Một quyết định khôi phục đầy đủ phải trả lời: **đưa mã về phiên bản nào, dữ liệu nào cần sửa, dữ liệu hợp lệ nào phải giữ, consumer nào cần được xử lý, và bằng chứng nào chứng minh đã phục hồi?**

## 2. Xác định trạng thái đúng trước khi chọn lệnh khôi phục

### 2.1. Mục tiêu khôi phục và thời điểm nhất quán

**Recovery Point Objective (RPO)** mô tả lượng dữ liệu mất tối đa có thể chấp nhận trong một sự cố; **Recovery Time Objective (RTO)** mô tả thời gian tối đa mục tiêu để khôi phục dịch vụ. Hai chỉ số là mục tiêu vận hành cần thỏa thuận, không phải bảo đảm tự động từ việc có snapshot.

Ví dụ minh họa cho bảng doanh thu:

- **RPO mục tiêu:** không làm mất bản ghi đơn hàng hợp lệ đã commit.
- **RTO mục tiêu:** bảng gold phục vụ được dữ liệu đúng trong 60 phút sau khi tuyên bố sự cố.
- **Giới hạn dữ liệu:** có thể chạy lại tối đa 3 ngày đơn hàng đến trễ từ nguồn tin cậy.
- **Tiêu chí thành công:** đơn hàng không bị mất hoặc đếm trùng; tổng tiền đúng đơn vị, dashboard và các consumer được đồng bộ lại.

Các con số chỉ minh họa cách viết yêu cầu. Nếu nguồn đã hết thời gian lưu giữ hoặc sink ngoài không thể hoàn tác, RPO bằng 0 có thể không đạt. Runbook phải ghi rõ điều này trước khi hứa thời gian khôi phục.

**Recovery point** của mã và dữ liệu thường khác nhau:

- Commit `C41` có thể là **phiên bản mã tốt cuối**.
- Snapshot `V41` của bảng gold là **trạng thái dữ liệu tốt trước sự cố**.
- Sau đó có snapshot `V42` chứa dữ liệu sai, nhưng cũng có thể có snapshot `V43` chứa thêm một phần dữ liệu hợp lệ.

Không mặc định `C41` tương ứng một-một với `V41`: một commit có thể được chạy nhiều lần; một snapshot có thể do job hoặc tác giả khác ghi.

### 2.2. Dựng mốc thời gian từ bằng chứng

Một bảng timeline cho mỗi sự cố nên có:

| Thời điểm minh họa | Sự kiện | Bằng chứng phải tra |
| --- | --- | --- |
| 09:00 | Phiên bản ổn định hoàn tất | Commit C41, image digest, dbt/Spark run IDs, snapshot V41 |
| 09:10 | Deploy C42 | Release ID, actor, artifact, cấu hình, thời điểm bật feature |
| 09:15 | Job phiên bản lỗi ghi bảng | Query ID/Spark run ID, transaction hoặc snapshot V42 |
| 09:30 | Có thêm dữ liệu hợp lệ do một luồng ghi khác | Event/run và commit V43, nguồn gốc của bản ghi |
| 09:35 | Cảnh báo đối soát doanh thu | Metric sai lệch, alert, dashboard đã đọc dữ liệu |
| 09:40 | Dừng vùng ghi bị ảnh hưởng | Trạng thái scheduler/stream, checkpoint và offset đã ghi nhận |

Thời điểm trong bảng là **dữ liệu giả định**, không phải lịch chạy thực tế. Cần dùng timezone thống nhất và biết chính xác ranh giới commit của nguồn/sink. Trong streaming, thời gian sự kiện (*event time*), thời gian xử lý (*processing time*) và thời gian ghi vào sink có thể khác nhau.

## 3. Release manifest: liên kết mã, dữ liệu và môi trường

Muốn rollback có thể tái hiện, CI/CD cần lưu đủ thông tin để triển khai lại đúng phiên bản và xác định dữ liệu mà phiên bản đó đã chạm tới.

| Nhóm bằng chứng | Trường nên lưu | Mục đích |
| --- | --- | --- |
| Mã | Git commit SHA, tag release, PR/change ID | Tìm chính xác logic đã phát hành |
| Build | Image digest, wheel/JAR hash, dependency lock, Java/Python/Spark runtime | Tránh phụ thuộc image tag có thể bị ghi đè |
| dbt | dbt/adapter version, `manifest.json`, `run_results.json`, target/profile và invocation ID | Biết model, mapping, schema và kết quả run |
| Spark | Application/job ID, run ID, code artifact, config, input/output, checkpoint ID khi có | Tìm lần chạy bị ảnh hưởng và trạng thái |
| Orchestration | DAG/workflow version, schedule, tham số, retry, backfill range | Tái hiện cửa sổ xử lý |
| Dữ liệu | Catalog, table, partition, transaction/snapshot version, watermarks | Chọn đúng điểm phục hồi và vùng cần sửa |
| Consumer | Data contract version, lineage, danh sách consumer, SLA, các bản export | Xác định phạm vi lan truyền và cách thông báo |
| Kiểm chứng | CI run, data tests, đối soát, người phê duyệt | Có chứng cứ để rollback hoặc tiếp tục triển khai |

Ví dụ metadata tối thiểu cho một release; đây là **schema minh họa nội bộ**, không phải định dạng bắt buộc của công cụ:

```yaml
release_id: revenue-2026-11-02-r42
environment: production
git_commit: C42
image_digest: "sha256:<digest-thuc-te>"
dbt:
  manifest_ref: "artifact://revenue/r42/manifest.json"
  run_results_ref: "artifact://revenue/r42/run_results.json"
spark:
  job_name: daily_revenue
  artifact_ref: "artifact://revenue/r42/daily_revenue.whl"
  run_id: "spark-run-042"
inputs:
  - "raw.orders"
outputs:
  - "gold.daily_revenue"
output_snapshot_before: V41
output_snapshot_after: V42
change_id: CHANGE-042
```

Các tham chiếu trong ví dụ là placeholder; ở hệ thống thật cần dùng định danh đầy đủ, endpoint, quyền và checksum của artifact. Với lakehouse hỗ trợ time travel, phải lưu **snapshot/version ID của đúng table và môi trường**, vì version 41 ở bảng A không có quan hệ với version 41 ở bảng B.

Không ghi secret, password, token đăng nhập hoặc nội dung PII vào release manifest. Giữ lịch sử triển khai theo chế độ chỉ đọc và kiểm soát quyền sửa để phục vụ điều tra.

## 4. Phân loại mức tác động và quyết định khôi phục

Trước khi sửa, lập bản đồ:

```mermaid
flowchart TD
    A["Phát hiện dữ liệu sai sau deploy"] --> B["Xác định run + vùng output bị ảnh hưởng"]
    B --> C{"Có ghi dữ liệu sai?"}
    C -- Không --> D["Rollback mã/cấu hình và xác minh"]
    C -- Có --> E{"Còn bản ghi hợp lệ mới sau điểm tốt?"}
    E -- Không --> F["Đánh giá restore snapshot hợp lệ"]
    E -- Có --> G["Chọn sửa chọn lọc hoặc replay từ nguồn"]
    F --> H["Kiểm thử, phê duyệt, phục hồi"]
    G --> H
    H --> I{"Consumer / side effect đã nhận dữ liệu?"}
    I -- Có --> J["Đồng bộ lại / compensation / thông báo"]
    I -- Không --> K["Xác minh end-to-end"]
    J --> K
    D --> K
```

| Tình huống | Phương án thường phù hợp | Cần kiểm tra trước |
| --- | --- | --- |
| Mã lỗi nhưng chưa ghi dữ liệu | Rollback mã, chạy smoke test | Phiên bản cũ có còn đọc được schema/config hiện tại không? |
| Ghi sai toàn bộ một partition; không có write hợp lệ sau đó | Restore/replace partition từ snapshot đúng hoặc tính lại từ raw | Snapshot còn nguyên và đúng khoảng dữ liệu? |
| Dữ liệu sai xen giữa bản ghi hợp lệ | Forward repair, MERGE theo khóa hoặc replay có giới hạn | Cách bảo toàn bản ghi tốt, kiểm soát duplicates và concurrency |
| Append nhầm các dòng trùng | Xác định run/batch ID rồi xóa bù/rebuild theo khóa | Có phân biệt được dòng do run lỗi tạo và dòng hợp lệ không? |
| `overwrite` làm mất bảng/partition | Snapshot restore hoặc rebuild từ nguồn, nếu khả dụng | Time travel/backup còn dữ liệu vật lý; có consumer đang đọc? |
| Đổi schema breaking | Phục hồi tương thích view/contract, expand–migrate hoặc forward fix | Mã cũ có còn chạy với schema đã thay đổi không? |
| Structured Streaming lỗi logic/state | Dừng có kiểm soát, lập kế hoạch offset/checkpoint, sửa/replay | Trạng thái và sink có thể chạy lặp mà không nhân đôi không? |
| Dữ liệu sai đã phát cho đối tác | Thông báo, phát bản sửa, thu hồi theo hợp đồng hoặc compensation | Không thể giả định file/event đã gửi có thể bị “rollback” |

**Điểm mấu chốt:** restore snapshot toàn bảng chỉ là một trong các lựa chọn. Nếu một writer hợp lệ đã ghi dữ liệu sau snapshot được chọn, restore có thể khiến **dữ liệu đúng biến mất**. Phải kiểm tra commit history và ownership của từng write.

## 5. Chuẩn bị rollback ngay trong quá trình phát triển và CI/CD

### 5.1. Trước merge: làm rõ đường quay lại

Một PR đổi pipeline nên mô tả:

1. Bảng/topic/path và contract nào đổi, input/output có thể bị ảnh hưởng.
2. Có thay schema, state, khóa, partition, semantics, lịch hoặc checkpoint không?
3. Mã cũ có tương thích với schema mới? Nếu không, cần adapter/view hay sửa tiến tới?
4. Có snapshot/backup được kiểm tra khả năng đọc lại không? Retention bao lâu?
5. Nếu job chạy lại, kết quả có **idempotent** không? Dùng khóa/run ID/watermark nào để phân biệt dữ liệu đã ghi?
6. Dữ liệu đến trễ và consumer downstream được phục hồi như thế nào?
7. Ai quyết định dừng job, restore dữ liệu, mở lại ghi và thông báo consumer?

Đối với thay đổi breaking, ưu tiên **expand → migrate → contract**: công bố cấu trúc mới trong khi duy trì giao diện cũ đủ lâu, chuyển consumer có chứng cứ, rồi mới loại cấu trúc cũ. Cách này tăng cơ hội rollback ứng dụng khi chưa thể rollback schema.

### 5.2. Gate phát hành và artifact bất biến

Một CI/CD pipeline tham khảo:

```mermaid
flowchart LR
    PR["PR + review"] --> F["Format/lint/static checks"]
    F --> U["Unit + contract tests"]
    U --> I["Integration + data quality"]
    I --> B["Build artifact + pin digest"]
    B --> R["Release manifest + recovery plan"]
    R --> A{"Approval / readiness"}
    A -- Pass --> C["Canary / deploy"]
    C --> M["Theo dõi chất lượng + SLA"]
    M -- Sai ngưỡng --> X["Điều tra + recovery runbook"]
```

Các kiểm tra nên phân theo rủi ro:

- **Đối với dbt:** parse/compile theo đúng adapter và target kiểm thử; kiểm tra contracts, keys, null, business fixtures và dependency downstream. `dbt build` chỉ chạy ở môi trường cho phép ghi và có test data phù hợp.
- **Đối với Spark:** unit test phép biến đổi; integration test với dữ liệu có trùng, null, late-arriving, retry; kiểm tra write mode, partition, checkpoint khi đổi streaming.
- **Đối với lakehouse:** thử đọc snapshot cũ, chạy restore/rebuild trên **bản sao cách ly**, xác minh retention và quyền cần thiết. Việc có lệnh time travel không bảo đảm file dữ liệu cũ vẫn còn sau quá trình dọn dẹp.
- **Đối với orchestration:** kiểm tra retry/backfill, trùng lịch, thứ tự job, quyền pause/resume và báo động khi mất SLA.
- **Đối với consumer:** kiểm tra data contract, lineage, quyền truy cập và thay đổi metric.

Không triển khai lại chỉ dựa vào tag mutable như `latest`. Rollback mã cần artifact từng được kiểm thử, ví dụ image theo digest hoặc wheel/JAR có checksum. Mã cũ có thể cần cấu hình/secret và tương thích môi trường hiện tại; phải diễn tập những phụ thuộc này trước khi gặp sự cố.

### 5.3. Chặn phát hành khi chưa có phương án phục hồi

Các trường hợp nên đưa vào chính sách cổng duyệt:

| Dấu hiệu rủi ro | Yêu cầu trước release |
| --- | --- |
| Dùng `overwrite` trên bảng có lịch sử | Chứng minh phạm vi ghi, backup/snapshot và cách giữ commit hợp lệ |
| Thay khóa của MERGE hoặc định nghĩa metric | Test dữ liệu trùng/late, đối soát với metric owner |
| Đổi nguồn hoặc state của stream | Thiết kế migration checkpoint/offset, chạy canary và xác nhận sink idempotent |
| Thay schema breaking | Contract diff, kế hoạch thông báo và compatibility/rollback |
| Có tác dụng phụ ra bên ngoài | Phương án phát bản sửa/compensation, người có thẩm quyền duyệt |
| Không có snapshot hoặc raw retention đủ dài | Rõ ràng về RPO thực tế, phương án rebuild và rủi ro còn lại |

## 6. Hiểu các cơ chế dữ liệu trước khi khôi phục

### 6.1. Append, overwrite, upsert và giới hạn idempotency

| Cách ghi | Rủi ro khi chạy lại | Thiết kế giảm rủi ro |
| --- | --- | --- |
| Append | Cùng batch có thể được ghi hai lần | Idempotent sink, dedup theo khóa/batch ID, transaction hoặc replace vùng ghi |
| Full overwrite | Có thể xóa toàn bộ lịch sử hoặc ghi dữ liệu thiếu khi job lỗi | Snapshot, ghi staging rồi atomic publish, backup/restore đã thử |
| Partition overwrite | Chỉ an toàn nếu partition đích được xác định chính xác | Guardrail phạm vi partition và đối soát các partition không đổi |
| MERGE/upsert | Khóa không duy nhất hoặc update sai có thể làm mất/nhân dữ liệu | Kiểm thử uniqueness, nguồn canonical, điều kiện matching rõ |
| Streaming sink | Retry, checkpoint hoặc job restart có thể phát lại | Transaction/batch ID, idempotency, kiểm thử phục hồi theo connector |
| Export/file ngoài hệ thống | File cũ có thể đã được tải hoặc cache | Version file, thông báo, manifest thay thế, quy trình thu hồi nếu được hỗ trợ |

**Exactly-once** là thuộc tính phải xác minh trên **toàn đường đi từ nguồn qua checkpoint đến sink**, không được suy ra chỉ vì Spark Structured Streaming hỗ trợ checkpoint. Với sink tự xây hoặc side effect như gọi HTTP API, có thể cần idempotency key và thiết kế bù trừ.

### 6.2. Time travel, snapshot và restore

Lakehouse như Delta Lake hoặc Apache Iceberg cung cấp cơ chế snapshot/transaction metadata. Tùy engine và phiên bản, có thể truy vấn trạng thái cũ hoặc khôi phục bảng. Tuy nhiên:

- Thời gian còn giữ version metadata và data files phụ thuộc cấu hình **retention**, cleanup và vacuum/expiration.
- Snapshot của **một bảng** không tự tạo snapshot nhất quán cho nhiều bảng trong cùng pipeline.
- Lệnh restore có thể tạo một **commit mới** làm bảng nhìn giống trạng thái cũ; không mặc định xóa toàn bộ lịch sử commit và không tự khôi phục downstream.
- Với Iceberg, thủ tục rollback/snapshot management có điều kiện và cú pháp khác Delta. Với Hudi cũng có timeline và semantics riêng. Cần kiểm tra bản engine đang dùng.
- Khi nhiều writer hoạt động, phải điều phối concurrency và kiểm chứng các commit hợp lệ có bị mất hiệu lực hay không.

Ví dụ truy vấn **chỉ đọc** với cú pháp Delta SQL ở môi trường có hỗ trợ:

```sql
-- Minh họa: xem trạng thái dữ liệu tốt trước khi sửa.
-- Chỉ áp dụng khi table/version tồn tại và engine hỗ trợ.
SELECT order_id, amount
FROM gold.order_revenue VERSION AS OF 41
WHERE order_date = DATE '2026-11-02';
```

Lệnh trên không thể chạy nguyên xi trên mọi kho dữ liệu. Không thực thi lệnh `RESTORE` trên production chỉ từ việc thấy kết quả version 41 đúng: phải kiểm tra các commit từ version 42 trở đi, snapshot retention, quyền, canary, consumer và phương án phục hồi lại trạng thái hiện tại nếu lựa chọn sai.

### 6.3. Backfill và xử lý bản ghi đến trễ

Backfill cần có **ranh giới dữ liệu**:

- Khoảng event time hoặc business date cần tính lại.
- Snapshot/offset nguồn dùng làm chuẩn để tránh kết quả thay đổi trong khi kiểm thử.
- Khóa nghiệp vụ và thứ tự xử lý update/delete, nhất là với CDC.
- Chính sách với sự kiện trễ, duplicate, tombstone và dữ liệu ngoài cửa sổ.
- Đường ghi vào staging, điều kiện publish và cách chạy lại an toàn.

Khi tính lại một partition từ raw, đọc toàn bộ nguồn hợp lệ cho partition đó theo snapshot/watermark đã chốt. Nếu chỉ đọc các bản ghi được sửa, có thể bỏ sót các dòng khác vốn cần trong kết quả tổng hợp.

## 7. Runbook phục hồi theo từng giai đoạn

Runbook sau áp dụng cho pipeline batch hoặc lakehouse nói chung. Quyền thực hiện các bước trên môi trường production phải theo cơ chế phê duyệt của tổ chức.

### Giai đoạn A — Phát hiện và cô lập

1. **Tuyên bố sự cố:** ghi incident ID, thời điểm, severity, owner và tiêu chí kích hoạt. Ví dụ: doanh thu tăng bất thường 100 lần so với dữ liệu nguồn.
2. **Ngăn tiếp tục tạo dữ liệu sai:** pause scheduler, dừng release rollout hoặc cô lập writer bị lỗi bằng cách phù hợp; tránh để retry tự động tiếp tục gây hại.
3. **Bảo toàn bằng chứng:** release manifest, query/job IDs, snapshot history, checkpoint/offset, log đã khử thông tin nhạy cảm và số liệu DQ.
4. **Xác định phạm vi:** dataset/partition/date range, input, consumer và lịch downstream đã đọc trạng thái sai.
5. **Không làm mất dữ liệu mới:** ghi nhận writer khác, các commit sau thời điểm tốt cuối, event đang nằm trong queue và tiến độ ingestion.

**Dừng writer** có thể ảnh hưởng SLA/throughput. Trên hệ thống nhiều writer, cần phối hợp owner để chọn điểm dừng nhất quán; không tắt toàn cluster khi chỉ một job bị lỗi nếu có phương án cô lập an toàn hơn.

### Giai đoạn B — Chọn chiến lược và phê duyệt

6. **Chọn phiên bản mã ổn định** và xác nhận tương thích với schema/data contract hiện tại.
7. **Chọn cách phục hồi dữ liệu:** restore snapshot, sửa chọn lọc, replay/backfill, hoặc kết hợp. Viết rõ vùng dữ liệu, RPO/RTO dự kiến và các commit hợp lệ phải giữ.
8. **Thử trên staging/copy:** phục hồi snapshot vào bản sao hoặc chạy job sửa trên dữ liệu cách ly, đối soát khóa, số lượng và giá trị.
9. **Review và phê duyệt:** người phụ trách dataset, vận hành và consumer/metric owner nếu kết quả nghiệp vụ bị ảnh hưởng. Ghi lý do lựa chọn và điều kiện dừng/rollback của chính thao tác phục hồi.

### Giai đoạn C — Thực thi phục hồi

10. **Rollback mã nếu phù hợp**, pin đúng artifact và cấu hình; chạy smoke test không ghi sai production.
11. **Tạo bản an toàn trước sửa:** lưu snapshot/metadata/version hiện tại, phục vụ trường hợp phương án phục hồi cần điều chỉnh.
12. **Tính hoặc đọc lại dữ liệu chuẩn** vào staging. Không ghi đè dữ liệu production trước khi đạt kiểm tra đầu vào.
13. **Publish bản sửa** bằng transaction/atomic replace/MERGE có giới hạn tùy khả năng engine; dùng điều kiện khóa hoặc partition rõ ràng.
14. **Replay downstream cần thiết:** chạy lại model, aggregate, cache hoặc phát bản sửa cho consumer; dùng ID riêng để phân biệt lần sửa với lần chạy cũ.

Không dùng câu lệnh sửa/xóa không có điều kiện phạm vi nếu mục đích chỉ khôi phục một tập ngày. Khi script cần chạy lại vì timeout, phải biết thao tác trước đã commit hay chưa; nếu không có idempotency, một lần retry có thể gây sai lần nữa.

### Giai đoạn D — Kiểm chứng và nối lại xử lý

15. **Đối soát từ nguồn đến sink:** schema, số bản ghi, khóa, null, tổng tiền, ngày/partition, cập nhật/delete, không có dòng trùng ngoài mong đợi.
16. **Xác minh consumer:** kết quả dashboard/metric, refresh cache, các job đã đọc sai, API/export và SLA tương ứng.
17. **Theo dõi canary và mở lại lịch:** xem lỗi, độ trễ, throughput, checkpoint, DQ và trạng thái backlog trước khi chạy bình thường.
18. **Truyền thông kết quả:** nêu dữ liệu bị ảnh hưởng, phạm vi đã sửa, giới hạn còn lại, thời điểm xác nhận, owner và hành động tiếp theo.
19. **Postmortem:** xác định vì sao CI/test/monitoring không phát hiện lỗi, cập nhật gate và diễn tập hồi phục.

Chỉ đánh dấu **recovered** khi tiêu chí đã công bố được kiểm chứng. “Job chạy xanh” không đủ nếu kết quả vẫn sai hoặc consumer vẫn đọc cache cũ.

## 8. Tình huống tính toán: bản ghi sai xen lẫn dữ liệu hợp lệ

### 8.1. Dữ liệu và timeline

Giả định bảng `gold.order_revenue` lưu một dòng trên mỗi đơn hàng, khóa là `order_id`, cột `amount` ở đơn vị tiền chính. Hệ thống nhận số tiền từ `raw.orders.amount_cents`; ở ví dụ này quy tắc đúng là **amount = amount_cents / 100**. Tất cả đơn thuộc ngày `2026-11-02`, cùng một đồng tiền và không có hoàn tiền.

| Đơn hàng | `amount_cents` | Giá trị đúng `amount` |
| --- | ---: | ---: |
| O-101 | 85000 | 850.00 |
| O-102 | 12000 | 120.00 |
| O-103 | 3000 | 30.00 |

Các sự kiện:

| Bước | Nội dung | Trạng thái bảng |
| --- | --- | --- |
| Snapshot **V41**, 09:00 | Đã xử lý O-101 và O-102 đúng | 850.00 + 120.00 = **970.00** |
| Snapshot **V42**, 09:15 | Job lỗi cập nhật lại hai đơn nhưng dùng cents như đơn vị tiền | O-101 = 85000.00, O-102 = 12000.00; tổng **97000.00** |
| Snapshot **V43**, 09:30 | Một writer độc lập, đã kiểm chứng, bổ sung O-103 đúng | O-103 = 30.00; các giá trị sai của hai đơn cũ vẫn tồn tại |
| 09:35 | Cảnh báo sai lệch kích hoạt | Tổng hiện hành **97030.00**, tổng đúng phải là **1000.00** |

**V41 là trạng thái tốt cho hai đơn cũ nhưng không chứa O-103.** Khôi phục toàn bảng về V41 sẽ làm mất O-103, dù đây là bản ghi hợp lệ phát sinh sau đó. Vì vậy trong tình huống này, phương án ưu tiên là tính lại vùng bị ảnh hưởng và **giữ O-103**, hoặc sửa chọn lọc O-101/O-102 với chứng cứ đầy đủ.

### 8.2. Cách tính lại có kiểm soát

Nguồn sự thật là snapshot hợp lệ của `raw.orders` gồm cả ba đơn, chỉ một dòng hợp lệ/`order_id`. Đầu tiên xây dữ liệu kỳ vọng trong staging **chưa đụng bảng production**:

```sql
-- SQL minh họa cho engine hỗ trợ CAST và DECIMAL.
-- Chốt snapshot/watermark raw thực tế trước khi chạy.
CREATE TABLE staging.order_revenue_repair AS
SELECT
    order_id,
    order_date,
    CAST(amount_cents / 100.0 AS DECIMAL(18, 2)) AS amount
FROM raw.orders
WHERE order_date = DATE '2026-11-02';
```

Trong thực tế cần kiểm tra quy tắc làm tròn, kiểu numeric, null, trùng khóa, đồng tiền, hoàn tiền và dữ liệu CDC. Lệnh `CREATE TABLE` ở trên minh họa cách chuẩn bị staging; cú pháp có thể khác theo engine. Staging phải nằm trong không gian riêng của sự cố và được làm sạch theo chính sách sau khi hoàn tất.

Trước khi publish, đối chiếu:

```sql
SELECT
    COUNT(*) AS row_count,
    COUNT(DISTINCT order_id) AS distinct_orders,
    SUM(amount) AS total_amount
FROM staging.order_revenue_repair
WHERE order_date = DATE '2026-11-02';
```

Kỳ vọng: `row_count = 3`, `distinct_orders = 3`, `total_amount = 1000.00`. Cũng cần so sánh tập khóa bằng phép difference hai chiều và kiểm tra mọi ngày **ngoài phạm vi sửa** không thay đổi.

Chỉ sau khi đạt gate, chọn cách publish mà engine hỗ trợ: **atomic replacement cho partition ngày 2026-11-02**, hoặc `MERGE` theo khóa với điều kiện và xử lý hàng bị xóa rõ ràng. Lưu ý `MERGE` thông thường không xóa các hàng chỉ tồn tại ở target nếu không khai báo logic xóa; vì thế không thể tùy ý thay một lệnh replace partition bằng MERGE khi bài toán có deleted records.

### 8.3. Nếu vẫn muốn restore snapshot V41 thì sao?

Phải xác minh có cách **bảo toàn và áp dụng lại O-103** an toàn trước/sau restore, cùng các write hợp lệ khác. Khi có nhiều consumer ghi đồng thời, một chuỗi “restore rồi append lại” không tự bảo đảm atomic consistency; consumer có thể đọc trạng thái trung gian và một retry có thể phát lại O-103 thành hai bản ghi. Nếu không chứng minh được sự an toàn này, nên dùng forward repair hoặc snapshot dữ liệu đúng mới được tính và publish theo transaction.

Trong bảng tổng hợp theo ngày, một sai lầm khác là lấy tổng 970.00 của V41 rồi **cộng thêm 30.00** từ O-103 mà không xét cập nhật, hủy/hoàn hoặc dữ liệu đến trễ khác. Chiến lược robust hơn là tính lại toàn bộ partition từ nguồn canonical theo watermark đã xác nhận.

## 9. Trường hợp dbt: rollback model và dữ liệu materialized

### 9.1. Code rollback không đảm bảo model trở lại đúng

Ví dụ model dbt staging sai:

```sql
-- Phiên bản lỗi
SELECT
    order_id,
    order_date,
    CAST(amount_cents AS DECIMAL(18, 2)) AS amount
FROM {{ source('sales', 'orders') }}
```

Phiên bản đúng cần chia cho 100 với quy tắc casting/rounding phù hợp. Nếu chỉ revert file SQL trong Git rồi deploy, các bảng đã được tạo bằng bản sai **vẫn mang dữ liệu sai** đến khi được rebuild/repair. Với materialization `incremental`, một lần chạy có thể chỉ xử lý hàng mới, không sửa các hàng sai của run trước.

Chuỗi xử lý phù hợp:

1. Xác định commit/artifact dbt ổn định, model bị ảnh hưởng, `manifest.json`, `run_results.json` và run ID.
2. Dùng lineage để tìm downstream, nhất là các model/marts và job Spark đọc cột `amount`.
3. Xác định cách materialize: view, table, incremental, snapshot, ephemeral. **View** có thể thay đổi kết quả theo định nghĩa mới khi được truy vấn; **table/incremental** thường cần công việc ghi dữ liệu bổ sung.
4. Xây model sửa và kiểm thử ở môi trường cách ly; kiểm tra các partition, uniqueness, accepted values, số tiền và business contract.
5. Thực hiện rebuild/repair có giới hạn, kiểm soát phụ thuộc và race với lịch điều phối; sau đó chạy lại downstream theo thứ tự cần thiết.

Lệnh `dbt run --full-refresh` (khi materialization hỗ trợ) có thể tái tạo toàn bộ bảng và ảnh hưởng lịch sử/consumer. **Không coi `--full-refresh` là thao tác rollback an toàn mặc định**; phải có kế hoạch snapshot, dữ liệu nguồn đầy đủ, chi phí và thời gian thực hiện. Với model phụ thuộc dữ liệu đã bị xóa theo retention, full refresh có thể tạo kết quả thiếu so với trước.

### 9.2. Schema và consumer compatibility

Nếu release mới đổi tên/xóa cột, code cũ có thể không chạy được với schema mới hoặc downstream đã chuyển sang contract mới. Cân nhắc:

- Giữ compatibility view hay alias để cả hai phiên bản tiếp tục đọc được trong thời gian chuyển đổi.
- Roll forward bằng một commit sửa lỗi nhưng giữ contract thay vì rollback toàn bộ schema.
- Gắn thông báo consumer/owner và điều kiện retire schema vào release plan.
- Đánh giá quyền dữ liệu và policy: rollback không được làm lộ lại cột từng bị loại bỏ vì lý do privacy.

## 10. Trường hợp Spark batch và Structured Streaming

### 10.1. Spark batch: chạy lại phải idempotent

Trong Spark batch, một job như:

```python
from pyspark.sql import DataFrame, functions as F


def aggregate_daily_revenue(orders: DataFrame) -> DataFrame:
    return orders.groupBy("order_date").agg(
        F.sum("amount").alias("total_revenue"),
        F.countDistinct("order_id").alias("order_count"),
    )


source_df = spark.read.table("analytics.stg_orders")
result_df = aggregate_daily_revenue(source_df)
```

Tính toán có thể đúng, nhưng thao tác ghi mới quyết định khôi phục có an toàn. Với `append`, chạy lại có thể nhân đôi ngày tổng hợp. Với `overwrite`, việc không giới hạn partition có thể xóa toàn bảng. Với `MERGE`, key chọn sai có thể update nhiều dòng hoặc gây lỗi.

Thiết kế tốt thường:

- Chốt snapshot đầu vào và phạm vi ngày cần repair.
- Ghi kết quả vào staging có gắn incident/run ID.
- Kiểm tra uniqueness của `order_date` ở kết quả tổng hợp, null, tổng và các ngày ngoài phạm vi.
- Publish bằng thao tác atomically replace partition hoặc transaction được engine hỗ trợ.
- Chạy lại cùng input/incident ID để chứng minh kết quả **không đổi** (idempotency), đồng thời đo thời gian phục hồi.

Ví dụ `COUNT(DISTINCT order_id)` phù hợp khi một `order_id` đại diện một đơn; nếu nguồn là line item hoặc có nhiều trạng thái CDC, phải chuẩn hóa logic trước khi tính doanh thu, không dùng distinct để che dữ liệu lỗi.

### 10.2. Structured Streaming: rollback code có thể đụng checkpoint/state

Streaming có thêm các khái niệm:

- **Source offset**: vị trí đã đọc từ Kafka/topic, file source hoặc nguồn khác.
- **Checkpoint**: metadata về tiến độ và đôi khi trạng thái xử lý được framework dùng để khôi phục.
- **State store**: trạng thái aggregate/join/dedup cùng schema, watermark và phiên bản xử lý.
- **Sink commit**: kết quả đã ghi ra bên ngoài, đôi khi cần cơ chế idempotency riêng.

Nếu một release đổi watermark, state schema, aggregation key, source hoặc sink, **không mặc định** rằng chạy mã cũ với checkpoint mới, hay dùng checkpoint cũ để đọc lại, sẽ an toàn. Tính tương thích phụ thuộc engine, connector, cấu hình và loại state operation. Copy hoặc xóa checkpoint không được xem là thao tác rollback đơn giản.

Quy trình nên:

1. Xác định stream/query ID, source offsets, checkpoint, watermark, code/config của lần chạy cuối đúng.
2. Dừng hoặc chuyển routing có kiểm soát; ghi lại khoảng offset đã đọc và transaction sink tương ứng.
3. Xác định commit nào thực sự thành công, phần nào phải phát lại; nếu sink có thể ghi trùng cần cơ chế idempotency hoặc reconciliation.
4. Nếu cần đổi trạng thái, tạo kế hoạch **state migration hoặc khởi động lại từ checkpoint/offset hợp lệ** trong môi trường thử nghiệm; ghi rõ hậu quả của việc replay.
5. Chạy canary và kiểm tra lag, duplicate/missing records, output parity; chỉ mở hoàn toàn sau khi có bằng chứng.

Với side effect như gửi sự kiện tới service khác, có thể phải phát sự kiện sửa/bù. Không thể tin rằng rollback topic hay checkpoint sẽ tự “thu hồi” những sự kiện consumer đã nhận.

## 11. Kiểm thử rollback và đo tính sẵn sàng khôi phục

### 11.1. Bộ kiểm tra tối thiểu

| Kiểm thử | Đích xác minh | Tiêu chí ví dụ |
| --- | --- | --- |
| Code artifact | Có thể deploy lại đúng bản ổn định | Hash/digest và dependency tái hiện được |
| Schema compatibility | Code cũ chạy với dữ liệu/contract hiện tại hoặc có adapter | Read/write và quyền đạt |
| Snapshot recovery | Snapshot/version còn đọc được, không bị dọn | Đọc được dữ liệu mẫu và metadata đúng |
| Phân biệt commit hợp lệ | Xác định được write sau snapshot cần giữ | Không mất O-103 trong tình huống mục 8 |
| Key uniqueness | Không có trùng khóa ngoài hợp đồng | `COUNT(*) = COUNT(DISTINCT order_id)` trong ví dụ |
| Data parity | Dữ liệu sửa khớp nguồn canonical | 3 đơn, tổng 1000.00 trong ví dụ |
| Phạm vi sửa | Không tác động ngày/partition khác | Hash, count hoặc snapshot diff cho phần ngoài phạm vi |
| Idempotency/retry | Chạy lại không làm thay đổi sai kết quả | Tổng và tập khóa giữ nguyên sau lần chạy thứ hai |
| Downstream recovery | Metric/dashboard/stream cập nhật đúng | Build/test, refresh và owner xác nhận |
| RTO/RPO | Mức gián đoạn và mất dữ liệu trong giới hạn | Đo bằng thời điểm và tập dữ liệu thực tế |

**Rollback drill** là một bài diễn tập có đầu vào, trạng thái tốt, lỗi giả định và expected output rõ ràng. Nên diễn tập trên môi trường cách ly, dữ liệu synthetic hoặc snapshot được cấp phép, không tạo sự cố thật để kiểm tra.

### 11.2. Kịch bản kiểm thử từ cùng ví dụ

Các bước diễn tập:

1. Tạo bảng giả lập có O-101 và O-102 ở trạng thái đúng 970.00.
2. Chạy job mô phỏng lỗi để tạo giá trị 97000.00.
3. Thêm O-103 hợp lệ 30.00 sau lần ghi lỗi.
4. Thực hiện recovery plan được chọn.
5. Đối soát kết quả cuối: **ba đơn, không trùng, tổng 1000.00**; lịch sử và các partition khác không đổi.
6. Chạy thử lần thứ hai với cùng incident ID để kiểm chứng idempotency.
7. Tính thời gian từ phát hiện đến phục hồi và kiểm tra dashboard/consumer đã cập nhật.

Nếu một bước không thể tái hiện vì thiếu snapshot, raw retention, artifact hoặc quyền, ghi đó là **rủi ro vận hành cần xử lý trước production**.

## 12. Quan sát, truyền thông và trách nhiệm quyết định

### 12.1. Các tín hiệu để kích hoạt rollback

- Kiểm tra doanh thu/đếm bản ghi lệch ngưỡng so với source hoặc baseline có căn cứ.
- Contract/DQ tests thất bại: null, uniqueness, accepted range, schema drift.
- Job retry bất thường, dữ liệu trùng, transaction failed, checkpoint lag hoặc throughput giảm.
- Bảng gold không được làm mới theo SLA, hoặc dashboard phản ánh giá trị không hợp lý.
- Lineage ghi nhận consumer/downstream đã chạy sau commit lỗi.
- An toàn truy cập bị vi phạm: cột nhạy cảm xuất ra sai phạm vi, quyền hoặc log.

Ngưỡng cảnh báo phải được thống nhất theo nghiệp vụ và loại dữ liệu; không dùng một tỷ lệ tăng doanh thu cố định làm tiêu chuẩn chung. Nên phân biệt **điều kiện dừng rollout**, **điều kiện cô lập dữ liệu** và **điều kiện thực hiện restore** vì các hành động có mức rủi ro khác nhau.

### 12.2. Ai làm gì trong sự cố?

| Vai trò | Trách nhiệm |
| --- | --- |
| Incident commander / on-call | Điều phối, cập nhật timeline, chọn thời điểm dừng/mở hệ thống theo quyền |
| Data pipeline owner | Xác định code/run bị lỗi, chuẩn bị bản sửa và recovery job |
| Data platform owner | Snapshot, transaction, quyền, storage, backup, checkpoint và thay đổi hạ tầng |
| Data quality / metric owner | Chốt định nghĩa dữ liệu đúng và tiêu chí nghiệm thu |
| Consumer owner | Xác minh downstream/cache/report và đánh giá tác động |
| Security/privacy reviewer | Tham gia khi incident liên quan lộ dữ liệu hoặc yêu cầu lưu/xóa |
| Change approver | Phê duyệt thao tác recovery có rủi ro theo quy trình tổ chức |

Không nhất thiết tổ chức nào cũng có đủ các chức danh tách biệt; điều cần ghi trong runbook là **quyền quyết định và người liên hệ dự phòng**.

Thông báo sự cố nên gồm incident ID, release ID, phạm vi dữ liệu, thời điểm bắt đầu nghi ngờ, tình trạng hiện tại, ảnh hưởng consumer, biện pháp tạm, mốc cập nhật tiếp theo và cách đối soát sau khi phục hồi. Không tuyên bố “đã sửa xong” nếu chỉ rollback mã và chưa kiểm tra dữ liệu/consumer.

## 13. Mẫu kế hoạch khôi phục có thể điền cho một release

Ví dụ mẫu mang tính **tài liệu điều phối**, không phải script tự động:

```yaml
incident_id: "<id-su-co>"
release_id: "<release-id>"
environment: production
code:
  bad_commit: "<sha-loi>"
  last_known_good_commit: "<sha-da-kiem-chung>"
  immutable_artifact: "<image-digest-hoac-artifact-checksum>"
data:
  affected_datasets:
    - "gold.order_revenue"
  suspected_window: "<time-range-co-timezone>"
  last_good_snapshot: "<snapshot-id>"
  valid_later_commits:
    - "<commit-sau-snapshot-phai-giu>"
  canonical_source_ref: "<snapshot-hoac-offset-cua-raw>"
  repair_strategy: "<selective-merge-hoac-recompute-partition>"
objectives:
  rpo: "<gioi-han-mat-du-lieu-cho-phep>"
  rto: "<gioi-han-thoi-gian-phuc-hoi>"
controls:
  stop_writer_owner: "<ten-team>"
  approval_owner: "<nguoi-duoc-uy-quyen>"
  dry_run_evidence: "<link-ket-qua>"
  verification_evidence: "<link-doi-soat>"
  resume_condition: "<dieu-kien-mo-lai>"
  consumers_to_notify:
    - "<consumer-id>"
```

Đối với hệ thống thực, bổ sung vị trí lưu chứng cứ, mã thao tác và runbook, thứ tự triển khai, chi phí/giới hạn thời gian, quyền truy cập, biện pháp khôi phục lại khi chính công việc sửa thất bại và lịch sử phê duyệt.

## 14. Bài tập thực hành: chọn đường phục hồi

### 14.1. Đề bài

Dùng tình huống ở mục 8 và giả định:

- Commit C42 có lỗi chuyển đơn vị tiền; commit C41 đã được kiểm thử và còn artifact bất biến.
- Snapshot V41 có O-101 = 850.00 và O-102 = 120.00.
- Snapshot V42 đã thay giá trị hai đơn thành 85000.00 và 12000.00.
- Snapshot V43 chứa thêm O-103 = 30.00 do một writer khác ghi hợp lệ.
- Nguồn `raw.orders` còn đủ ba đơn, nhưng bảng gold hiện sai; có dashboard đọc gold.
- Runbook yêu cầu **không mất bản ghi hợp lệ** và chỉ được resume khi metric được xác minh.

Hãy trả lời:

1. Nếu chỉ rollback C42 → C41, điều gì vẫn sai? Nếu restore toàn bảng về V41, điều gì mất?
2. Chọn chiến lược dữ liệu phù hợp hơn và giải thích điều kiện để chiến lược đó an toàn.
3. Tính tổng sai ở V42, tổng sai ở V43 và tổng đúng sau phục hồi.
4. Nêu tối thiểu năm bằng chứng cần lưu trong incident.
5. Viết ba điều kiện phải đạt trước khi nối lại lịch Spark/dbt và xác nhận với dashboard.
6. Nếu trong lúc sửa dữ liệu, O-102 bị hủy theo CDC, kế hoạch cần bổ sung gì?

### 14.2. Gợi ý tự đối chiếu

1. **Code rollback** chỉ ngăn logic sai ở các lần chạy kế tiếp; bảng gold còn giá trị 85000.00 và 12000.00. **Restore V41** loại O-103 hợp lệ.
2. Chọn tính lại ngày bị ảnh hưởng từ snapshot raw chuẩn rồi atomic replace partition hoặc forward repair theo khóa, có xác minh giữ commit hợp lệ và idempotency. Việc publish phải phù hợp semantics engine.
3. Tổng sai ở V42: **97000.00**. V43 thêm 30.00 nên tổng sai: **97030.00**. Tổng đúng: **850.00 + 120.00 + 30.00 = 1000.00**.
4. Các chứng cứ gồm release/commit/artifact, dbt/Spark run IDs, snapshot V41–V43, nguồn canonical và offset/watermark, đối soát ba đơn, CI test, consumer impact và phê duyệt recovery.
5. Ít nhất: dữ liệu gold đúng và không trùng/thiếu; các ngày ngoài phạm vi không đổi; Spark/dbt đọc phiên bản ổn định, chạy thử lại không nhân đôi dữ liệu; dashboard được refresh và metric owner xác nhận.
6. Cần xử lý **delete/tombstone có thứ tự** theo log CDC và snapshot/watermark chốt, xác định bản ghi O-102 không còn thuộc tập hợp sau hủy hay phải phản ánh nghiệp vụ hoàn tiền; không tự dùng phép cộng hoặc bản snapshot cũ bỏ qua thay đổi mới.

## 15. Các lỗi thường gặp và checklist phát hành

| Sai lầm | Hậu quả | Cách tránh |
| --- | --- | --- |
| Revert Git rồi tuyên bố recovery hoàn tất | Dữ liệu sai vẫn tồn tại | Theo dõi trạng thái mã, dữ liệu và downstream riêng |
| Restore toàn bảng về snapshot cũ | Mất write hợp lệ sau snapshot | Đọc commit history, chọn selective repair hoặc replay |
| Chạy `full-refresh` không biết raw retention | Mất lịch sử hoặc sai kết quả | Đo đủ nguồn, backup và cost trước rebuild |
| Retry job append không idempotent | Dòng trùng, tổng tăng | Batch ID, khóa, transaction và test retry |
| Dùng checkpoint streaming cũ tùy tiện | Mất hoặc phát lại event sai | Xác định offset/state/sink compatibility |
| Chỉ test bảng trung gian | Dashboard/consumer vẫn sai | Xác minh end-to-end và refresh cache |
| Không khóa artifact rollback | Code cũ không còn tái hiện được | Pin digest/checksum và lock dependencies |
| Bỏ qua dữ liệu mới hợp lệ | RPO thực tế bị vi phạm | Chốt watermark, giữ valid later commits |
| Sửa production khi thiếu dry-run | Bản sửa gây hỏng thêm | Bản sao staging, đối soát và gate approval |
| Không lưu run/lineage | Khó khoanh phạm vi ảnh hưởng | Release manifest, audit trail, data catalog |

Checklist trước khi đánh dấu một kế hoạch sẵn sàng:

- [ ] Có commit, artifact, dependency và cấu hình của bản tốt cuối; đã thử deploy lại.
- [ ] Có release manifest liên kết đúng run IDs và bảng/partition/snapshot.
- [ ] Có danh sách consumer downstream, contact và tiêu chí cảnh báo.
- [ ] Xác định RPO/RTO, nguồn canonical và thời gian còn lưu backup/snapshot.
- [ ] Kiểm tra các commit hợp lệ sau snapshot được định dùng để restore.
- [ ] Chọn phương án dữ liệu theo kiểu ghi: append, merge, overwrite, streaming hoặc external sink.
- [ ] Có cách freeze/isolate writer và bảo toàn checkpoint/offset/metadata.
- [ ] Recovery job chạy thử trên bản sao; dữ liệu kết quả có thể đối soát.
- [ ] Publish dùng cơ chế giao dịch/phạm vi ghi rõ; retry không gây trùng.
- [ ] Có cổng nghiệm thu dữ liệu, quyền phê duyệt và điều kiện resume.
- [ ] Có quy trình khôi phục consumer/cache và phát bản sửa nếu cần.
- [ ] Có diễn tập định kỳ và cập nhật runbook sau sự cố thực tế.

## Kết luận

Trong CI/CD dành cho Data Engineering, rollback đáng tin không chỉ là thao tác quay về một commit. Cần xác định **phiên bản mã tốt, trạng thái dữ liệu đúng, những thay đổi hợp lệ phải giữ lại, cơ chế ghi của từng sink và phạm vi consumer đã bị ảnh hưởng**. Một kế hoạch hiệu quả kết hợp artifact bất biến, data lineage, snapshot/backup, replay có giới hạn, kiểm thử idempotency và đối soát end-to-end.

Khi đội DataOps diễn tập các nhánh rollback mã, restore dữ liệu và forward repair trước khi phát hành, lỗi trong dbt, Spark hoặc lakehouse có thể được cô lập và phục hồi với bằng chứng rõ ràng, đồng thời giảm nguy cơ tạo thêm mất mát dữ liệu trong chính quá trình cứu sự cố.
