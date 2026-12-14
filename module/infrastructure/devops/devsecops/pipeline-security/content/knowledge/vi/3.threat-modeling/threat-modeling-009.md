# Lạm dụng tài nguyên, vòng kích hoạt và gây gián đoạn pipeline

## Mục tiêu và phạm vi

Pipeline CI/CD là một hệ thống thực thi tự động. Mỗi sự kiện có thể tạo ra job; mỗi job tiêu thụ runner, CPU, bộ nhớ, dung lượng lưu trữ, băng thông, quota API và thời gian của đội ngũ. Nếu số lần kích hoạt, mức song song hoặc thời gian chạy không được giới hạn, một lỗi cấu hình hay một tác nhân có chủ đích có thể làm cạn tài nguyên, tạo hàng đợi kéo dài, tăng chi phí và trì hoãn phát hành.

Bài học này thuộc module **DEVSECOPS_PIPELINE_SECURITY**, tập trung vào mô hình đe dọa đối với **lạm dụng tài nguyên, vòng kích hoạt và gây gián đoạn pipeline**. Phạm vi bao gồm sự kiện kích hoạt, job fan-out, matrix build, retry, runner, cache, artifact, log, webhook, quota dịch vụ và các workflow tự gọi lẫn nhau.

Mục tiêu không chỉ là giữ cho một lần build chạy thành công. Pipeline cần duy trì khả năng phục vụ công việc hợp lệ, bảo vệ quota và chi phí, ngăn một luồng công việc chiếm hết năng lực của các luồng khác, đồng thời giữ lại bằng chứng để điều tra khi có hành vi bất thường.

Sau khi học, người học có thể:

- Xác định tài nguyên, quota và dịch vụ phụ thuộc cần bảo vệ trong pipeline.
- Nhận diện nguồn kích hoạt có thể tạo ra nhiều job hoặc tạo vòng lặp.
- Phân tích đường tấn công dẫn tới cạn runner, nghẽn hàng đợi, tăng chi phí hoặc mất khả năng phát hành.
- Thiết kế giới hạn số job, thời gian chạy, retry, concurrency, dung lượng và tần suất.
- Ngăn workflow tự kích hoạt lặp lại mà vẫn duy trì được chuỗi build và deploy hợp lệ.
- Kiểm chứng cơ chế backpressure, deduplication, cancellation và cảnh báo bằng thử nghiệm có kiểm soát.
- Xây dựng bằng chứng và quy trình ứng phó khi pipeline bị lạm dụng hoặc gián đoạn.

## 1. Hiểu tài nguyên và mục tiêu sẵn sàng của pipeline

### 1.1. Pipeline cũng là một hệ thống cần bảo vệ tính sẵn sàng

Một pipeline có thể bảo vệ mã nguồn và artifact tốt nhưng vẫn thất bại nếu không còn runner để chạy job phát hành. Tính sẵn sàng của pipeline phụ thuộc vào nhiều tài nguyên và dịch vụ:

| Tài nguyên | Cách bị tiêu thụ | Hậu quả khi cạn hoặc quá tải |
|---|---|---|
| Runner và worker | Quá nhiều job đồng thời hoặc job chạy quá lâu | Job hợp lệ phải chờ; phát hành bị trì hoãn |
| CPU và bộ nhớ | Build nặng, matrix lớn, tiến trình không kết thúc | Runner chậm, bị OOM hoặc mất ổn định |
| Thời gian thực thi / quota phút CI | Workflow lặp, retry vô hạn, build không cần thiết | Hết quota hoặc tăng chi phí |
| Hàng đợi và concurrency slot | Số job đến vượt năng lực xử lý | Độ trễ tăng, job hết hạn hoặc bị hủy |
| Dung lượng artifact | Upload nhiều bản build hoặc giữ file quá lâu | Registry đầy, chi phí lưu trữ tăng |
| Cache | Cache key phân mảnh, ghi cache liên tục hoặc kích thước không giới hạn | Tăng lưu trữ, cache miss và thời gian tải |
| Log và telemetry | Debug quá chi tiết hoặc job lặp ghi log lớn | Tăng chi phí, khó tìm sự kiện quan trọng |
| API và registry quota | Polling, tải dependency, upload hoặc webhook quá thường xuyên | Bị throttling, khóa truy cập hoặc gián đoạn |
| Băng thông và kết nối mạng | Tải image, dependency hoặc artifact lớn | Build chậm, nghẽn dịch vụ phụ thuộc |
| Sự chú ý của đội vận hành | Cảnh báo lặp và lỗi giả | Alert fatigue, bỏ lỡ sự cố thật |

Hãy lập danh mục tài nguyên theo từng tầng: nền tảng CI, runner, kho mã, kho dependency, registry, secret manager, cloud API, hệ thống triển khai và hệ thống quan sát. Với mỗi tài nguyên, ghi rõ đơn vị đo, giới hạn, chủ sở hữu, cách cảnh báo và quy trình tăng năng lực.

### 1.2. Xác định mục tiêu sẵn sàng và mức dịch vụ

Không phải job nào cũng có cùng mức ưu tiên. Một job kiểm tra tài liệu có thể chờ lâu hơn job vá lỗi bảo mật khẩn cấp hoặc phát hành production.

Xác định các mục tiêu vận hành phù hợp:

- **Thời gian chờ hàng đợi:** khoảng thời gian từ lúc sự kiện được nhận đến khi job bắt đầu.
- **Thời gian hoàn tất:** thời gian từ lúc bắt đầu đến khi có kết quả.
- **Tỷ lệ thành công:** tỷ lệ job hoàn thành theo chính sách, không tính các lần chạy trùng lặp.
- **Năng lực xử lý:** số job hoặc pipeline có thể hoàn tất trong một khoảng thời gian.
- **Độ trễ phát hành:** thời gian từ commit được duyệt đến khi artifact được phát hành hoặc triển khai.
- **Khả năng phục hồi:** thời gian cần để đưa pipeline trở lại trạng thái vận hành bình thường sau sự cố.

Đặt mục tiêu theo loại công việc và mức độ quan trọng. Ví dụ, workflow phát hành có thể có hàng đợi ưu tiên riêng; workflow chạy theo lịch có thể được phân tán thời điểm để tránh tạo tải đồng loạt. Không đặt mục tiêu chỉ dựa trên thời gian chạy trung bình: hãy theo dõi cả phân vị cao, chẳng hạn p95, vì một số job kéo dài có thể chiếm runner và gây nghẽn.

