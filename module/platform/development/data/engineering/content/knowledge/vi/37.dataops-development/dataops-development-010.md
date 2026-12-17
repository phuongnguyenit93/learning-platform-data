# Cải tiến tốc độ phát hành dựa trên lỗi và thời gian phản hồi

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **tốc độ phát hành**, **độ trễ phản hồi**, **tỷ lệ thay đổi gây sự cố** và **thời gian khôi phục** trong quy trình DataOps.
2. Thu thập sự kiện từ pull request, CI, dbt, Spark, bộ điều phối, chất lượng dữ liệu và giám sát production để xác định **điểm nghẽn có bằng chứng**.
3. Phân loại lỗi theo thời điểm phát hiện và nguyên nhân: lỗi schema, hợp đồng dữ liệu, logic biến đổi, dữ liệu đầu vào, kiểm thử không ổn định, môi trường và triển khai.
4. Thiết kế vòng phản hồi ngắn hơn bằng kiểm tra sớm, lựa chọn bài kiểm thử theo phạm vi thay đổi, môi trường dữ liệu cô lập, phát hành từng bước và giám sát sau phát hành.
5. Đánh giá liệu thay đổi trong quy trình thật sự cải thiện tốc độ **mà vẫn bảo toàn độ tin cậy, tính đúng đắn, quyền riêng tư và khả năng truy vết**.

Bài thuộc chương **Phát triển theo DataOps** của module **DATA_ENGINEERING**, nơi kỹ sư thiết kế kho dữ liệu/lakehouse, xây dựng pipeline batch hoặc streaming, điều phối tác vụ, kiểm tra chất lượng và lineage, đồng thời vận hành các thay đổi với dbt, Spark và công cụ DataOps. Trong bối cảnh này, “phát hành” có thể là đưa SQL/model, cấu hình điều phối, mã Spark, hợp đồng dữ liệu hoặc một sản phẩm dữ liệu mới vào môi trường production và làm cho kết quả của nó sẵn sàng cho consumer.

**Ý chính:** Phát hành nhanh hơn bằng cách **phát hiện lỗi sớm, nhận phản hồi đủ rõ để sửa và giảm thời gian chờ trong luồng triển khai**. Tăng số lần deploy mà dữ liệu sai hoặc lỗi được phát hiện muộn thì không phải là cải tiến bền vững.

## 1. Hiểu đúng “tốc độ phát hành” của hệ thống dữ liệu

Một thay đổi Data Engineering có thể trải qua nhiều mốc:

~~~mermaid
flowchart LR
    C["Commit / PR"] --> R["Review và CI"]
    R --> M["Merge"]
    M --> S["Build + thử nghiệm"]
    S --> D["Deploy production"]
    D --> J["Job / model chạy"]
    J --> Q["Kiểm thử chất lượng"]
    Q --> P["Publish data product"]
    P --> O["Consumer sử dụng"]
~~~

Trong phần mềm ứng dụng, deploy thành công có thể đã đủ để tính mốc phát hành kỹ thuật. Với hệ thống dữ liệu, **deploy code thành công chưa bảo đảm dữ liệu mới đã được materialize, kiểm tra và công bố**. Vì vậy đội ngũ cần quy ước ít nhất hai mốc:

- **Deploy kỹ thuật:** phiên bản code/config/model được đưa vào production thành công.
- **Phát hành dữ liệu có thể sử dụng:** dữ liệu đầu ra tương ứng đã được tạo, đạt các điều kiện chất lượng và sẵn sàng cho consumer theo data contract/SLO.

Ví dụ: lúc 09:00 deploy phiên bản dbt mới; 09:15 model chạy xong; 09:20 các test đạt; 09:25 view báo cáo được cập nhật. Nếu consumer chỉ nhìn thấy dữ liệu mới lúc 09:25, báo cáo “phát hành dữ liệu thành công lúc 09:00” sẽ làm mất đi 25 phút độ trễ quan trọng.

### 1.1. Phân biệt tốc độ và ổn định

| Khái niệm | Câu hỏi | Ví dụ đo |
| --- | --- | --- |
| **Deployment frequency** | Bao nhiêu đợt thay đổi được deploy production thành công? | 12 deployment trong 4 tuần |
| **Change lead time** | Thay đổi phải chờ bao lâu từ commit đã xác định đến production? | Trung vị 30 giờ |
| **Feedback latency** | Từ lúc gửi thay đổi đến lúc có tín hiệu đủ rõ để hành động là bao lâu? | P90 CI feedback 24 phút |
| **Change failure rate** | Tỷ lệ deployment gây sự cố hoặc phải sửa khẩn cấp sau phát hành? | 3/12 deployment = 25% |
| **Recovery time** | Từ lúc dịch vụ/sản phẩm dữ liệu bị ảnh hưởng đến lúc phục hồi trạng thái chấp nhận được mất bao lâu? | Trung vị 4 giờ |
| **Data quality / freshness SLO** | Dữ liệu có đúng, đủ, kịp thời và dùng được không? | 99% phân vùng hoàn tất trước 07:00 |

Các nhóm chỉ số như deployment frequency, lead time, change failure rate và thời gian khôi phục thường được dùng để quan sát hiệu quả phân phối phần mềm. Khi áp dụng vào DataOps, **phải định nghĩa sự kiện cho nhất quán**; không nên máy móc coi một job Spark chạy mỗi giờ là 24 lần triển khai code mới.

Một số phân biệt cần giữ rõ:

- **CI thất bại không đồng nghĩa change failure rate production.** Một test bắt lỗi trước merge là phản hồi hữu ích. Chỉ số change failure rate ở đây đếm deployment đã vào production và gây sự cố theo tiêu chí được định nghĩa.
- **Job chạy không thành công không mặc nhiên là lỗi của thay đổi vừa deploy.** Job có thể thất bại do nguồn không khả dụng, dữ liệu đến muộn hoặc sự cố nền tảng đã có từ trước. Phân loại nguyên nhân giúp tránh tính sai.
- **Tăng deployment frequency không đủ.** Có thể “đạt KPI” bằng cách tách thay đổi vô nghĩa thành nhiều deployment; nên xem cùng lead time, chất lượng dữ liệu, mức độ nghiêm trọng sự cố và kết quả cho consumer.
- **Thời gian phản hồi và thời gian sửa khác nhau.** CI báo lỗi sau 5 phút nhưng thiếu thông tin để tái hiện có thể khiến kỹ sư mất thêm 3 giờ mới sửa xong.

