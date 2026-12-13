# Timeout, hủy lần chạy cũ và kiểm soát thực thi đồng thời

Pipeline continuous inspection thường được kích hoạt nhiều lần khi lập trình viên push commit mới, cập nhật pull request hoặc chạy lại job. Nếu mỗi lần kích hoạt đều chạy đến cuối, các lần phân tích có thể chồng lấn, tiêu tốn runner và tài nguyên scanner. Một lần chạy cũ cũng có thể hoàn tất sau lần chạy mới rồi cập nhật trạng thái pull request bằng kết quả không còn tương ứng với commit hiện tại.

Thiết kế pipeline cần kiểm soát ba vấn đề liên quan:

- **Timeout:** giới hạn thời gian chờ và thực thi để một bước bị treo không chiếm tài nguyên vô hạn.
- **Cancellation/supersession:** dừng một lần chạy không còn cần thiết, chẳng hạn run cũ của cùng pull request khi đã có commit mới.
- **Concurrency control:** quyết định những run nào được chạy song song, run nào phải xếp hàng hoặc dùng khóa để bảo vệ tài nguyên dùng chung.

Các cơ chế này phải phối hợp với nhau. Timeout không tự giải quyết race condition; hủy run không bảo đảm mọi tiến trình con đã dừng; giới hạn số job đồng thời không bảo đảm kết quả cũ không ghi đè kết quả mới. Pipeline tốt cần quản lý vòng đời run, cô lập dữ liệu và xác minh revision trước khi công bố kết quả.

## 1. Hiểu đúng các khái niệm

| Khái niệm | Ý nghĩa | Ví dụ trong continuous inspection |
| --- | --- | --- |
| Timeout | Giới hạn thời gian cho một bước, job hoặc toàn pipeline. | Dừng bước scanner nếu không trả kết quả trong ngân sách đã đặt. |
| Cancellation | Yêu cầu dừng một run đang hoạt động. | Người dùng hủy run hoặc pipeline bị thay thế bởi run mới. |
| Supersession | Run mới làm run cũ không còn là kết quả cần ưu tiên. | Commit mới được push lên cùng pull request. |
| Concurrency | Số run/job được phép thực thi cùng lúc. | Chạy test và phân tích độc lập trên nhiều runner. |
| Serialization | Xếp hàng để chỉ một run trong nhóm tài nguyên được chạy tại một thời điểm. | Hai job không cùng ghi vào một môi trường phân tích dùng chung. |
| Stale result | Kết quả thuộc revision cũ hoặc không còn đại diện cho trạng thái hiện tại. | Analysis của commit A hoàn tất sau khi pull request đã chuyển sang commit B. |
| Idempotency | Chạy lại cùng một thao tác không tạo tác động lặp ngoài ý muốn. | Upload report có khóa định danh theo project và commit. |

Timeout là giới hạn thời gian, không phải cơ chế sửa lỗi. Cancellation là yêu cầu dừng, không phải cam kết rollback mọi tác động đã xảy ra. Concurrency limit điều tiết tải, không tự bảo đảm thứ tự hoàn tất. Stale-result protection phải được thiết kế riêng ở bước công bố kết quả.

## 2. Vì sao pipeline cần kiểm soát run cũ và thực thi đồng thời?

Một pull request có thể được cập nhật liên tục. Ví dụ, commit A bắt đầu chạy test và scanner; trong lúc đó lập trình viên push commit B rồi commit C. Nếu cả ba run tiếp tục hoạt động:

- Ba runner có thể cùng build và instrument một dự án, làm tăng thời gian chờ và chi phí.
- Scanner có thể nhận nhiều report cho cùng pull request, gây khó hiểu khi hiển thị trạng thái.
- Run A có thể hoàn tất sau run C và ghi trạng thái cũ lên pull request.
- Các job có thể ghi đè file report, cache hoặc thư mục build nếu dùng chung đường dẫn.
- Một job giữ lock quá lâu có thể chặn các job mới.
- Các thao tác deploy, cập nhật quality profile hoặc thay đổi cấu hình dùng chung có thể xung đột.