### 1.3. Xác định giới hạn và ngân sách tài nguyên

Với mỗi job, ước lượng hoặc đo:

- Số runner hoặc executor cần thiết.
- CPU, bộ nhớ và dung lượng đĩa.
- Thời gian tối đa.
- Số lần retry.
- Số artifact và tổng kích thước.
- Dung lượng cache được phép.
- Số lần gọi API và tốc độ gọi.
- Số job con được tạo.
- Số môi trường hoặc dịch vụ bên ngoài cần truy cập.

Từ đó xác định ngân sách cho từng workflow, repository, nhóm hoặc tenant. Giới hạn ở một cấp có thể không đủ nếu một repository tạo nhiều workflow khác nhau. Ngược lại, quota toàn tổ chức có thể bị một nhóm sử dụng hết nếu không có phân bổ công bằng.

Nên phân biệt **hard limit** và **soft limit**:

- Hard limit chặn, hủy hoặc từ chối công việc khi vượt ngưỡng.
- Soft limit tạo cảnh báo hoặc yêu cầu phê duyệt trước khi tiếp tục.

Các thao tác nhạy cảm như deploy production có thể cần hard limit cho số job đồng thời; một đợt quét bảo mật diện rộng có thể dùng soft limit kèm lịch chạy được kiểm soát.

## 2. Mô hình đe dọa cho kích hoạt và tiêu thụ tài nguyên

### 2.1. Xác định tác nhân và nguồn kích hoạt

Các tác nhân hoặc nguồn gây tải có thể gồm:

- Người dùng gửi nhiều pull request, push hoặc yêu cầu chạy thủ công.
- Pull request từ fork kích hoạt workflow tốn tài nguyên.
- Tài khoản hoặc token bị chiếm quyền tạo sự kiện hàng loạt.
- Workflow bị lỗi khiến một job tạo thêm job hoặc commit liên tục.
- Bot tự động phản hồi sự kiện của bot khác.
- Webhook được gửi lại nhiều lần do timeout hoặc lỗi xác nhận.
- Dependency hoặc script build có hành vi chạy lâu, tải nhiều dữ liệu hoặc tạo tiến trình không kết thúc.
- Lịch chạy trùng thời điểm tạo ra đợt tải lớn.
- Một hệ thống bên ngoài liên tục yêu cầu kiểm tra trạng thái hoặc tải artifact.

Không mặc định rằng mọi tải tăng cao đều là tấn công. Một đợt phát hành lớn, sự cố dependency hoặc thay đổi cấu hình có thể tạo ra tải bất thường nhưng hợp lệ. Mô hình đe dọa cần giúp phân biệt nguồn, ý định, phạm vi và tác động.

### 2.2. Lập danh mục sự kiện kích hoạt

Liệt kê toàn bộ sự kiện có thể bắt đầu hoặc tiếp tục pipeline:

| Nguồn sự kiện | Ví dụ | Rủi ro cần xem xét |
|---|---|---|
| Mã nguồn | Push, tag, pull request, merge | Nhiều lần kích hoạt từ thay đổi liên tiếp |
| Workflow | Workflow hoàn tất, workflow được gọi | Chuỗi phụ thuộc có thể tạo vòng lặp |
| Artifact | Package được publish, image được cập nhật | Build tạo artifact rồi artifact lại kích hoạt build |
| Triển khai | Deployment hoàn tất hoặc thất bại | Workflow phản hồi trạng thái deploy và tự lặp |
| Thủ công | Nút chạy, API dispatch | Người dùng hoặc token tạo nhiều lần chạy |
| Theo lịch | Cron, lịch quét định kỳ | Nhiều job bắt đầu cùng thời điểm |
| Webhook ngoài | Registry, ticketing, cloud event | Gửi lặp, retry hoặc nguồn không xác thực |
| Tự động hóa | Bot tạo commit, comment hoặc release | Bot kích hoạt lại chính workflow xử lý bot |

Với từng nguồn, ghi lại ai có thể tạo sự kiện, cách xác thực, bộ lọc, giới hạn tần suất, khóa chống trùng và đường đi tiếp theo. Đặc biệt, ghi rõ workflow nào có thể phát sinh sự kiện mới.

### 2.3. Xác định đường tấn công và tác động

Một kịch bản đe dọa nên mô tả:

- **Tài sản:** runner, quota, registry, API hoặc năng lực phát hành.
- **Nguồn kích hoạt:** sự kiện hoặc hành động khởi đầu.
- **Điều kiện:** quyền, cấu hình hoặc phụ thuộc cần thiết.
- **Đường lan truyền:** job nào tạo job tiếp theo, retry hoặc tải phụ.
- **Tác động:** cạn tài nguyên, tăng chi phí, nghẽn hàng đợi, mất khả năng phát hành.
- **Kiểm soát:** giới hạn hoặc cơ chế phát hiện hiện có.
- **Bằng chứng:** log, metric, audit event và quan hệ giữa các lần chạy.

Ví dụ, một workflow phản ứng với sự kiện publish artifact. Workflow đó lại publish một artifact mới vào cùng registry. Sự kiện publish mới tiếp tục khởi chạy workflow. Nếu không có điều kiện dừng, một thay đổi ban đầu có thể tạo ra chuỗi chạy lặp không giới hạn.

### 2.4. Phân biệt lỗi cấu hình, lạm dụng và tấn công

Ba trường hợp có thể tạo ra biểu hiện giống nhau:

- **Lỗi cấu hình:** một workflow được đặt trigger quá rộng hoặc retry không có giới hạn.
- **Lạm dụng:** người dùng sử dụng chức năng hợp lệ với tần suất hoặc quy mô vượt mục đích.
- **Tấn công có chủ đích:** tác nhân cố tình tạo sự kiện, job hoặc tải để làm gián đoạn pipeline hay tăng chi phí.

Không cần xác định động cơ trước khi bảo vệ hệ thống. Khi vượt ngưỡng, cơ chế kiểm soát phải giảm tác động ngay; việc phân loại nguyên nhân có thể thực hiện sau dựa trên danh tính, lịch sử và bằng chứng.

## 3. Các kiểu lạm dụng tài nguyên phổ biến