## 2. Định nghĩa và thu thập tín hiệu đo được

### 2.1. Chọn thời điểm bắt đầu/kết thúc trước khi tính

Đối với các thay đổi code của pipeline, có thể quy ước:

| Metric | Thời điểm bắt đầu | Thời điểm kết thúc | Ghi chú |
| --- | --- | --- | --- |
| `change_lead_time` | Commit đầu tiên đủ điều kiện tính của thay đổi | Phiên bản đó deploy production thành công | Gắn commit SHA với deployment; quy tắc cho rebase/squash phải thống nhất |
| `time_to_first_actionable_feedback` | Push/PR revision được đưa vào vòng kiểm thử | Kết quả đầu tiên đủ thông tin để sửa hoặc cho phép đi tiếp | Ghi loại tín hiệu và giai đoạn phản hồi; không đánh đồng thời gian CI hoàn tất |
| `ci_duration` | CI run bắt đầu | CI run kết thúc | Tách thời gian queue và thời gian thực thi |
| `review_wait_time` | PR sẵn sàng review | Lần review hữu ích đầu tiên | Có thể có nhiều vòng review; thống nhất cách đo |
| `data_publish_lag` | Mốc dữ liệu kỳ vọng theo hợp đồng | Dữ liệu đạt gate và có sẵn cho consumer | Phân biệt thời điểm event, xử lý và công bố |
| `incident_detection_time` | Bắt đầu ảnh hưởng xác định được | Hệ thống/đội phát hiện | Cần xác định mốc bắt đầu đáng tin |
| `recovery_time` | Bắt đầu ảnh hưởng hoặc thời điểm incident mở, theo quy ước | SLO/khả năng dùng dữ liệu được phục hồi | Lưu cụ thể cách đo để tránh so số lệch |

**Quan sát phân phối** quan trọng hơn chỉ nhìn trung bình: median (P50) mô tả trường hợp điển hình, P90/P95 cho thấy đuôi chậm, nhất là CI hàng đợi dài hoặc quy trình phải chờ approval. Khi so sánh qua tháng, cần dùng **cùng định nghĩa, cùng phạm vi repo/job và cùng quy tắc loại trừ**.

### 2.2. Các sự kiện tối thiểu cho một lần thay đổi

Một mô hình sự kiện có thể gồm:

~~~text
change_id
repository
commit_sha
pull_request_id
pipeline_or_model_id
data_contract_version
environment
ci_run_id
ci_started_at
first_actionable_feedback_at
ci_finished_at
ci_result
failure_category
review_ready_at
first_review_at
deployment_id
deployed_at
deployment_status
data_product_publish_at
post_deploy_quality_status
linked_incident_ids
incident_started_at
restored_at
~~~

Trên thực tế, mỗi công cụ thường sở hữu một phần metadata. Nên liên kết bằng `commit_sha`, `change_id`, `deployment_id`, `job/run_id` và phiên bản đầu ra thay vì ghép theo tên người hoặc thời gian tương đối. Run lineage đặc biệt hữu ích khi cần biết **phiên bản code nào tạo ra snapshot dữ liệu nào**.

Không ghi nội dung đơn hàng, email, access token hoặc payload khách hàng vào sự kiện đo lường. Mục tiêu là quan sát quá trình phát hành; định danh vận hành đã được phân loại thường đủ.

### 2.3. Đơn vị và mẫu số phải rõ ràng

Với một cửa sổ quan sát:

\[
\text{Change failure rate} =
\frac{\text{số deployment gây sự cố thuộc định nghĩa}}
{\text{tổng deployment production đủ điều kiện}}
\times 100\%.
\]

Một deployment tạo hai incident có thể vẫn là **một deployment thất bại** khi tính chỉ số này. Quy tắc gắn incident với deployment cần nhất quán. Các incident không do deployment mới gây ra nên được theo dõi riêng.

Ví dụ, 12 deployment production có 3 deployment gây sự cố: `3/12 = 25%`. Nếu một trong ba deployment tạo hai ticket, mẫu số và tử số vẫn là 12 và 3 theo cách định nghĩa “deployment gây sự cố”.

**Độ trễ phản hồi** cũng cần chọn mẫu số: P90 của các CI run đầu tiên, của tất cả PR revision, hay của riêng những lần có lỗi? Cả ba có thể hữu ích nhưng **không thể đem so sánh như một chỉ số duy nhất**. Ví dụ, “P90 thời gian phát hiện lỗi của các CI run có lỗi” có thể thay đổi đơn giản vì tỷ lệ run thất bại thay đổi, ngay cả khi CI không nhanh hơn.

## 3. Ví dụ định lượng: vì sao một đội phát hành chậm?

Giả sử một nhóm xây pipeline `orders_daily` với dbt trên warehouse và Spark xử lý các bản ghi nguồn. Nhóm phát hành thay đổi vào production theo pull request. Các số liệu bên dưới **hoàn toàn giả định**, mô tả hai giai đoạn 4 tuần liên tiếp có khối lượng thay đổi tương đối tương đồng.

| Chỉ số | Trước cải tiến | Sau cải tiến | Cách hiểu |
| --- | ---: | ---: | --- |
| Deployment production thành công / 4 tuần | 12 | 20 | Tần suất tăng 8 deployment |
| Median change lead time | 30 giờ | 12 giờ | Giảm 18 giờ, tương đương 60% |
| P90 phản hồi CI đầu tiên | 24 phút | 8 phút | Giảm 16 phút, tương đương khoảng 66,7% |
| Deployment gây incident | 3 | 2 | Số tuyệt đối giảm 1 |
| Change failure rate | 3/12 = 25% | 2/20 = 10% | Giảm 15 điểm phần trăm |
| Median recovery time | 4 giờ | 1 giờ | Giảm 3 giờ |
| Số lần vi phạm freshness SLO / 4 tuần | 4 | 2 | Cần xem mức độ và nguyên nhân từng lần |