Không phải run cũ nào cũng nên hủy. Một run release, nightly scan hoặc kiểm tra compliance có thể cần hoàn tất ngay cả khi có commit mới. Chính sách hủy cần xác định đúng nhóm run có thể thay thế nhau và nhóm run phải được bảo toàn.

## 3. Thiết kế timeout theo ngân sách

Không nên đặt timeout tùy ý chỉ để job kết thúc nhanh. Hãy ước lượng thời gian của từng giai đoạn dựa trên lịch sử pipeline, kích thước dự án, tải runner và thời gian phản hồi của dịch vụ ngoài.

### 3.1. Phân biệt các lớp timeout

| Lớp timeout | Phạm vi | Ví dụ |
| --- | --- | --- |
| Queue timeout | Thời gian run chờ runner hoặc tài nguyên. | Job chờ runner khả dụng quá lâu. |
| Step timeout | Một lệnh hoặc bước cụ thể. | Dependency download hoặc scanner command bị treo. |
| Job timeout | Toàn bộ các bước trong một job. | Build, test và report trong job quality. |
| Pipeline/workflow timeout | Toàn bộ chuỗi job và phụ thuộc. | Pull request check không hoàn tất trong giới hạn của nhóm. |
| External operation timeout | Lời gọi tới hệ thống bên ngoài. | Chờ scanner server xử lý analysis hoặc chờ API. |
| Lock acquisition timeout | Thời gian chờ lấy khóa tài nguyên. | Chờ môi trường integration test đang được job khác sử dụng. |

Một giới hạn tổng thể cần đủ lớn để chứa thời gian của các bước, thời gian khởi tạo runner và headroom cho việc thu thập report. Nếu job có timeout ngắn hơn một bước bắt buộc, run sẽ thất bại dù pipeline tổng thể còn thời gian.

### 3.2. Chia ngân sách theo giai đoạn

Ví dụ một pipeline quality có thể chia thành:

| Giai đoạn | Nội dung | Cách đặt giới hạn |
| --- | --- | --- |
| Checkout và chuẩn bị | Lấy đúng revision, cài tool, khôi phục cache. | Dựa trên thời gian tải repository và dependency bình thường. |
| Build | Compile source và generated code. | Theo kích thước module và biến động build. |
| Test | Unit/integration test và tạo coverage. | Dựa trên thời lượng test lịch sử, có dự phòng cho test chậm. |
| Static analysis | Scanner đọc source, bytecode và report. | Theo kích thước dự án, ngôn ngữ và thời gian scanner. |
| Wait for server | Chờ server xử lý analysis và trả quality gate. | Dùng timeout riêng cho thao tác polling. |
| Publish status | Cập nhật check/report cho đúng commit. | Ngắn, có giới hạn retry và xác minh revision. |

Ngân sách minh họa: build 8 phút, test 12 phút, scan 7 phút, chờ server 4 phút và 4 phút dự phòng. Đây chỉ là ví dụ để minh họa cách phân bổ; dự án cần dùng số liệu thực tế.

### 3.3. Đặt timeout có headroom

Nếu một job thường hoàn tất trong 10 phút, đặt timeout đúng 10 phút sẽ làm các biến động nhỏ gây thất bại giả. Hãy xem phân vị thời gian chạy, chẳng hạn p90 hoặc p95, và bổ sung khoảng dự phòng hợp lý. Theo dõi riêng queue time và execution time để biết chậm do thiếu runner hay do công việc thực sự kéo dài.

Timeout quá dài cũng có chi phí: runner bị chiếm giữ, pull request chờ lâu và run bị treo khó phát hiện. Có thể đặt cảnh báo khi thời gian vượt mức bình thường trước khi chạm timeout.

### 3.4. Timeout của thao tác bất đồng bộ

Một số scanner upload report trước rồi xử lý trên server. Lệnh upload thành công không đồng nghĩa analysis đã hoàn tất hoặc quality gate đã được tính. Pipeline cần:

1. Ghi lại analysis/task ID do scanner trả về.
2. Poll đúng task ID với khoảng nghỉ có giới hạn.
3. Dừng polling khi task hoàn tất, thất bại hoặc timeout.
4. Phân biệt lỗi kết nối, trạng thái đang xử lý và kết quả gate.
5. Không tạo analysis trùng chỉ vì thao tác chờ bị timeout.