### 3.1. Job fan-out không giới hạn

Một job có thể tạo nhiều job con bằng matrix, workflow dispatch, API hoặc hệ thống điều phối bên ngoài. Nếu số phần tử đầu vào không được giới hạn, một thay đổi nhỏ có thể tạo ra số lượng job rất lớn.

Ví dụ về nguồn fan-out:

- Matrix theo mọi phiên bản runtime, hệ điều hành, kiến trúc và cấu hình.
- Quét tất cả repository hoặc package trong một tổ chức.
- Tạo một job cho mỗi tệp hoặc mỗi thành phần mà không giới hạn số lượng.
- Job gọi workflow con theo danh sách lấy từ dữ liệu bên ngoài.
- Một job thất bại tạo nhiều job kiểm tra lại cùng lúc.

Rủi ro không chỉ là tổng số job. Fan-out có thể làm đầy hàng đợi, chiếm runner, tạo hàng nghìn artifact hoặc làm cạn API quota.

Biện pháp kiểm soát:

- Đặt trần số phần tử matrix và số job con.
- Xác thực kích thước đầu vào trước khi tạo job.
- Dùng danh sách thành phần được phép hoặc chia batch có kích thước cố định.
- Hạn chế số job đồng thời theo workflow và repository.
- Chỉ tạo job cho thành phần thực sự bị ảnh hưởng, nhưng phải bảo đảm bộ lọc không bỏ sót kiểm tra bảo mật bắt buộc.
- Yêu cầu phê duyệt cho tác vụ quét hoặc build diện rộng.

### 3.2. Build kéo dài hoặc tiêu thụ tài nguyên bất thường

Một job có thể chạy rất lâu do vòng lặp, kiểm thử treo, dependency tải chậm, compiler tiêu thụ quá nhiều bộ nhớ hoặc tiến trình con không được dọn dẹp.

Biện pháp kiểm soát:

- Đặt timeout ở cấp job và step nếu nền tảng hỗ trợ.
- Đặt giới hạn CPU, bộ nhớ và đĩa cho runner hoặc container.
- Dùng watchdog để phát hiện tiến trình không có tiến triển.
- Hủy tiến trình con khi job bị timeout hoặc cancel.
- Tách job cần tài nguyên lớn vào runner pool riêng có quota.
- Lưu metric thời gian và tài nguyên theo workflow để nhận diện thay đổi bất thường.
- Không tự động tăng loại runner hoặc tài nguyên vô hạn khi job thất bại.

Một job timeout nhưng để lại process nền có thể tiếp tục tiêu thụ tài nguyên. Kiểm tra vòng đời của container, process, volume và runner sau khi job kết thúc.

### 3.3. Retry storm

Retry hữu ích khi lỗi là tạm thời, nhưng retry vô hạn hoặc đồng loạt có thể làm sự cố nặng hơn. Ví dụ, registry đang quá tải; hàng trăm job cùng retry ngay lập tức; các request mới tiếp tục làm registry nghẽn.

Biện pháp kiểm soát:

- Giới hạn số lần retry và tổng thời gian thử lại.
- Chỉ retry lỗi tạm thời đã phân loại; không retry lỗi xác thực, chính sách hoặc đầu vào không hợp lệ.
- Dùng exponential backoff và jitter để phân tán yêu cầu.
- Tôn trọng chỉ dẫn retry hoặc thời gian chờ từ dịch vụ phụ thuộc khi có.
- Dùng circuit breaker để tạm ngừng gọi dịch vụ đang lỗi.
- Có giới hạn retry ở cả client, workflow và dịch vụ trung gian để tránh nhân số lần thử qua nhiều lớp.

Nếu mỗi tầng đều tự retry nhiều lần, tổng số lần gọi có thể nhân lên nhanh chóng. Hãy tính tổng ngân sách retry xuyên suốt chuỗi gọi, không chỉ cấu hình từng thành phần riêng lẻ.

### 3.4. Chiếm dụng hàng đợi và runner pool

Một workflow có thể tạo nhiều job không quan trọng và chiếm hết runner. Job phát hành, vá lỗi hoặc kiểm tra bảo mật khẩn cấp phải chờ phía sau.

Biện pháp kiểm soát:

- Tách runner pool theo mức tin cậy và mức độ quan trọng.
- Dùng quota hoặc concurrency limit theo repository, team và workflow.
- Áp dụng chính sách ưu tiên có giới hạn, tránh để một nhóm độc chiếm tài nguyên.
- Đặt giới hạn tuổi tối đa cho job chờ và hủy job đã lỗi thời.
- Hạn chế job trùng lặp cho cùng commit và cùng mục đích.
- Duy trì năng lực dự phòng cho tác vụ vận hành và phát hành quan trọng.

Không cấp ưu tiên cao cho mọi job. Nếu tất cả workflow đều có priority cao, chính sách ưu tiên không còn tác dụng.

### 3.5. Làm đầy artifact, cache và log

Tác vụ build có thể tạo nhiều bản artifact, cache key mới liên tục hoặc log lớn. Nếu không có thời hạn lưu giữ và giới hạn dung lượng, lưu trữ sẽ tăng dần cho tới khi gây lỗi hoặc tăng chi phí.

Biện pháp kiểm soát:

- Đặt retention theo loại artifact và mục đích sử dụng.
- Xóa bản build tạm theo chính sách, giữ lại artifact phát hành và bằng chứng cần kiểm toán.
- Đặt giới hạn kích thước upload và số artifact mỗi lần chạy.
- Hạn chế cache key theo tập biến cần thiết, tránh đưa timestamp hoặc dữ liệu ngẫu nhiên vào key.
- Đặt quota cache theo repository hoặc nhóm.
- Không cache dữ liệu bí mật hoặc dữ liệu có mức tin cậy khác nhau trong cùng namespace.
- Giới hạn log và tắt debug sau khi điều tra xong.
- Giám sát tốc độ tăng dung lượng, không chỉ tổng dung lượng hiện tại.

Không xóa log kiểm toán hoặc bằng chứng phát hành chỉ để giải phóng dung lượng. Chính sách retention phải phân biệt dữ liệu tạm và bằng chứng cần giữ.

### 3.6. Lạm dụng API và dịch vụ phụ thuộc

Polling liên tục, tải dependency lặp lại, truy vấn registry quá nhiều hoặc webhook không có deduplication có thể làm dịch vụ phụ thuộc vượt quota.