Các giá trị “sau cải tiến” là **mục tiêu/kết quả giả định để minh họa cách phân tích**, không phải hiệu quả đã được kiểm chứng của một công cụ cụ thể. Vì số lần deployment và incident khá ít, thay đổi từ 25% xuống 10% **chưa đủ để khẳng định xu hướng dài hạn bằng thống kê**. Cần quan sát thêm, phân tầng theo độ phức tạp thay đổi và kiểm tra liệu cách phân loại incident có thay đổi không.

### 3.1. Điều tra thất bại ở đâu trước khi chọn giải pháp

Giả sử trong giai đoạn đầu có 48 PR. Lần CI đầu tiên của 24 PR không đạt; sau khi phân loại **mỗi PR theo nguyên nhân chính đầu tiên**, nhóm thu được:

| Nhóm lỗi lần đầu | Số PR | Tín hiệu điều tra |
| --- | ---: | --- |
| Schema/contract bị vi phạm | 8 | Sai tên/kiểu cột; test chỉ chạy sau merge |
| Test không ổn định (flaky) | 7 | Cùng commit, dữ liệu và cấu hình nhưng kết quả test thay đổi |
| Spark integration/data fixture | 5 | Chạy khác giữa local và CI, fixture thiếu trường hợp biên |
| Cấu hình quyền hoặc môi trường CI | 4 | Thiếu IAM/secret hoặc môi trường không giống pre-production |
| **Tổng** | **24** | 24/48 PR có CI lần đầu thất bại |

Từ bảng này **chưa thể kết luận mỗi lỗi đã gây ra một incident production**. Cũng chưa biết nguyên nhân khiến CI chạy 24 phút P90 là thời gian tính toán, hàng đợi runner hay chờ tạo dữ liệu kiểm thử; phải thu thêm các mốc thời gian.

Dữ liệu cho thấy những việc nên điều tra trước:

1. Đưa kiểm tra schema/contract vào lúc PR mở hoặc push, thay vì chỉ phát hiện sau merge.
2. Tìm và sửa test flaky để giảm vòng chạy lại không cần thiết.
3. Tạo fixture tích hợp Spark dễ tái hiện và tách hạ tầng kiểm thử khỏi dữ liệu production.
4. Chuẩn hóa quyền và cấu hình CI để không mất thời gian sửa lỗi môi trường lặp đi lặp lại.

### 3.2. Phân tích độ trễ theo các chặng

Giả sử một PR điển hình có lịch sử:

| Chặng | Thời gian |
| --- | ---: |
| Chờ reviewer đầu tiên | 9 giờ |
| CI chờ runner và chuẩn bị môi trường | 12 phút |
| Test nhanh và test tích hợp | 18 phút |
| Chờ slot phát hành sau merge | 8 giờ |
| Chạy model/kiểm tra/publish | 45 phút |

Không cộng những khoảng thời gian này thành median lead time chung nếu chúng là mẫu từ các PR khác nhau hoặc có bước chạy song song. Với **một PR cụ thể**, có thể dùng timeline thực để tính tổng thời gian trên đường găng. Để cải tiến trên toàn đội, phân tích phân phối và phần **thời gian chờ không tạo giá trị** của từng chặng.

Nếu CI chỉ chiếm 30 phút nhưng phải chờ slot phát hành 8 giờ, giảm CI từ 30 xuống 20 phút vẫn có ích, song khó tạo bước nhảy lớn về lead time nếu chưa xử lý lịch phát hành. Ngược lại, nếu CI chậm hoặc hay flaky khiến một PR phải rerun nhiều lần, tối ưu CI có thể cải thiện cả tốc độ lẫn chất lượng phản hồi.

## 4. Phân loại lỗi đủ chi tiết để hành động

Không gom tất cả vào nhãn “pipeline failed”. Mỗi loại lỗi thường cần một biện pháp khác.

| Loại lỗi | Dấu hiệu | Thời điểm phát hiện mong muốn | Hành động ưu tiên |
| --- | --- | --- | --- |
| Syntax/SQL compile | dbt model không parse/compile được | Local/CI nhanh | Format, lint, parse/compile khi push |
| Schema/contract | Cột bị đổi tên, kiểu dữ liệu hoặc nullability không đúng | PR/CI và trước publish | Contract tests, so sánh schema, tương thích consumer |
| Logic nghiệp vụ | Tổng doanh thu trùng, lọc sai trạng thái | Unit/integration tests, quality gate | Fixture chứa edge case, kiểm tra bất biến nghiệp vụ |
| Dữ liệu nguồn bất thường | Duplicate keys, late events, thiếu tỷ giá | Quality test ở ingest và runtime | Test uniqueness/completeness/freshness, quarantine |
| Flaky test | Cùng input và revision nhưng khi PASS khi FAIL | Trong CI qua các lần lặp có kiểm soát | Loại nguồn bất định, pin version, cô lập thời gian và dữ liệu |
| Infra/IAM | Runner hết tài nguyên, thiếu quyền, network timeout | Preflight/CI | Image và permission chuẩn, retry hợp lý, theo dõi hạ tầng |
| Hiệu năng | Spark shuffle lớn, warehouse query chậm | Benchmark có đại diện, canary | Plan review, dữ liệu thử đúng kích thước, giới hạn tài nguyên |
| Lỗi deployment | Artifact sai, config không khớp, migrations chưa đồng bộ | Staging/pre-deploy | Gói artifact bất biến, kiểm tra môi trường và promotion |
| Lỗi sau deploy | Model chạy nhưng số liệu sai, freshness trễ | Post-deploy monitoring | Data-quality SLO, alert, rollback/forward fix có kiểm soát |