Nếu hết thời gian chờ, ghi nhận trạng thái chưa có kết quả và cung cấp task ID để điều tra. Không tự coi timeout là gate pass.

## 4. Hủy run đúng cách

Cancellation thường bắt đầu từ một sự kiện: người dùng bấm cancel, pull request đóng, commit mới thay thế commit cũ, hoặc pipeline vượt một điều kiện dừng. Một quy trình hủy nên có các bước:

1. Đánh dấu run không còn được tiếp tục.
2. Ngừng lập lịch job mới và không khởi chạy thêm bước phụ thuộc.
3. Gửi tín hiệu dừng tới process chính và các process con.
4. Cho phép cleanup trong một khoảng thời gian giới hạn.
5. Kết thúc cưỡng bức tiến trình còn treo theo cơ chế của runner.
6. Ghi trạng thái cancelled/superseded và giải phóng tài nguyên.

### 4.1. Dừng process con

Một lệnh build hoặc test có thể tạo nhiều process con. Nếu chỉ dừng shell cha, process compiler, test runner hoặc scanner có thể tiếp tục chạy. Runner và script cần quản lý process tree hoặc process group theo khả năng nền tảng.

Trên hệ Unix-like, quy trình thường gửi SIGTERM trước, chờ cleanup rồi mới dùng SIGKILL nếu tiến trình không dừng. Trên Windows, cơ chế dừng process tree khác và phụ thuộc runner/shell. Không nên giả định cùng một lệnh signal hoạt động giống nhau trên mọi hệ điều hành.

Script nên xử lý tín hiệu hủy để:

- Ngừng tạo file hoặc artifact mới.
- Đóng file handle và kết nối.
- Dừng child process.
- Ghi log lý do kết thúc.
- Xóa thư mục tạm chỉ thuộc run hiện tại.

Cleanup phải có giới hạn thời gian. Nếu cleanup bị treo, runner vẫn cần kết thúc job theo timeout tổng.

### 4.2. Cancellation không phải rollback

Nếu run đã gửi report tới scanner server, tạo comment, cập nhật external status hoặc thay đổi môi trường dùng chung, hủy tiến trình cục bộ không tự hoàn tác các tác động đó. Cần thiết kế thao tác có khả năng kiểm tra và bù trừ:

- Gắn mỗi tác động với run ID và commit SHA.
- Dùng API cập nhật có điều kiện nếu hệ thống hỗ trợ.
- Tránh publish kết quả trước khi biết analysis đã hoàn tất.
- Có thao tác cleanup/compensation rõ ràng cho tài nguyên tạm.
- Giữ audit log để xác định tác động nào đã xảy ra trước khi hủy.

Ví dụ, run A có thể đã upload report rồi mới bị hủy. Khi đó server vẫn có thể hoàn tất analysis A. Run mới B cần được đánh dấu là revision ưu tiên; việc hủy A không bảo đảm server xóa kết quả A.

## 5. Hủy run cũ khi có commit mới

Với kiểm tra pull request, chiến lược phổ biến là “latest commit wins”: run của commit mới nhất là run có giá trị để quyết định trạng thái hiện tại. Khi commit mới xuất hiện, run cũ cùng pull request có thể bị hủy để tiết kiệm tài nguyên.

### 5.1. Chọn concurrency group đúng

Nhóm concurrency nên nhận diện các run có thể thay thế nhau, thường dựa trên pull request ID hoặc branch/workflow. Không nên dùng một nhóm chung cho mọi nhánh nếu điều đó khiến các pull request độc lập phải chờ nhau.

Ví dụ khái niệm:

~~~yaml
concurrency:
  group: quality-check-PULL_REQUEST_ID
  cancel-superseded: true
~~~

Đây là cấu hình minh họa, không phải cú pháp dùng chung cho mọi CI provider. Một số nền tảng gọi tính năng này là concurrency group, cancel-in-progress hoặc auto-cancel redundant runs. Hãy kiểm tra ngữ nghĩa cụ thể của nền tảng.

### 5.2. Khi nào không nên dùng latest-wins?