Biện pháp kiểm soát:

- Ưu tiên event-driven thay cho polling thường xuyên khi có thể.
- Cache kết quả có thời hạn phù hợp.
- Dùng pagination và batch có giới hạn.
- Đặt rate limit theo danh tính và dịch vụ.
- Hạn chế số request đồng thời.
- Tôn trọng quota và cơ chế throttling của nhà cung cấp.
- Ghi nhận request ID, status code và thời gian chờ để phân biệt lỗi dịch vụ với lỗi pipeline.
- Không retry tức thì khi nhận phản hồi throttling.

### 3.7. Lãng phí tài nguyên do công việc trùng lặp

Một commit có thể kích hoạt nhiều workflow thực hiện cùng một phép kiểm tra. Người dùng có thể nhấn chạy lại trong khi lần trước vẫn đang chạy; webhook có thể gửi cùng sự kiện nhiều lần.

Biện pháp kiểm soát:

- Tạo khóa idempotency dựa trên nguồn sự kiện, commit, workflow và mục đích.
- Deduplicate các sự kiện lặp trong một khoảng thời gian phù hợp.
- Dùng concurrency group cho công việc mà chỉ cần một lần chạy mới nhất.
- Hủy job cũ khi có commit mới nếu kết quả cũ không còn giá trị.
- Lưu trạng thái xử lý sự kiện để tránh thực hiện lại thao tác không idempotent.
- Không deduplicate mù quáng các bước cần chạy riêng cho từng môi trường hoặc từng artifact.

## 4. Vòng kích hoạt và cách ngăn chặn

### 4.1. Vòng lặp sự kiện là gì?

Vòng kích hoạt xảy ra khi một workflow tạo ra sự kiện kích hoạt lại chính nó hoặc một workflow khác, và chuỗi đó tiếp tục mà không có điều kiện dừng phù hợp.

Ví dụ tổng quát:

```mermaid
flowchart TD
    A["Commit hoặc sự kiện ngoài"] --> B["Workflow A chạy"]
    B --> C["Tạo commit / tag / artifact"]
    C --> D["Sự kiện mới được phát"]
    D --> E["Workflow B chạy"]
    E --> F["Tạo thay đổi hoặc artifact tiếp theo"]
    F --> D
```

Các vòng lặp có thể phát sinh từ:

- Workflow tạo commit mới, commit mới lại kích hoạt workflow.
- Workflow publish artifact, registry phát webhook, webhook lại kích hoạt build.
- Workflow deploy cập nhật trạng thái, sự kiện trạng thái kích hoạt workflow deploy lần nữa.
- Bot tạo comment, workflow phản ứng với comment, bot lại tạo comment.
- Workflow A khởi chạy B; B gửi dispatch cho A.
- Một bước tự động hóa cập nhật version hoặc lockfile trên mỗi lần chạy mà không kiểm tra thay đổi thực tế.

Vòng lặp có thể không xảy ra ngay lập tức. Một chuỗi sự kiện qua webhook, queue hoặc lịch chạy có thể tạo vòng lặp chậm, khó nhận biết nếu chỉ xem một lần chạy.

### 4.2. Vẽ đồ thị phụ thuộc sự kiện

Tạo đồ thị gồm:

- **Nút:** event, workflow, job, bot, artifact hoặc dịch vụ.
- **Cạnh:** hành động tạo ra sự kiện tiếp theo.
- **Điều kiện:** bộ lọc, branch, tag, actor, loại artifact hoặc trạng thái.
- **Danh tính:** principal phát sinh hành động.
- **Điểm dừng:** điều kiện khiến chuỗi không tiếp tục.

Ví dụ:

| Thành phần | Sự kiện nhận | Hành động phát sinh | Workflow tiếp theo |
|---|---|---|---|
| Workflow kiểm tra | Pull request | Tạo báo cáo | Workflow báo cáo |
| Workflow báo cáo | Artifact báo cáo mới | Publish báo cáo | Workflow publish |
| Workflow publish | Package mới | Gửi webhook | Workflow đồng bộ |
| Workflow đồng bộ | Commit cập nhật | Push commit | Workflow kiểm tra |

Bảng này giúp nhìn thấy vòng lặp qua nhiều repository hoặc dịch vụ. Không chỉ kiểm tra một tệp workflow riêng lẻ; cần kiểm tra cả các webhook, bot và API có thể tạo sự kiện mới.

### 4.3. Phân biệt sự kiện do người dùng và do automation tạo

Nhiều nền tảng có hành vi khác nhau đối với sự kiện do token người dùng, token ứng dụng hoặc token mặc định của workflow tạo ra. Không dựa vào giả định rằng một loại token sẽ luôn chặn hoặc luôn cho phép workflow tiếp theo.

Hãy xác minh cụ thể:

- Principal nào tạo commit, tag, release hoặc dispatch?
- Sự kiện được phát dưới danh tính người dùng, bot hay service account?
- Token có quyền tạo sự kiện tiếp theo không?
- Nền tảng có quy tắc đặc biệt với sự kiện do workflow tạo ra không?
- Webhook có gửi lại khi không nhận được xác nhận?
- Workflow tiếp theo có thể phân biệt nguồn gốc sự kiện không?

Coi danh tính và nguồn sự kiện là đầu vào bảo mật. Bộ lọc theo tên bot đơn thuần không đủ nếu nhiều automation dùng chung danh tính hoặc tên có thể bị giả mạo.

### 4.4. Kiểm soát vòng lặp bằng điều kiện kích hoạt

Một số biện pháp hữu ích:

- Chỉ lắng nghe loại sự kiện và nhánh cần thiết.
- Dùng path filter để giảm build không liên quan, nhưng không coi path filter là ranh giới bảo mật duy nhất.
- Tách luồng build, publish và deploy để mỗi luồng có trigger rõ ràng.
- Loại trừ các thay đổi do automation tạo ra khi chúng không cần xử lý lại.
- Chỉ tạo commit hoặc artifact khi nội dung thực sự thay đổi.
- Đánh dấu commit, artifact hoặc event có nguồn automation bằng metadata đáng tin cậy.
- Kiểm tra actor, repository, ref, event type và trạng thái review trước bước nhạy cảm.
- Giới hạn số lần một sự kiện có thể tạo ra workflow tiếp theo.