### 4.1. Đừng tối ưu bằng cách làm yếu tín hiệu

Các phản ứng sai thường thấy:

- Bỏ test “hay đỏ” mà chưa xác định nó flaky hay đang phát hiện sự cố thật.
- Cho mọi test chạy lại vô hạn rồi chỉ tính lần PASS cuối cùng, làm che tỷ lệ lỗi.
- Chuyển toàn bộ kiểm thử sang buổi đêm để PR “xanh nhanh” nhưng lỗi quan trọng chỉ được biết hôm sau.
- Giảm threshold chất lượng mà không thay đổi data contract hoặc được consumer chấp thuận.
- Ẩn incident sau deploy dưới nhãn “data drift bình thường” để cải thiện change failure rate.

Nếu một test tạm thời phải được cách ly, cần có **owner, lý do, hạn khắc phục và một cơ chế giám sát thay thế**. Test có rủi ro cao vẫn phải chặn phát hành hoặc có quyết định chấp nhận rủi ro theo quy trình.

### 4.2. Phân biệt lỗi thay đổi với dữ liệu đầu vào

Ví dụ `fct_orders` có doanh thu nhân đôi sau khi thêm join với `dim_customers`. Nguyên nhân có thể là:

- Code mới join không kiểm tra tính duy nhất của `customer_id`.
- Dữ liệu nguồn `dim_customers` đã bắt đầu có nhiều bản ghi trên cùng khóa.
- Pipeline incremental reprocess cùng phân vùng nhiều lần.
- Một mô hình dbt cũ được cache/biên dịch với cấu hình khác.

Cách xử lý đúng là tái tạo một **case có dữ liệu, code và phiên chạy xác định**, kiểm tra bảng gốc cùng điều kiện join rồi liên kết incident với revision/deployment nếu có bằng chứng. Chỉ kết luận “lỗi do deploy mới” sau khi điều tra quan hệ nhân quả phù hợp.

## 5. Rút ngắn vòng phản hồi bằng kiểm tra phân tầng

Mục tiêu là làm lỗi **rẻ và rõ** xuất hiện sớm, còn kiểm tra **tốn kém hoặc cần dữ liệu lớn** vẫn được thực hiện tại chặng thích hợp.

~~~mermaid
flowchart TD
    A["Sửa model/Spark code"] --> B["Local: format, lint, parse, unit"]
    B --> C["PR CI: contract + test thay đổi"]
    C --> D["Integration: fixture, dữ liệu mẫu, permissions"]
    D --> E["Staging/canary: khối lượng và consumer"]
    E --> F["Deploy + publish"]
    F --> G["Runtime: quality, freshness, alert"]
    B -- "FAIL" --> R["Phản hồi có lỗi và vị trí sửa"]
    C -- "FAIL" --> R
    D -- "FAIL" --> R
    E -- "FAIL" --> R
    G -- "vi phạm" --> I["Incident/rollback/forward fix"]
    R --> A
~~~

### 5.1. Vòng nhanh: trước khi mở PR và khi push

- Format, lint, kiểm tra import, parse/compile SQL, kiểm tra cấu hình và schema cơ bản.
- Unit test cho phép biến đổi thuần túy, null/duplicate/timezone và logic phân loại.
- Kiểm tra thay đổi data contract: xóa trường, đổi kiểu, độ mới và nghĩa chỉ tiêu.
- Scan bí mật, phân quyền file, cấu hình môi trường để tránh rò rỉ hoặc deploy thiếu quyền.
- Trả kết quả có **file, model, test, nguyên nhân và cách tái hiện**, tránh chỉ báo “CI failed”.

Vòng nhanh có thể hoàn tất trong vài phút, tùy kích thước dự án và tài nguyên; không phải tất cả dự án đều có cùng ngưỡng thời gian hợp lý.

### 5.2. Vòng PR: chỉ chọn phạm vi phù hợp nhưng không bỏ phụ thuộc

Với dbt, có thể dùng **state selection** để chọn mô hình thay đổi và downstream có liên quan, với điều kiện có manifest chuẩn của môi trường so sánh và đích CI cô lập. Ví dụ lệnh minh họa:

~~~bash
# Giả định ./baseline_state có manifest.json của trạng thái tham chiếu,
# target "ci" được cấu hình cho một schema thử nghiệm riêng.
dbt deps
dbt parse --target ci
dbt build --select state:modified+ --state ./baseline_state --target ci
~~~

Điểm cần nhớ:

- `state:modified+` là một chiến lược chọn đối tượng theo trạng thái và các đối tượng hạ nguồn; **độ phủ thực tế** phụ thuộc manifest, cấu trúc dự án và cách test được khai báo.
- Tránh để nhiều PR dùng cùng schema CI gây race condition hoặc ghi đè. Có thể tạo schema theo PR/run và có cleanup rõ ràng.
- SQL động, macro phức tạp, external source, UDF hoặc phụ thuộc ngoài dbt có thể không được phát hiện đầy đủ bằng selection. Cần có vòng integration/full-suite định kỳ và khi thay đổi rủi ro cao.
- Test ở CI dùng dữ liệu nhỏ hoặc fixture không thể chứng minh hiệu năng và chất lượng với toàn bộ production.

Nếu chọn theo changed files mà bỏ qua upstream contract và consumer, một PR có thể xanh nhưng khiến job hạ nguồn thất bại. Nên kết hợp **dependency graph**, **độ quan trọng dữ liệu**, **loại thay đổi** và **lịch sử lỗi** để quyết định tập test.

### 5.3. Vòng integration: dữ liệu mẫu có tính đại diện

Với Spark hoặc mô hình tổng hợp, fixture nên chứa trường hợp biên khiến production thường thất bại:

- Trùng `order_id` và khóa join có quan hệ 1-nhiều.
- `NULL`, số âm hoặc dữ liệu không hợp lệ theo data contract.
- Event đến muộn, ngày chuyển múi giờ, partition trống.
- Nhiều lần retry/backfill trên cùng dữ liệu, yêu cầu ghi **idempotent**.
- Schema mới/cũ trong thời gian chuyển đổi và trường hợp consumer chưa nâng cấp.