Không nên hủy tự động nếu mỗi run đại diện cho một công việc độc lập cần lưu kết quả:

- Nightly scan dùng để đo xu hướng và cần hoàn tất theo lịch.
- Release candidate cần artifact và bằng chứng kiểm thử gắn với phiên bản.
- Kiểm tra compliance hoặc audit có yêu cầu lưu đầy đủ từng lần chạy.
- Migration hoặc tác vụ thay đổi môi trường không thể bỏ dở an toàn.
- Job tổng hợp benchmark cần dữ liệu từ mọi revision trong tập thử nghiệm.

Có thể tách nhóm concurrency theo loại workflow: pull request checks dùng latest-wins; release, scheduled và audit runs có chính sách riêng.

### 5.3. Đóng pull request và xóa nhánh

Khi pull request đóng hoặc nhánh bị xóa, run còn hoạt động có thể không còn mục tiêu. Pipeline nên dừng job chưa cần thiết và tránh publish check lên đối tượng không còn tồn tại. Tuy nhiên, nếu run đang thực hiện bước cleanup hoặc thu hồi môi trường tạm, cần cho phép cleanup hoàn tất trong giới hạn.

## 6. Ngăn stale result ghi đè kết quả mới

Hủy run cũ giúp giảm công việc dư thừa nhưng không đủ để bảo đảm trạng thái đúng. Run cũ có thể hoàn tất ở server sau khi cancellation đã được gửi. Vì vậy, bước publish phải kiểm tra run có còn là run được phép cập nhật trạng thái hay không.

### 6.1. Gắn kết quả với revision

Mỗi analysis nên mang theo ít nhất:

- Project và branch/pull request.
- Commit SHA được phân tích.
- Run ID hoặc workflow execution ID.
- Analysis/task ID từ scanner.
- Thời điểm bắt đầu và kết thúc.
- Scanner/profile version và source scope.
- Trạng thái build, test, scan và quality gate.

Khi công bố kết quả, lấy head SHA hiện tại của pull request hoặc nhánh từ SCM và so sánh với SHA đã phân tích. Nếu khác nhau, đánh dấu kết quả là stale hoặc superseded và không dùng nó làm trạng thái cuối cho revision mới.

### 6.2. Dùng điều kiện ghi có kiểm soát

Nếu hệ thống nhận status/check hỗ trợ cập nhật có điều kiện, chỉ publish khi revision vẫn khớp và run ID còn hợp lệ. Có thể dùng version, generation counter hoặc fencing token để ngăn run cũ ghi sau run mới.

Logic khái niệm:

~~~text
Khi run bắt đầu:
  lưu commit_sha và run_generation

Khi analysis hoàn tất:
  đọc head_sha hiện tại
  đọc generation hiện tại của pull request

  nếu commit_sha != head_sha:
      đánh dấu run là stale
      không publish kết quả như trạng thái hiện tại

  nếu run_generation != current_generation:
      đánh dấu run đã bị thay thế
      không publish

  nếu cả hai còn khớp:
      publish check cho đúng commit
~~~

Không phải SCM hoặc scanner API nào cũng hỗ trợ compare-and-set hay fencing token. Nếu không có, có thể giảm rủi ro bằng cách publish check gắn trực tiếp với commit SHA và chỉ để required check đánh giá SHA hiện tại. Cần kiểm tra cơ chế bảo vệ nhánh của nền tảng đang dùng.

### 6.3. Phân biệt trạng thái run và trạng thái pull request

Một run cũ có thể kết thúc thành công về mặt kỹ thuật nhưng không còn là kết quả hiện tại. Báo cáo nên phân biệt:

- **Succeeded:** run hoàn tất và kết quả hợp lệ cho revision được phân tích.
- **Failed:** một bước bắt buộc thất bại.
- **Timed out:** run vượt thời hạn.
- **Cancelled:** run bị yêu cầu dừng.
- **Superseded/stale:** revision đã bị thay thế.
- **Skipped:** run không cần chạy theo điều kiện pipeline.

Không gộp cancelled, stale và failed thành cùng một trạng thái nếu hệ thống có thể biểu diễn riêng. Điều này giúp người review biết pull request cần chạy lại hay chỉ đang chờ run mới.