Bộ lọc nên dựa trên danh tính đã xác thực và metadata được nền tảng bảo vệ, không dựa trên một chuỗi do người gửi tự khai trong tiêu đề hoặc nội dung commit.

### 4.5. Idempotency và deduplication

Một thao tác idempotent có thể được thực hiện nhiều lần với cùng đầu vào mà trạng thái cuối không thay đổi ngoài dự kiến. Đây là thuộc tính quan trọng với webhook, retry và job chạy lại.

Ví dụ, cập nhật trạng thái triển khai cho cùng một deployment ID nên trả lại kết quả hiện có thay vì tạo một deployment mới mỗi lần nhận request lặp.

Một khóa idempotency có thể được xây dựng từ:

`hash(event_id, repository, commit, workflow, operation)`

Khóa cần được tạo từ dữ liệu đã xác thực và có phạm vi lưu giữ phù hợp. Nếu dùng khóa quá rộng, hai công việc hợp lệ có thể bị gộp nhầm. Nếu khóa chứa timestamp hoặc giá trị ngẫu nhiên, các sự kiện trùng lặp có thể không được nhận diện.

Với webhook, lưu trạng thái đã nhận và đã xử lý; phản hồi nhanh cho sự kiện trùng; chỉ thực hiện thao tác một lần. Với thao tác không thể đảo ngược như publish hoặc deploy, kiểm tra trạng thái đích trước khi thực hiện lại.

### 4.6. Giới hạn độ sâu và số lần chuyển tiếp

Trong chuỗi workflow gọi nhau, có thể duy trì:

- Correlation ID để liên kết các lần chạy cùng một chuỗi.
- Event ID để nhận diện một sự kiện duy nhất.
- Parent run ID để biết workflow nào tạo workflow hiện tại.
- Hop count hoặc generation để giới hạn độ sâu chuỗi.
- Thời hạn tối đa cho toàn bộ chuỗi.
- Số lần dispatch tối đa cho một event hoặc một commit.

Khi vượt giới hạn, dừng chuỗi và ghi lý do. Giới hạn độ sâu không thay thế xác minh nguồn sự kiện, nhưng giúp ngăn lỗi logic tạo ra chuỗi không giới hạn.

## 5. Thiết kế kiểm soát tài nguyên

### 5.1. Giới hạn concurrency và tổng số job

Giới hạn concurrency ở nhiều cấp:

- **Job:** số tiến trình hoặc job con đồng thời.
- **Workflow:** số lần chạy của cùng workflow.
- **Repository:** tổng tải do một repository tạo ra.
- **Nhóm hoặc tenant:** phân bổ công bằng giữa các nhóm.
- **Tổ chức:** giới hạn tổng tải và giữ năng lực dự phòng.

Chọn hành vi khi đạt giới hạn:

- Xếp hàng nếu công việc vẫn còn giá trị.
- Hủy lần chạy cũ nếu chỉ cần kết quả mới nhất.
- Từ chối hoặc yêu cầu phê duyệt với tác vụ vượt ngân sách.
- Giảm mức song song cho công việc không khẩn cấp.
- Chuyển sang runner pool phù hợp nếu còn năng lực và quyền cho phép.

Không hủy job chỉ vì có job mới hơn nếu job cũ đang thực hiện một thao tác cần hoàn tất như migration hoặc phát hành đã được phê duyệt. Cần xác định rõ thao tác nào an toàn để cancel và thao tác nào cần cơ chế hoàn tất hoặc rollback.

### 5.2. Timeout, cancellation và cleanup

Mỗi job nên có thời hạn tối đa tương ứng với mục tiêu. Các step có thể cần timeout ngắn hơn job tổng thể để phát hiện sớm lỗi.

Khi cancel hoặc timeout:

- Dừng tiến trình con và container.
- Thu hồi credential tạm nếu có thể.
- Xóa workspace tạm và mount nhạy cảm.
- Không để daemon hoặc process nền tiếp tục chạy.
- Ghi lại nguyên nhân kết thúc và thời gian đã tiêu thụ.
- Đảm bảo thao tác dang dở không để lại trạng thái phát hành không nhất quán.

Cleanup phải idempotent để có thể chạy lại an toàn. Với thao tác triển khai, cần phân biệt hủy trước khi thay đổi, hủy giữa quá trình và hủy sau khi thay đổi đã hoàn tất.

### 5.3. Rate limit và backpressure

Rate limit giới hạn tốc độ nhận hoặc xử lý yêu cầu. Backpressure làm chậm hoặc từ chối nguồn tạo tải khi hệ thống phía sau không còn khả năng xử lý.

Áp dụng theo:

- Principal hoặc service account.
- Repository hoặc nhóm.
- Loại sự kiện.
- API endpoint hoặc dịch vụ phụ thuộc.
- Loại tài nguyên, chẳng hạn publish, scan hoặc deploy.
- Khoảng thời gian ngắn và dài.

Khi hệ thống quá tải, có thể:

- Trả trạng thái retry sau một khoảng chờ.
- Đưa yêu cầu vào hàng đợi có giới hạn.
- Từ chối sự kiện trùng lặp.
- Tạm ngừng workflow ít ưu tiên.
- Giảm số job matrix hoặc kích thước batch.
- Mở circuit breaker với dịch vụ phụ thuộc đang lỗi.

Hàng đợi cũng phải có giới hạn. Một queue không giới hạn chỉ chuyển vấn đề từ runner sang bộ nhớ và thời gian chờ.

### 5.4. Retry có ngân sách

Một chính sách retry nên xác định:

| Thuộc tính | Câu hỏi |
|---|---|
| Lỗi có thể retry | Timeout, throttling hay lỗi mạng nào được xem là tạm thời? |
| Số lần tối đa | Tối đa bao nhiêu lần thử cho mỗi thao tác? |
| Backoff | Khoảng chờ tăng theo quy tắc nào? |
| Jitter | Các client có được phân tán thời điểm retry không? |
| Tổng thời gian | Retry có vượt thời hạn của pipeline không? |
| Idempotency | Thao tác có an toàn khi thực hiện lại không? |
| Circuit breaker | Khi nào tạm dừng gọi dịch vụ? |
| Bằng chứng | Có ghi số lần thử và nguyên nhân không? |