Ví dụ một **singular data test** của dbt phát hiện `dim_customers` không duy nhất theo `customer_id`. Truy vấn phải trả **0 dòng vi phạm**:

~~~sql
-- tests/dim_customers_customer_id_unique.sql (minh họa)
SELECT
    customer_id
FROM {{ ref('dim_customers') }}
GROUP BY customer_id
HAVING COUNT(*) > 1;
~~~

Lưu ý test chỉ xác nhận một giả định nhất định: cùng khóa xuất hiện nhiều lần. Nếu `dim_customers` được thiết kế là bảng lịch sử nhiều phiên bản (SCD Type 2), cần test khóa ghép đúng **tại một thời điểm hiệu lực**, thay vì bắt mọi `customer_id` chỉ có đúng một dòng trên toàn lịch sử.

Ví dụ với một DataFrame Spark, thay vì log bản ghi lỗi, kiểm tra số lượng vi phạm để trả tín hiệu cho CI hoặc quality gate:

~~~python
from pyspark.sql import functions as F

def validate_paid_orders(orders_df):
    invalid_df = orders_df.filter(
        F.col("order_id").isNull()
        | F.col("amount_vnd").isNull()
        | (F.col("amount_vnd") < 0)
    )

    # Chỉ cần biết có dòng không hợp lệ; không in bản ghi khách hàng.
    if invalid_df.limit(1).count() > 0:
        raise ValueError("PAID_ORDERS_CONTRACT_VIOLATED")
~~~

Đoạn mã minh họa một điều kiện nghiệp vụ và yêu cầu DataFrame đã được lọc đúng tập đơn hàng đã thanh toán; không phải bộ kiểm tra toàn diện. Với dữ liệu tài chính, cần bổ sung kiểu `DECIMAL`, precision, uniqueness, currency, rounding và đối soát số tiền.

## 6. Giảm chờ đợi và tăng chất lượng phản hồi từ CI

### 6.1. Phân rã CI duration

Đừng bắt đầu bằng đề xuất “mua runner lớn hơn”. Phân rã thời gian:

\[
T_{\text{CI}} =
T_{\text{queue}} +
T_{\text{setup}} +
T_{\text{execution}} +
T_{\text{report}}.
\]

Các phần được ghi theo đồng hồ thực của từng run. Nếu test chạy song song, `T_execution` là **thời gian thực tế trên đường găng** (wall-clock), không phải tổng CPU-time của mọi job.

| Điểm nghẽn | Biện pháp | Giới hạn cần kiểm soát |
| --- | --- | --- |
| Chờ runner | Autoscaling, dành capacity cho kiểm tra nhanh | Tài nguyên và chi phí |
| Cài lại thư viện | Image/pinned dependencies, cache hợp lệ | Cache phải khóa theo version; tránh dùng artifact sai |
| Tất cả test chạy tuần tự | Song song test độc lập | Tránh tranh chấp schema/table và kết quả không ổn định |
| Test integration quá nặng | Fixture nhỏ, chọn test theo lineage và rủi ro | Duy trì full/regression tests định kỳ |
| Test flaky | Cố định clock/seed/ordering, isolate test data | Không dùng retry để che lỗi thật |
| Lỗi khó đọc | Phân loại lỗi, xuất report theo model/line | Không đưa dữ liệu/secret nhạy cảm vào log |
| Nhiều vòng chờ phê duyệt | Quy tắc review rõ, tự động hóa kiểm tra lặp | Giữ approval bắt buộc với thay đổi rủi ro cao |

### 6.2. Xử lý flaky test đúng cách

Một test là **ứng viên flaky** khi cùng commit, cùng tập đầu vào, phiên bản phụ thuộc và điều kiện tương đương nhưng cho kết quả khác nhau giữa các lần chạy. Cần điều tra sự khác biệt môi trường, thời gian thực, race condition, thứ tự không xác định, dữ liệu chia sẻ và kết nối bên ngoài.

Ví dụ một truy vấn Spark sử dụng `ROW_NUMBER()` trên các bản ghi bằng nhau mà không có tiêu chí sắp xếp xác định có thể trả dòng khác giữa các run. Đó là lỗi tính tất định cần sửa logic, không đơn giản là tắt test.

Việc tự động retry một lần có thể giúp giảm gián đoạn vì lỗi hạ tầng thoáng qua, nhưng phải lưu **lần thử đầu tiên, nguyên nhân, kết quả retry và số lần retry**. Khi báo cáo tỷ lệ lỗi, không chỉ tính lần PASS cuối cùng vì sẽ đánh mất tín hiệu về độ ổn định.

### 6.3. Tăng tốc mà vẫn bảo vệ dữ liệu

Không đổi các test production quan trọng lấy CI nhanh hơn. Chẳng hạn, rút thời gian kiểm tra `fct_orders` bằng cách bỏ test uniqueness có thể giúp mỗi lần build tiết kiệm 5 phút nhưng làm lỗi nhân đôi doanh thu chỉ xuất hiện khi tài chính đối soát cuối tháng.

Thay vào đó, dùng điều kiện rõ ràng:

- Test schema/contract bắt buộc tại PR cho mọi thay đổi có liên quan.
- Test logic trên fixture nhỏ, đầy đủ edge case; test tích hợp có kích thước đại diện trước phát hành.
- Test freshness, volume, uniqueness và business invariants sau materialization.
- Đối với thay đổi số liệu quan trọng, cần so sánh trước–sau, dual-run hoặc phê duyệt theo chính sách vận hành.
- Dữ liệu dùng trong dev/CI phải được phép sử dụng; ưu tiên dữ liệu tổng hợp/giả lập, tránh sao chép PII production để tăng tốc debug.

## 7. Giảm rủi ro của phát hành production