## 7. Chọn chiến lược thực thi đồng thời

Không phải mọi job đều nên chạy tuần tự và cũng không nên chạy song song mọi thứ. Hãy phân loại theo quan hệ phụ thuộc và tài nguyên dùng chung.

| Chiến lược | Khi dùng | Ví dụ |
| --- | --- | --- |
| Tuần tự (serial) | Job phụ thuộc kết quả trước hoặc dùng tài nguyên độc quyền. | Build trước, sau đó mới chạy scanner cần class files. |
| Song song (parallel) | Job độc lập, không ghi vào cùng tài nguyên. | Unit test module A và module B trên workspace riêng. |
| Song song có giới hạn | Có thể chạy nhiều job nhưng runner hoặc dịch vụ có giới hạn tải. | Chạy test matrix tối đa N worker. |
| Xếp hàng theo nhóm (queue) | Các run cần dùng một môi trường hoặc tài nguyên chung. | Integration test trên một database instance dùng chung. |
| Latest-wins | Run mới thay thế run cũ trong cùng phạm vi. | Push commit mới vào cùng pull request. |
| Deduplication | Nhiều trigger yêu cầu cùng một công việc trên cùng revision. | Push và webhook lặp cùng SHA không cần tạo hai analysis giống nhau. |

### 7.1. Tách job theo phụ thuộc

Ví dụ:

~~~text
Checkout
   |
   v
Build
   |
   +------------------+
   |                  |
   v                  v
Unit tests        Static checks
   |                  |
   v                  |
Coverage report ------+
          |
          v
   Full analysis
          |
          v
   Quality gate
          |
          v
   Publish result
~~~

Trong thực tế, một số static checks có thể chạy song song với build hoặc test nếu không cần artifact từ các bước đó. Scanner cần bytecode hoặc coverage report thì phải chờ các artifact tương ứng. Đừng tạo quan hệ song song chỉ vì muốn giảm thời gian; hãy xác minh đầu vào và đầu ra của từng job.

### 7.2. Giới hạn số job đồng thời

Giới hạn concurrency có thể được đặt ở nhiều cấp:

- Toàn tổ chức hoặc nhóm runner.
- Repository.
- Workflow.
- Job hoặc matrix.
- Dịch vụ scanner hoặc database.
- Môi trường integration test.

Nếu quá nhiều pull request chạy cùng lúc, có thể dùng hàng đợi hoặc giới hạn số job. Hãy theo dõi queue time để biết giới hạn có làm phản hồi chậm quá mức không. Tăng concurrency không phải lúc nào cũng tăng throughput nếu các job cùng tranh CPU, memory, I/O hoặc scanner capacity.

## 8. Khóa tài nguyên dùng chung và tránh race condition

Một số bước cần độc quyền truy cập tài nguyên:

- Một database integration test dùng chung.
- Một môi trường staging hoặc sandbox.
- Một thư mục build/output dùng chung.
- Một project key hoặc analysis slot có giới hạn của scanner.
- Một cache có thao tác cập nhật không an toàn khi nhiều writer.
- Một thao tác deploy hoặc thay đổi quality profile.

Khi đó, dùng lock hoặc queue phù hợp. Khóa cần có owner, thời hạn và cơ chế giải phóng khi run bị hủy hoặc runner mất kết nối.

### 8.1. Lock có lease và fencing

Một lock có lease tự hết hạn sau khoảng thời gian nhất định nếu owner không gia hạn. Heartbeat có thể giúp chứng minh owner còn hoạt động. Tuy nhiên, lease hết hạn không đảm bảo tiến trình cũ đã dừng; tiến trình có thể tiếp tục chạy sau khi mất kết nối.

Fencing token là số phiên bản tăng dần được cấp khi lấy lock. Hệ thống nhận thao tác chỉ chấp nhận token mới nhất, nhờ đó một owner cũ thức dậy muộn không ghi đè thao tác của owner mới. Cơ chế này cần được hỗ trợ bởi hệ thống bảo vệ tài nguyên; chỉ tạo token trong log là chưa đủ.