Không retry tự động các lỗi như thiếu quyền, policy deny, secret sai hoặc đầu vào không hợp lệ. Các lỗi đó cần được xử lý tại nguồn; retry chỉ làm tăng tải và che khuất nguyên nhân.

### 5.5. Quản lý runner pool và ưu tiên

Phân loại runner theo:

- Mức tin cậy của mã được thực thi.
- Quyền truy cập mạng và tài nguyên nội bộ.
- Nhu cầu CPU, bộ nhớ, GPU hoặc dung lượng đĩa.
- Mức ưu tiên và mục đích công việc.
- Khả năng hủy, tái tạo và làm sạch.

Duy trì quota và fairness để một workflow không thể chiếm hết runner. Các tác vụ phát hành, vá lỗi bảo mật hoặc phục hồi có thể có pool dự phòng riêng. Runner tự quản lý cần có cơ chế scale có giới hạn; không để một đợt trigger bất thường tự động tạo số máy không kiểm soát.

### 5.6. Giới hạn artifact, cache và log

Thiết lập chính sách theo loại dữ liệu:

- Artifact kiểm thử có retention ngắn.
- Artifact phát hành được lưu theo yêu cầu vận hành và kiểm toán.
- Cache có quota, giới hạn kích thước và namespace theo mức tin cậy.
- Log có thời gian lưu giữ, giới hạn dung lượng và quyền truy cập.
- Bằng chứng audit được bảo vệ khỏi xóa hoặc ghi đè tùy tiện.

Đo tốc độ tăng dung lượng. Nếu một workflow bắt đầu tạo gấp nhiều lần số artifact hoặc log so với đường cơ sở, cảnh báo sớm có thể ngăn hệ thống đầy trước khi job phát hành bị ảnh hưởng.

## 6. Ví dụ cấu hình giới hạn theo chính sách

Ví dụ dưới đây là **mô hình cấu hình khái niệm**, không phải cú pháp trực tiếp của một nền tảng CI cụ thể. Mục đích là thể hiện các giới hạn cần có; khi triển khai, ánh xạ từng thuộc tính sang tính năng tương ứng của nền tảng.

```yaml
workflow_policy:
  triggers:
    allowed_events:
      - pull_request
      - push
    allowed_branches:
      - main
      - release/*
    ignore_automation_origin_when:
      operation: generated_report

  execution:
    max_parallel_jobs: 12
    max_matrix_entries: 24
    job_timeout_minutes: 30
    workflow_timeout_minutes: 90
    max_child_dispatches_per_run: 3

  retry:
    max_attempts: 2
    strategy: exponential_backoff_with_jitter
    retryable_errors:
      - transient_network
      - service_throttling

  deduplication:
    key_fields:
      - event_id
      - repository
      - commit
      - workflow
      - operation
    retention_minutes: 120

  storage:
    max_artifact_bytes_per_run: 500000000
    max_cache_bytes_per_repository: 2000000000
    test_artifact_retention_days: 7

  protection:
    require_approval_for_wide_matrix: true
    preserve_release_runner_capacity: true
    stop_on_dispatch_limit: true
```

Các điểm cần kiểm chứng khi chuyển thành cấu hình thực:

- Trigger chỉ nhận loại sự kiện và nhánh cần thiết.
- Số phần tử matrix và job con bị giới hạn trước khi tạo runner.
- Timeout bao phủ cả job và chuỗi workflow.
- Retry chỉ áp dụng cho lỗi tạm thời và có tổng ngân sách.
- Khóa deduplication được tạo từ sự kiện đã xác thực.
- Quota lưu trữ không làm mất bằng chứng phát hành.
- Tác vụ quét diện rộng cần phê duyệt hoặc có lịch riêng.
- Năng lực runner cho tác vụ quan trọng được bảo vệ.

Không dùng các con số trong ví dụ làm chuẩn chung. Hãy đặt ngưỡng theo số đo thực tế, quota nhà cung cấp, thời gian phát hành và mức độ quan trọng của từng workload.

## 7. Phát hiện sớm và giám sát

### 7.1. Metric cần theo dõi

| Nhóm | Metric | Dấu hiệu bất thường |
|---|---|---|
| Trigger | Số sự kiện theo loại, actor, repository | Tăng đột ngột hoặc cùng một event lặp nhiều lần |
| Queue | Độ sâu hàng đợi, thời gian chờ p50/p95 | Queue tăng liên tục dù số runner không đổi |
| Job | Số lần chạy, job đồng thời, thời lượng | Một workflow tạo nhiều job hơn đường cơ sở |
| Retry | Số lần retry, tỷ lệ retry, retry theo dịch vụ | Nhiều job cùng retry một dependency |
| Runner | CPU, memory, disk, network, thời gian idle | Pool bão hòa hoặc runner không được giải phóng |
| Storage | Artifact bytes, cache bytes, log bytes | Tăng nhanh hoặc nhiều key mới bất thường |
| API | Request rate, throttling, timeout, error rate | Gần hoặc vượt quota dịch vụ |
| Cost | Chi phí theo repository, workflow, nhóm | Tăng đột biến không gắn với phát hành đã biết |
| Release | Thời gian từ merge đến deploy | Job phát hành bị trì hoãn bởi tải không ưu tiên |

Theo dõi theo thời gian và theo chủ thể. Tổng số job toàn tổ chức có thể bình thường trong khi một repository đơn lẻ đang tạo tải bất thường.

### 7.2. Phát hiện vòng lặp

Các dấu hiệu hữu ích:

- Cùng một workflow được kích hoạt liên tục với commit hoặc artifact có quan hệ nguồn gốc gần nhau.
- Chuỗi event có cùng correlation ID nhưng vượt số lần chuyển tiếp dự kiến.
- Một bot tạo commit hoặc comment rồi lại nhận sự kiện từ chính thay đổi đó.
- Workflow A và B luân phiên tạo lần chạy mới.
- Số lần chạy tăng nhưng không có thay đổi mã nguồn tương ứng.
- Cùng một digest được publish hoặc deploy lặp lại.
- Tỷ lệ sự kiện automation trên sự kiện người dùng tăng bất thường.

Cần ghi event ID, parent run ID, actor, commit, artifact digest và workflow version để dựng lại chuỗi. Nếu không có quan hệ nguồn gốc, điều tra vòng lặp sẽ khó phân biệt với nhiều yêu cầu độc lập.