Phát hiện lỗi sớm giảm chi phí sửa nhưng không thể chứng minh hệ thống production sẽ không xảy ra vấn đề. Cần thêm cơ chế **giới hạn phạm vi thay đổi**, phát hiện sớm sau deploy và khôi phục đáng tin cậy.

### 7.1. Phát hành từng bước

Một cách triển khai cho pipeline batch:

1. Build artifact có revision rõ ràng (Git commit, compiled SQL, phiên bản package).
2. Chạy trên staging hoặc một tập ngày/partition tiêu biểu, đối chiếu với bản hiện tại.
3. Với thay đổi quy tắc doanh thu, có thể chạy **song song vào bảng shadow**, so kết quả theo khóa và chỉ tiêu nghiệp vụ.
4. Đưa code/config vào production, chạy job trong phạm vi được kiểm soát; không tự động thay bảng công bố khi quality gate chưa đạt.
5. Sau khi test đạt, commit/publish bằng cơ chế atomic hoặc phù hợp nền tảng; quan sát freshness, volume, null, duplicates và số liệu quan trọng.
6. Khi có vi phạm, dừng mở rộng, xác định `run_id`/snapshot, và kích hoạt hướng phục hồi đã thiết kế.

Với streaming, cần kiểm tra thêm **schema evolution**, offset, checkpoint, watermark, dữ liệu đến muộn và sink idempotency. Một rollback code có thể **không khôi phục trạng thái stream** nếu state schema đã thay đổi; phải có phương án khôi phục/di chuyển state được kiểm thử.

### 7.2. Khôi phục trong hệ thống dữ liệu có trạng thái

Trong ứng dụng stateless, rollback binary thường đơn giản hơn. Trong data pipeline:

- Job mới có thể đã **ghi bảng đích**, tạo snapshot hoặc xuất file cho consumer.
- Dữ liệu nguồn có thể đã **thay đổi** kể từ lần chạy trước.
- Một job có thể xử lý một phần partition rồi thất bại.
- Spark streaming có thể đã commit offset hoặc cập nhật state.

Vì vậy cần xác định **điều gì được rollback**: phiên bản code, bản dữ liệu đích, một partition, lịch phát hành hay cả consumer. Với định dạng lakehouse hỗ trợ versioning/time travel, snapshot/commit ID giúp đối chiếu và phục hồi theo khả năng engine. Tuy nhiên retention, cleanup và giao dịch giữa nhiều hệ thống cần được xét riêng.

Một runbook tốt có: tiêu chí kích hoạt, chủ sở hữu, thao tác dừng job, snapshot/commit phải bảo toàn, điều kiện chạy lại, cách tránh ghi trùng và phép kiểm tra chất lượng sau phục hồi. Chỉ khi **sản phẩm dữ liệu hoạt động lại đúng SLO** mới đóng incident; chạy lại một job thành công chưa đủ nếu consumer vẫn thấy số liệu sai.

### 7.3. Phản hồi production thành công cần bao gồm dữ liệu

Các tín hiệu giám sát sau phát hành nên gắn với thay đổi vừa triển khai:

| Nhóm tín hiệu | Ví dụ | Hành động khi vi phạm |
| --- | --- | --- |
| Trạng thái thực thi | Job failed/retried, run duration tăng mạnh | Khoanh vùng run và code revision |
| Chất lượng dữ liệu | Duplicate keys, null rate, volume lệch, tổng tiền sai | Chặn publish hoặc cô lập partition |
| Freshness | Dữ liệu chưa có trước thời hạn theo hợp đồng | Cảnh báo consumer, kiểm tra upstream |
| Truy vết | Snapshot nguồn, commit đích, lineage của run | So sánh trước/sau để tìm nguyên nhân |
| Consumer | Dashboard lỗi, export thất bại, API đọc schema sai | Cập nhật owner, khôi phục tương thích |
| Chi phí/tài nguyên | Warehouse credit tăng, Spark shuffle/spill bất thường | Giới hạn, tối ưu hoặc giảm phạm vi triển khai |

Dùng độ nhạy cảnh báo phù hợp: cảnh báo quá rộng dễ gây nhiễu và triage chậm; cảnh báo quá lỏng làm phát hiện lỗi muộn. Đo **thời gian từ thay đổi đến phát hiện tín hiệu thật** và **thời gian từ phát hiện đến hành động**, không chỉ số lượng alert đã gửi.

## 8. Ưu tiên cải tiến dựa trên lỗi và phản hồi

Một backlog DataOps nên liên kết biện pháp với bằng chứng và kết quả dự kiến, không viết mục tiêu chung chung “tối ưu CI”.

| Vấn đề quan sát | Cải tiến đề xuất | Tín hiệu cần đo sau triển khai | Rủi ro phụ |
| --- | --- | --- | --- |
| 8 PR có lỗi schema/contract lần đầu | Contract check và compile ngay khi PR được cập nhật | Số lỗi schema phát hiện trước merge; độ trễ phát hiện | False positive; contract thiếu phạm vi |
| 7 PR có flaky test | Tách môi trường dữ liệu, cố định time/seed, theo dõi rerun | Tỷ lệ flaky, retry/PR, wall time chờ | Tắt nhầm test có giá trị |
| 5 PR lỗi Spark integration | Fixture chuẩn và thử nghiệm idempotency/late data | Số lần lỗi chỉ xuất hiện ở staging/prod | Fixture quá nhỏ không đại diện |
| 4 PR lỗi quyền CI | Image/runtime và IAM chuẩn cho CI | Số lỗi do cấu hình môi trường; setup time | Cấp thừa quyền |
| PR chờ review lâu | Owner/reviewer rotation, gộp PR nhỏ dễ review | P90 review wait, số vòng review | Review vội, mất kiểm soát |
| Chờ slot deploy dài | Release window ngắn hơn cho thay đổi rủi ro thấp | Lead time sau merge, độ tin cậy | Thiếu trực ca hoặc bảo vệ phát hành |
| Khôi phục dữ liệu chậm | Snapshot/runbook, test backfill, quality gate | Recovery time, lỗi dữ liệu tồn đọng | Khôi phục lại dữ liệu sai |