### 8.2. Tránh giữ lock quá lâu

Chỉ khóa đoạn cần truy cập tài nguyên độc quyền. Không giữ lock trong lúc tải dependency, chờ scanner hoặc chạy test không liên quan. Nếu một job phải chờ lâu, nên lấy lock ngay trước critical section và giải phóng ngay sau đó.

Luôn có cleanup khi job kết thúc bình thường, thất bại hoặc bị hủy. Đồng thời, lock cần có TTL/lease để tránh khóa vĩnh viễn nếu runner bị mất.

### 8.3. Không dùng một thư mục output cho nhiều run

Mỗi run nên có workspace và thư mục artifact riêng, ví dụ theo run ID và commit SHA. Nếu nhiều job ghi cùng coverage.xml hoặc thư mục build, report có thể bị trộn hoặc ghi đè.

Chỉ hợp nhất artifact ở một bước tổng hợp có kiểm soát, xác nhận tất cả artifact thuộc cùng revision và cùng cấu hình.

## 9. Cô lập artifact, cache và trạng thái phân tích

Concurrency an toàn phụ thuộc vào việc dữ liệu của các run không trộn lẫn.

### 9.1. Artifact

Artifact nên có metadata:

- Repository/project.
- Commit SHA.
- Run ID.
- Job và loại artifact.
- Tool version và cấu hình liên quan.
- Thời điểm tạo.

Không dùng tên file cố định làm định danh duy nhất nếu nhiều run có thể upload cùng lúc. Khi tải artifact, xác minh nó thuộc đúng run và revision.

### 9.2. Cache

Cache giúp giảm thời gian tải dependency và build, nhưng cache không nên trở thành nơi lưu kết quả phân tích có thể bị run khác ghi đè. Cache key cần tính tới hệ điều hành, runtime/toolchain, lockfile và những cấu hình ảnh hưởng nội dung cache.

Nếu cache hỗ trợ nhiều writer, hãy hiểu chính sách cập nhật và tính nhất quán. Có thể dùng cache read-only cho các job song song hoặc chỉ cho một bước tổng hợp cập nhật cache. Không dùng cache cũ để thay thế artifact bắt buộc của revision hiện tại.

### 9.3. Scanner task và project state

Một scanner server có thể xử lý nhiều analysis bất đồng bộ cho cùng project. Cần gắn task ID, commit SHA và branch/pull request metadata để truy vết. Nếu server chỉ giữ một trạng thái mới nhất theo project, hãy xác minh thứ tự xử lý và cách phân biệt branch analysis trước khi cho nhiều run đồng thời.

Không giả định task được upload sau cùng sẽ luôn được xử lý hoặc hiển thị sau cùng. Thời gian xử lý bất đồng bộ có thể khác nhau. Bước publish cần dựa trên revision và task identity thay vì thứ tự upload.

## 10. Retry an toàn khi có timeout hoặc lỗi tạm thời

Retry có thể hữu ích với lỗi mạng, runner tạm thời không khả dụng hoặc dịch vụ ngoài trả lỗi tạm thời. Nhưng retry không phải giải pháp cho mọi lỗi.

### 10.1. Chỉ retry lỗi có khả năng hồi phục

| Loại lỗi | Chính sách gợi ý |
| --- | --- |
| Lỗi mạng tạm thời, HTTP 5xx hoặc service unavailable | Có thể retry có giới hạn và backoff. |
| Rate limit | Tuân theo thời gian retry do dịch vụ cung cấp nếu có. |
| Runner bị mất trước khi tạo tác động | Có thể chạy lại job nếu đầu vào được tái tạo an toàn. |
| Lỗi compile hoặc test xác định | Không retry liên tục; sửa mã hoặc cấu hình. |
| Quality gate fail | Không retry như lỗi hạ tầng; cần xử lý finding hoặc điều kiện gate. |
| Cancellation do run mới thay thế | Không tự retry run cũ. |
| Timeout sau thao tác có side effect | Xác minh trạng thái thao tác trước khi retry. |

### 10.2. Dùng backoff và giới hạn lần thử