### 7.3. Cảnh báo theo ngưỡng và đường cơ sở

Không dùng một ngưỡng cố định cho mọi repository. Xây dựng đường cơ sở theo:

- Ngày thường và thời điểm phát hành.
- Loại workflow và quy mô repository.
- Số lượng thay đổi hoặc thành phần bị ảnh hưởng.
- Mức độ hoạt động của nhóm.
- Quota và năng lực runner thực tế.

Kết hợp ngưỡng tuyệt đối với mức thay đổi so với đường cơ sở. Ví dụ, cảnh báo khi số lần chạy của một workflow tăng gấp nhiều lần mức thông thường trong một khoảng ngắn, hoặc khi queue của runner phát hành vượt thời gian chờ cho phép.

Cảnh báo cần chỉ ra nguồn tải, workflow, actor, queue và tài nguyên bị ảnh hưởng. Một cảnh báo chỉ nói “CI chậm” không đủ để người vận hành chọn biện pháp phù hợp.

## 8. Kiểm chứng kiểm soát bằng thử nghiệm có giới hạn

### 8.1. Ma trận rủi ro – kiểm soát – bằng chứng

| Rủi ro | Kiểm soát | Thử nghiệm an toàn | Bằng chứng đạt |
|---|---|---|---|
| Matrix tạo quá nhiều job | Giới hạn số phần tử | Gửi đầu vào vượt ngưỡng trong sandbox | Job bị từ chối trước khi tạo runner |
| Workflow tự kích hoạt lặp | Trigger filter, event origin và hop limit | Dùng sự kiện giả lập tạo một chuỗi ngắn | Chuỗi dừng tại giới hạn, có log |
| Webhook gửi lặp | Idempotency và deduplication | Gửi lại cùng event ID | Chỉ một thao tác được thực hiện |
| Retry storm | Retry budget, backoff và circuit breaker | Mô phỏng dịch vụ trả throttling | Số lần gọi bị giới hạn, có khoảng chờ |
| Job chiếm runner quá lâu | Timeout và cleanup | Chạy job thử vượt thời hạn | Job bị hủy, process và runner được dọn |
| Artifact hoặc log tăng bất thường | Quota và retention | Upload dữ liệu thử vượt giới hạn | Upload bị chặn hoặc retention áp dụng đúng |
| Một nhóm chiếm hết runner | Quota và fairness | Tạo tải thử từ nhiều nhóm | Nhóm khác vẫn có năng lực theo chính sách |
| API phụ thuộc bị quá tải | Rate limit và backpressure | Mô phỏng phản hồi lỗi có kiểm soát | Pipeline giảm tốc hoặc tạm dừng đúng cách |

### 8.2. Kiểm tra dương và âm

Kiểm tra dương xác nhận công việc hợp lệ vẫn chạy:

- Một pull request bình thường tạo đúng số job cần thiết.
- Một chuỗi build, publish và deploy hợp lệ hoàn thành.
- Một webhook mới được xử lý.
- Retry cho lỗi mạng tạm thời hoàn tất trong ngân sách.
- Job phát hành quan trọng vẫn có runner theo mục tiêu.

Kiểm tra âm xác nhận hệ thống từ chối hoặc giới hạn hành động không hợp lệ:

- Matrix vượt giới hạn bị chặn.
- Event trùng không tạo thao tác thứ hai.
- Workflow vượt hop limit dừng lại.
- Job quá thời hạn bị hủy.
- Retry vượt ngân sách không tiếp tục.
- Upload vượt quota bị từ chối.
- Caller không đủ quyền không thể tạo dispatch hoặc trigger nhạy cảm.

Không chỉ xác nhận job có trạng thái failed. Kiểm tra rằng runner không tiếp tục chạy, không phát sinh job con ngoài dự kiến và không để lại artifact hoặc credential không cần thiết.

### 8.3. Thử nghiệm trong môi trường kiểm soát

Thử nghiệm tải và vòng lặp cần giới hạn rõ:

- Chỉ chạy trên sandbox hoặc repository thử nghiệm.
- Dùng dữ liệu giả và token có quyền tối thiểu.
- Đặt trần số job, thời gian, dung lượng và request.
- Có người quan sát và nút dừng thử nghiệm.
- Không tạo tải gây ảnh hưởng tới runner pool hoặc dịch vụ production.
- Lưu metric và log để so sánh với kết quả mong đợi.
- Dọn tài nguyên thử nghiệm sau khi hoàn tất.

Mục tiêu là chứng minh giới hạn hoạt động, không phải làm hệ thống thật cạn tài nguyên.

## 9. Ứng phó khi pipeline bị lạm dụng hoặc gián đoạn

### 9.1. Phân loại sự cố

Các dấu hiệu ban đầu có thể gồm:

- Hàng đợi tăng nhanh và job phát hành không bắt đầu.
- Một workflow tạo số lần chạy bất thường.
- Runner pool bão hòa hoặc nhiều runner bị treo.
- Quota API hoặc CI bị tiêu thụ nhanh.
- Artifact, cache hoặc log tăng đột biến.
- Dịch vụ dependency trả throttling hoặc timeout.
- Một chuỗi workflow tạo event lặp lại.

Xác định phạm vi ảnh hưởng: repository, workflow, actor, runner pool, dịch vụ phụ thuộc, môi trường phát hành và khoảng thời gian.

### 9.2. Khoanh vùng và giảm tải

Tùy nguyên nhân, có thể:

1. Tạm dừng trigger hoặc workflow gây tải theo quy trình vận hành.
2. Hạn chế actor, token hoặc endpoint đang tạo sự kiện bất thường.
3. Hủy job trùng lặp, lỗi thời hoặc không ưu tiên.
4. Giảm concurrency và fan-out.
5. Tạm dừng retry với dịch vụ đang quá tải.
6. Bật rate limit hoặc circuit breaker.
7. Giữ năng lực runner cho kiểm tra bảo mật, vá lỗi và phát hành cần thiết.
8. Dừng chuỗi automation tạo vòng lặp bằng cách chặn cạnh kích hoạt đã xác định.
9. Bảo toàn log, event ID và audit trước khi dọn dữ liệu.

Không xóa hàng loạt artifact hoặc log kiểm toán để giảm tải. Nếu cần giải phóng lưu trữ, áp dụng retention cho dữ liệu tạm theo chính sách và ghi nhận quyết định.