Để ưu tiên, ước lượng **tác động dự kiến**, **xác suất giải quyết nguyên nhân**, **công sức**, **độ quan trọng dữ liệu** và **khả năng đo sau thay đổi**. Một tối ưu giảm P90 CI 10 phút nhưng cần vài tháng phát triển có thể được ưu tiên thấp hơn việc sửa lỗi contract gây incident tài chính.

### 8.1. Chọn một giả thuyết có thể kiểm chứng

Ví dụ:

> Nếu chạy kiểm tra schema/contract của `orders_daily` ngay trong PR bằng fixture và manifest có version, P90 phản hồi lỗi schema sẽ giảm từ khoảng 24 xuống dưới 10 phút, đồng thời số lỗi schema lọt tới staging/production không tăng.

Các thành phần của giả thuyết:

- **Phạm vi:** những PR thay đổi model/contract `orders_daily`.
- **Biện pháp:** bổ sung test nhanh ở PR và định dạng báo lỗi.
- **Chỉ số chính:** thời gian từ push đến phản hồi lỗi schema có thể hành động; P90 theo cùng cách tính.
- **Chỉ số bảo vệ:** tỷ lệ incident chất lượng dữ liệu, số test bị bỏ sót, false positives, độ trễ publish và chi phí CI.
- **Điều kiện đánh giá:** có đủ PR đại diện, đo cùng quy tắc, xem cả lỗi hiếm và thời gian chờ reviewer.

Đừng dựa vào một ngày đo lường đẹp để tuyên bố thành công. Chọn cửa sổ đủ dài cho nhịp deploy và thời gian xuất hiện lỗi, ghi nhận các thay đổi khác cùng thời điểm như runner mới hoặc đổi số người review.

### 8.2. Thiết kế vòng PDCA ngắn

~~~mermaid
flowchart LR
    O["Quan sát lỗi và độ trễ"] --> H["Giả thuyết nguyên nhân"]
    H --> C["Thay đổi một nhóm kiểm soát"]
    C --> M["Đo cùng định nghĩa trước/sau"]
    M --> D{"Tốc độ và độ tin cậy cải thiện?"}
    D -- "Có" --> S["Chuẩn hóa và mở rộng"]
    D -- "Chưa rõ" --> I["Điều tra bias, phân tầng, điều chỉnh"]
    S --> O
    I --> H
~~~

Có thể bắt đầu với một team hoặc một nhóm pipeline thay vì thay đổi mọi repo cùng lúc. Trong khi quan sát, phân tầng theo pipeline batch/streaming, loại thay đổi schema/logic/config và mức criticality để tránh so một kỳ có nhiều thay đổi nhỏ với một kỳ có migration dữ liệu lớn.

## 9. Minh họa thiết kế dashboard và đánh giá trước–sau

Dashboard tối thiểu nên cho thấy **dòng chảy thay đổi**, **lỗi** và **tác động lên dữ liệu**, với khả năng drill-down tới `change_id`, `run_id` và sự kiện gốc.

| Nhóm dashboard | Chỉ số gợi ý | Cách tránh diễn giải sai |
| --- | --- | --- |
| Flow | Deployment frequency, median/P90 lead time, review wait, queue time | Phân biệt deploy code với publish data |
| Feedback | P50/P90 first feedback latency, CI duration, thời gian retry | Định nghĩa “actionable”, ghi cả lần CI đầu |
| Failure | CI failure theo loại, flaky rate, incident-producing deployments | Không trộn lỗi pre-merge với change failure production |
| Recovery | Detection time, recovery time, backlog incident, reprocessing time | Xác định lúc consumer thực sự dùng được |
| Data reliability | Freshness SLO, completeness, uniqueness, reconciliation failures | Đừng cải thiện tốc độ bằng việc bỏ gate chất lượng |
| Chi phí | Runner-minute, warehouse/Spark compute, phí build/test | Chi phí giảm không được che mức độ thiếu test |

### 9.1. Cách đối chiếu minh họa

Với hai giai đoạn giả định ở mục 3:

- P90 phản hồi CI: `24 → 8 phút`, giảm khoảng **66,7%**.
- Median lead time: `30 → 12 giờ`, giảm **60%**.
- Deployment frequency: `12 → 20 trong 4 tuần`, tăng **66,7%**.
- Change failure rate: `25% → 10%`, giảm **15 điểm phần trăm**.
- Median recovery: `4 → 1 giờ`, giảm **75%**.

Những phép tính này chỉ cho biết số đo thay đổi, **không chứng minh nguyên nhân** hay độ tin cậy thống kê. Để đánh giá chắc chắn hơn:

1. Giữ nguyên phạm vi đếm deployment/incident và quy ước thời điểm.
2. Kiểm tra phân phối các thay đổi: PR nhỏ hay lớn, batch/streaming, schema/logic/infra.
3. Xem đủ mẫu và kiểm tra khoảng biến động, đặc biệt chỉ số có ít incident.
4. Đối chiếu các biến đồng thời: nâng cấp runner, giảm số test, thay đổi release policy, thay đổi nhân sự.
5. So các **chỉ số bảo vệ**: chất lượng dữ liệu, freshness, dữ liệu bị tính sai, dữ liệu riêng tư bị lộ, khả năng rollback/backfill.
6. Lưu decision record: cải tiến nào giữ lại, cải tiến nào cần sửa và bằng chứng dẫn tới kết luận.

Nếu lead time giảm nhưng số liệu doanh thu bị điều chỉnh lại sau phát hành nhiều hơn, đội chưa thể tuyên bố cải tiến DataOps thành công. Thước đo cuối cùng là **giá trị dữ liệu tới consumer nhanh, đúng, ổn định và có thể truy vết**.

## 10. Bài tập thực hành

### Đề bài

Bạn quản lý pipeline `orders_daily`: Spark đọc đơn hàng, dbt tạo `fct_orders` và `mart.daily_revenue`, scheduler chạy lúc 06:00. Hệ thống phải có dữ liệu được kiểm tra và công bố trước 07:00. Trong 4 tuần gần đây có:

- 12 deployment production, trong đó **3 deployment** có liên quan tới incident làm ảnh hưởng dữ liệu; mỗi deployment gây incident chỉ được đếm một lần.
- Median thời gian từ commit tới deploy production: **30 giờ**.
- P90 phản hồi CI đầu tiên sau push: **24 phút**.
- 48 PR, trong đó có 24 PR thất bại ở CI lần đầu: 8 do schema/contract, 7 do flaky tests, 5 do Spark integration, 4 do lỗi IAM/môi trường.
- Một incident nhân đôi doanh thu do join `dim_customers` sai quan hệ khóa; phát hiện muộn khi dashboard đã cập nhật.
- Team muốn chuyển mọi kiểm thử nặng sang đêm và chỉ chạy syntax check để PR xanh trong 3 phút.

**Yêu cầu:**

1. Tính **change failure rate** ban đầu và giải thích vì sao không được dùng `24/48` làm tỷ lệ change failure production.
2. Chọn **ba cải tiến** ưu tiên dựa trên dữ liệu, nêu lỗi hoặc chặng chờ mà mỗi cải tiến giải quyết.
3. Thiết kế một **test ngăn lỗi doanh thu nhân đôi** trước publish; kiểm tra cả quan hệ khóa và kết quả tổng hợp.
4. Nếu team chuyển tất cả test có ý nghĩa sang ban đêm, hai chỉ số nào có thể đẹp hơn dù rủi ro thật tăng?
5. Đề xuất dashboard tối thiểu gồm một chỉ số tốc độ, một chỉ số phản hồi, một chỉ số độ tin cậy và một chỉ số dữ liệu.
6. Giả sử sau cải tiến có 20 deployment, 2 deployment gây incident và P90 phản hồi CI 8 phút. Tính mức thay đổi so với trước và nêu **ít nhất hai lý do** chưa nên kết luận ngay rằng mọi cải tiến đều có tác dụng nhân quả.

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. `3/12 = 25%`. `24/48 = 50%` là tỷ lệ PR có CI lần đầu thất bại trong mẫu; đây là **lỗi trước production** và còn dùng mẫu số khác.
2. Ví dụ: schema/contract checks trong PR để bắt 8 lỗi sớm; sửa flaky tests và cô lập fixtures để giảm 7 lần rerun; thêm Spark integration/quality gates và kiểm tra join khóa để tránh lỗi sản phẩm dữ liệu. Cũng có thể ưu tiên IAM nếu số liệu queue/setup chứng minh đây là nút thắt.
3. Test `dim_customers` là duy nhất theo khóa join **trong phạm vi hiệu lực được dùng**, cùng kiểm tra tổng `mart.daily_revenue` không tăng bất thường khi join; dùng fixture có hai bản ghi trùng khóa và yêu cầu publish bị chặn nếu vi phạm.
4. PR check có thể chạy nhanh hơn và tỷ lệ CI đỏ quan sát tại PR có thể giảm, nhưng lỗi sẽ xuất hiện muộn ở nightly hoặc production. Không được coi đây là cải tiến nếu chất lượng dữ liệu giảm.
5. Ví dụ: median/P90 lead time; P90 first actionable CI feedback; change failure rate hoặc recovery time; freshness SLO và reconciliation/uniqueness failure.
6. Change failure rate mới `2/20 = 10%`, giảm **15 điểm phần trăm**; P90 feedback `24 → 8 phút`, giảm **66,7%**. Cần kiểm tra số mẫu, độ phức tạp các PR, thay đổi định nghĩa incident, runner/nhân sự hoặc gate đã bị loại bỏ; luôn xem chất lượng dữ liệu và dữ liệu được công bố.

</details>

## 11. Checklist dùng trong một vòng cải tiến DataOps

| Câu hỏi | Bằng chứng mong đợi |
| --- | --- |
| Đã định nghĩa deploy code và phát hành dữ liệu theo cùng phạm vi? | Quy ước đo và các event timestamp |
| Có ID nối PR, commit, CI, deploy, job run và snapshot dữ liệu? | Traceability từ thay đổi đến kết quả |
| Đã xem median và P90 thay vì chỉ trung bình? | Phân phối có cửa sổ quan sát |
| Đã phân loại lỗi theo nguyên nhân và giai đoạn phát hiện? | Top lỗi, ảnh hưởng và owner |
| Có phân rã queue, setup, execution, review và publish? | Timeline hoặc phân tích đường găng |
| Có test nhanh tại PR cho schema và logic rủi ro cao? | Kết quả thử nghiệm và fixture |
| Test dbt/Spark có phạm vi phù hợp, CI data cô lập và đáng tái hiện? | Artifact/run kết hợp test coverage |
| Có gate chất lượng và giám sát sau deploy? | Quality report, freshness và alert |
| Đã kiểm tra retry, backfill, idempotency và khôi phục? | Runbook đã thử trên trường hợp thất bại |
| Có giữ nguồn đo “lỗi lần đầu” kể cả khi retry PASS? | Lịch sử test và flaky metrics |
| Có kế hoạch xem lại sau cải tiến và chỉ số bảo vệ? | Baseline, hypothesis, kết quả và quyết định |
| Có kiểm soát dữ liệu nhạy cảm trong log và CI? | Cấu hình quyền, dữ liệu thử và log review |

**Ghi nhớ:** Tốc độ phát hành trong DataOps được cải thiện khi **lỗi được phát hiện sớm, phản hồi đủ rõ, thời gian chờ giảm và recovery đáng tin cậy**. Hãy dùng số liệu từ PR/CI, deployment, run lineage và chất lượng dữ liệu để lựa chọn thay đổi có căn cứ; luôn theo dõi **tốc độ cùng mức lỗi và tác động tới consumer**. Một pipeline chạy nhanh hơn nhưng công bố dữ liệu sai không phải là một lần phát hành tốt.