Retry nên có số lần tối đa và khoảng nghỉ tăng dần (exponential backoff), có thể thêm jitter để nhiều job không cùng retry một thời điểm. Tôn trọng Retry-After hoặc hướng dẫn từ dịch vụ khi có.

Tổng thời gian retry phải nằm trong timeout budget. Nếu mỗi lần thử có timeout dài hơn thời gian còn lại của job, pipeline sẽ vượt giới hạn hoặc bị runner dừng đột ngột.

### 10.3. Bảo đảm idempotency

Nếu thao tác upload hoặc publish có thể tạo tác động lặp, dùng idempotency key dựa trên project, commit SHA và loại operation nếu API hỗ trợ. Nếu không, kiểm tra trạng thái hiện tại trước khi gửi lại.

Ví dụ: request upload report timeout sau khi server đã nhận dữ liệu. Retry mù có thể tạo analysis trùng. Hãy truy vấn task ID hoặc trạng thái upload trước khi gửi lại.

## 11. Ví dụ pipeline khái niệm

Ví dụ dưới đây minh họa cách kết hợp timeout, concurrency, cancellation và stale-result guard. Đây không phải cấu hình dùng trực tiếp cho một CI provider cụ thể; tên trường và ngữ nghĩa cần chuyển theo nền tảng đang sử dụng.

~~~yaml
workflow:
  name: continuous-inspection

  concurrency:
    group: pr-quality-PULL_REQUEST_ID
    cancel-superseded-runs: true
    max-parallel: 1

  timeout:
    workflow-minutes: 40
    cleanup-grace-minutes: 2

  jobs:
    build:
      timeout-minutes: 10
      workspace: isolated-by-run

    tests:
      needs: [build]
      timeout-minutes: 15
      parallel-matrix:
        max-workers: 3
      artifact:
        name: coverage-RUN_ID-COMMIT_SHA

    analysis:
      needs: [build, tests]
      timeout-minutes: 8
      input-revision: COMMIT_SHA
      wait-for-server:
        timeout-minutes: 4
        poll-interval-seconds: 10

    publish:
      needs: [analysis]
      timeout-minutes: 2
      guard:
        current-pull-request-head-must-equal: COMMIT_SHA
        run-must-not-be-superseded: true
~~~

Điểm quan trọng của ví dụ:

- Run cùng pull request có thể thay thế run cũ.
- Job có timeout riêng và workflow có giới hạn tổng.
- Test matrix có giới hạn số worker.
- Workspace và artifact được cô lập theo run/revision.
- Analysis chờ server với timeout riêng.
- Publish kiểm tra commit hiện tại và trạng thái superseded.

Không phải mọi nền tảng hỗ trợ hủy run, concurrency group, matrix hoặc điều kiện publish theo cùng cách. Nếu CI provider không có tính năng phù hợp, có thể triển khai bằng script/API hoặc chuyển bước publish sang một job kiểm tra revision cuối cùng.

## 12. Quan sát và đo hiệu quả của các cơ chế

Để biết timeout và concurrency đang giúp ích hay tạo thêm vấn đề, theo dõi:

- Tổng thời gian pipeline và thời gian từng job.
- Queue time và thời gian thực thi thực tế.
- Tỷ lệ timeout theo bước.
- Số run bị cancel do superseded.
- Số run bị hủy thủ công.
- Số stale result bị phát hiện và chặn publish.
- Số lần retry và tỷ lệ thành công sau retry.
- Thời gian chờ lock và số lần lock timeout.
- Tỷ lệ job thất bại do tài nguyên quá tải.
- Số artifact bị thiếu hoặc không khớp revision.

Phân loại nguyên nhân timeout: runner thiếu tài nguyên, dependency download chậm, test bị treo, scanner xử lý lâu hay server polling quá ngắn. Chỉ tăng timeout mà không tìm nguyên nhân có thể che một lỗi treo hoặc sự suy giảm hiệu năng.

Log của mỗi run nên có run ID, commit SHA, branch/pull request, job ID, thời điểm bắt đầu/kết thúc, timeout limit, lý do cancellation và task ID ngoài hệ thống. Khi một run bị thay thế, log cần ghi run mới nào đã thay thế nó nếu thông tin này có sẵn.

## 13. Những lỗi thiết kế thường gặp