### 9.3. Khôi phục có kiểm soát

Sau khi nguồn gây tải được chặn:

- Xác minh hàng đợi đang giảm và runner được giải phóng.
- Kiểm tra quota, registry, cache và dịch vụ phụ thuộc đã phục hồi.
- Chạy thử một workflow nhỏ và một workflow phát hành trong phạm vi cho phép.
- Khôi phục trigger theo từng nhóm thay vì bật tất cả cùng lúc.
- Xác nhận không còn vòng lặp hoặc retry storm.
- Theo dõi metric trong thời gian ổn định sau khôi phục.
- Lưu nguyên nhân gốc, tác động, biện pháp và thay đổi phòng ngừa.

Nếu sự cố liên quan đến token bị lạm dụng, thu hồi hoặc xoay vòng credential phù hợp và kiểm tra các hành động đã thực hiện bằng danh tính đó.

### 9.4. Bằng chứng điều tra

Thu thập:

- Event ID, event type, actor và thời điểm nhận.
- Repository, branch, commit và workflow version.
- Parent run ID, child run ID và correlation ID.
- Số job, matrix size, concurrency và retry count.
- Runner ID, thời gian chạy và tài nguyên sử dụng.
- API request ID, response code và thông tin throttling.
- Artifact digest, kích thước và retention state.
- Quyết định rate limit, deduplication, cancellation và circuit breaker.
- Thay đổi cấu hình hoặc policy gần thời điểm bắt đầu sự cố.

Không ghi token, secret hoặc nội dung dữ liệu nhạy cảm vào hồ sơ sự cố. Dùng ID hoặc fingerprint phù hợp để liên kết credential mà không tiết lộ giá trị.

## 10. Những sai lầm thường gặp

**Chỉ giới hạn số runner mà không giới hạn số job.** Hàng đợi vẫn có thể phình to, làm tăng độ trễ và tiêu thụ quota. Cần giới hạn cả tốc độ tạo job và số job chờ.

**Chỉ dùng timeout.** Timeout không ngăn fan-out, retry storm hoặc hàng nghìn job ngắn. Cần kết hợp timeout với concurrency, rate limit, deduplication và quota.

**Dựa vào tên bot để chặn vòng lặp.** Tên có thể không phản ánh danh tính thật và nhiều automation có thể dùng chung principal. Kiểm tra actor đã xác thực, event origin và quan hệ giữa các lần chạy.

**Retry mọi lỗi.** Retry lỗi xác thực hoặc policy chỉ tăng tải. Phân loại lỗi và đặt ngân sách xuyên suốt chuỗi gọi.

**Dùng queue không giới hạn.** Queue chỉ trì hoãn lúc thất bại và có thể làm tăng thời gian chờ vô hạn. Đặt giới hạn, thời gian hết hạn và chính sách ưu tiên.

**Hủy mọi job cũ khi có job mới.** Một số thao tác phát hành hoặc triển khai không an toàn để hủy giữa chừng. Phân loại thao tác theo khả năng hủy và có cơ chế khôi phục.

**Dùng cache không có quota.** Cache key thay đổi liên tục có thể làm dung lượng tăng nhanh và tạo thêm tải khi tải dữ liệu. Giới hạn kích thước, số key và retention.

**Xóa log để giảm chi phí mà không xét yêu cầu audit.** Có thể mất bằng chứng quan trọng. Tách dữ liệu tạm khỏi log và bằng chứng cần lưu.

**Scale runner tự động không giới hạn.** Tự động mở rộng có thể biến một vòng lặp thành chi phí lớn. Đặt trần instance, ngân sách và cơ chế dừng mở rộng.

## 11. Danh sách tự kiểm tra

Trước khi đưa workflow vào vận hành, hãy xác nhận:

- [ ] Đã lập danh mục runner, quota, API, storage và dịch vụ phụ thuộc.
- [ ] Đã xác định mục tiêu thời gian chờ, thời gian hoàn tất và năng lực xử lý.
- [ ] Đã liệt kê mọi nguồn trigger và principal có thể tạo sự kiện.
- [ ] Đã vẽ đồ thị event và workflow để phát hiện chuỗi gọi vòng.
- [ ] Trigger được giới hạn theo event type, branch, actor và ngữ cảnh cần thiết.
- [ ] Matrix, fan-out, số job con và concurrency có giới hạn.
- [ ] Job và workflow có timeout; cancellation dọn process và tài nguyên.
- [ ] Retry có phân loại lỗi, giới hạn số lần, backoff và jitter.
- [ ] Webhook và thao tác không idempotent có khóa chống xử lý lặp.
- [ ] Có rate limit, backpressure và queue có giới hạn.
- [ ] Runner pool có quota, fairness và năng lực dự phòng cho công việc quan trọng.
- [ ] Artifact, cache và log có quota cùng retention phù hợp.
- [ ] Có metric theo actor, repository, workflow, queue, retry và chi phí.
- [ ] Đã thử vòng kích hoạt và webhook trùng trong sandbox.
- [ ] Đã kiểm tra việc hủy job, dọn runner và khôi phục sau sự cố.
- [ ] Có runbook để dừng nguồn kích hoạt, giảm tải và khôi phục theo từng bước.
- [ ] Bằng chứng audit đủ liên kết event, caller, workflow, job và tài nguyên bị tiêu thụ.

## Kết luận

Lạm dụng tài nguyên và vòng kích hoạt có thể làm gián đoạn pipeline ngay cả khi mã nguồn và artifact vẫn được bảo vệ. Mô hình đe dọa cần theo dõi cả nguồn sự kiện, chuỗi workflow, quyền tạo job và tài nguyên mà mỗi lần chạy tiêu thụ. Giới hạn concurrency, fan-out, thời gian, retry, dung lượng và tốc độ gọi dịch vụ giúp kiểm soát tải; idempotency, deduplication, event origin và giới hạn độ sâu giúp ngăn vòng lặp; metric và audit giúp phát hiện cũng như khôi phục có căn cứ. Khi các giới hạn được kiểm chứng trong môi trường an toàn và gắn với mục tiêu sẵn sàng, pipeline có thể tiếp tục phục vụ công việc quan trọng ngay cả khi một nguồn kích hoạt hoặc dịch vụ phụ thuộc gặp sự cố.