**Chỉ đặt timeout cho workflow:** một step bị treo chiếm toàn bộ thời gian và không có giới hạn rõ. Đặt timeout theo từng bước quan trọng và job.

**Đặt timeout quá sát thời gian trung bình:** biến động nhỏ làm pipeline fail ngẫu nhiên. Dùng phân vị thời gian và headroom.

**Hủy shell cha nhưng để process con tiếp tục:** compiler hoặc scanner vẫn tiêu tốn runner. Quản lý process tree và cleanup.

**Cho rằng cancellation rollback mọi tác động:** report đã upload hoặc status đã publish có thể vẫn tồn tại. Gắn operation với run ID và thiết kế compensation.

**Hủy mọi run khi có commit mới:** nightly, release hoặc audit run có thể bị mất bằng chứng. Chỉ áp dụng latest-wins cho nhóm run có thể thay thế nhau.

**Không kiểm tra revision trước khi publish:** run cũ có thể ghi trạng thái lên pull request mới. Dùng commit SHA và run generation guard.

**Cho mọi job chạy song song:** các job tranh tài nguyên hoặc ghi chung artifact. Xác định dependency, giới hạn concurrency và cô lập workspace.

**Dùng lock không có lease:** runner mất có thể để tài nguyên bị khóa mãi. Dùng TTL/lease, cleanup và fencing khi hệ thống hỗ trợ.

**Retry cả lỗi logic và quality gate:** pipeline chạy lại nhưng kết quả không thay đổi, gây tốn tài nguyên. Chỉ retry lỗi tạm thời.

**Retry thao tác không idempotent:** upload hoặc publish có thể tạo dữ liệu trùng. Kiểm tra trạng thái và dùng idempotency key.

**Dùng artifact/cache chung giữa nhiều run:** report có thể bị trộn hoặc bị ghi đè. Định danh artifact theo run và revision.

**Coi upload thành công là gate đã đạt:** scanner server có thể vẫn đang xử lý hoặc gate fail. Chờ đúng analysis task và đọc trạng thái cuối.

## 14. Checklist thiết kế timeout, cancellation và concurrency

- [ ] Có timeout riêng cho queue, step, job và workflow theo nhu cầu.
- [ ] Timeout budget dựa trên thời gian thực tế và có headroom.
- [ ] Các thao tác bất đồng bộ có task ID, polling interval và giới hạn chờ.
- [ ] Timeout được phân biệt với build/test failure và quality gate failure.
- [ ] Cancellation dừng cả process con và có cleanup giới hạn thời gian.
- [ ] Các tác động bên ngoài đã xảy ra trước cancellation có thể được truy vết.
- [ ] Chính sách latest-wins chỉ áp dụng cho run cùng phạm vi có thể thay thế nhau.
- [ ] Release, scheduled và audit runs có concurrency policy riêng.
- [ ] Mỗi run có workspace và artifact riêng theo run ID/commit SHA.
- [ ] Job song song chỉ chia sẻ dữ liệu qua artifact có định danh và bước tổng hợp rõ.
- [ ] Tài nguyên độc quyền được bảo vệ bằng queue/lock phù hợp.
- [ ] Lock có lease/TTL và cơ chế tránh owner cũ ghi sau owner mới khi cần.
- [ ] Publish kiểm tra commit SHA và trạng thái run còn hợp lệ.
- [ ] Stale result không thể trở thành trạng thái cuối của pull request mới.
- [ ] Retry chỉ áp dụng cho lỗi tạm thời, có giới hạn và backoff.
- [ ] Thao tác có side effect có idempotency hoặc bước kiểm tra trước retry.
- [ ] Log và metrics ghi nhận lý do timeout, cancellation, supersession và lock wait.

Timeout giúp giới hạn thời gian; cancellation giúp dừng công việc không còn cần thiết; concurrency control giúp điều tiết tài nguyên và bảo vệ vùng dùng chung. Khi kết hợp các cơ chế này với workspace cô lập, retry an toàn và kiểm tra revision trước khi publish, pipeline continuous inspection có thể phản hồi nhanh mà vẫn giữ kết quả đúng với commit đang được đánh giá.
