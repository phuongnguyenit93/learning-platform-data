# Chỉ chuyển bước khi bằng chứng bắt buộc đã được tạo

Trong module **CODE_QUALITY_CONTINUOUS_INSPECTION_FUNDAMENTALS**, nhóm tích hợp đánh giá chất lượng mã vào commit, pull request (PR) và CI bằng rule, quality profile, quality gate cùng các chỉ số coverage, duplication và complexity. Một pipeline inspection đáng tin cậy phải chứng minh được mỗi kết luận bằng dữ liệu của đúng lần chạy. Vì vậy, pipeline cần chuyển bước theo bằng chứng đã tạo và xác minh, không chỉ dựa vào việc một lệnh hoặc job trả về mã thoát thành công.

Ví dụ, job test có thể kết thúc thành công nhưng không tạo coverage report. Scanner có thể gửi yêu cầu phân tích thành công nhưng máy chủ vẫn đang xử lý. Một file báo cáo có thể tồn tại nhưng rỗng, sai định dạng hoặc thuộc commit trước. Nếu pipeline vẫn chuyển sang đánh giá quality gate, kết quả có thể là Passed dù điều kiện quan trọng chưa từng được kiểm tra.

Thiết kế theo bằng chứng yêu cầu mỗi bước xác định rõ đầu vào, đầu ra, điều kiện hợp lệ và trạng thái khi thiếu dữ liệu. Artifact phải gắn với project, branch, commit và phạm vi đo. Bước tiếp theo chỉ được thực hiện khi các bằng chứng bắt buộc đã có, được xác minh và đạt trạng thái cần thiết. Bài học này trình bày cách thiết kế chuỗi bước, quản lý artifact, đồng bộ phân tích bất đồng bộ, xử lý lỗi và đưa kết quả vào quyết định PR một cách có thể truy vết.

## 1. Bằng chứng là gì trong pipeline inspection?

Bằng chứng là dữ liệu hoặc kết quả có thể kiểm tra, cho thấy một điều kiện đã được thực hiện và kết luận được tạo ra trên đúng phạm vi. Bằng chứng không chỉ là dòng log nói rằng một lệnh đã chạy. Nó cần đủ thông tin để người khác xác minh kết quả, nguồn dữ liệu và mối liên hệ với revision đang đánh giá.

Một số bằng chứng thường gặp:

- Build artifact chứng minh mã đã được biên dịch hoặc đóng gói thành công.
- Test result chứng minh bộ test đã chạy và ghi nhận kết quả.
- Coverage report chứng minh công cụ đo đã thu thập dữ liệu thực thi.
- Static analysis report chứng minh scanner đã phân tích source scope và tạo kết quả.
- Dependency hoặc security scan report ghi nhận kết quả kiểm tra thành phần phụ thuộc, secret hoặc cấu hình.
- Analysis task status chứng minh máy chủ phân tích đã xử lý xong dữ liệu được gửi.
- Quality gate result chứng minh các điều kiện đã được đánh giá trên metric của lần phân tích tương ứng.
- PR check status gắn kết luận cuối cùng với commit hoặc head revision cụ thể.

Một bằng chứng tốt cần trả lời được ít nhất các câu hỏi: dữ liệu đến từ đâu, thuộc revision nào, phạm vi nào, được tạo bởi công cụ và phiên bản nào, trạng thái hoàn tất ra sao, và bước nào đã sử dụng nó.

### 1.1. Log không thay thế artifact

Log hữu ích để điều tra cách một job thực thi, nhưng thường không phải bằng chứng đủ cấu trúc cho bước tiếp theo.

Ví dụ, log có dòng “Tests passed” không cho biết:

- Có bao nhiêu test được phát hiện và chạy?
- Có test nào bị skip hoặc exclude không?
- Kết quả có được xuất thành file máy có thể đọc không?
- Coverage report có được tạo không?
- Report thuộc commit nào?
- Có test suite bắt buộc nào chưa chạy?

Tương tự, dòng “Analysis submitted” chỉ chứng minh scanner đã gửi dữ liệu hoặc tạo task. Nó không nhất thiết chứng minh phân tích phía server đã hoàn tất.

Pipeline nên dùng exit code để xác định trạng thái thực thi của lệnh, dùng artifact và metadata để xác định bằng chứng đầu ra, rồi dùng trạng thái phân tích để xác nhận kết quả cuối cùng.

### 1.2. Phân biệt thực thi, bằng chứng và quyết định

Ba lớp thông tin cần được tách:

| Lớp | Câu hỏi | Ví dụ |
|---|---|---|
| Execution | Job hoặc lệnh có chạy và kết thúc đúng không? | Test command exit code 0 |
| Evidence | Đầu ra bắt buộc có tồn tại, hợp lệ và đúng revision không? | Test report và coverage report được tạo từ commit hiện tại |
| Decision | Kết quả có đáp ứng chính sách không? | Quality gate Passed hoặc Failed |

Một job có thể thực thi thành công nhưng không tạo bằng chứng cần thiết. Bằng chứng có thể hợp lệ nhưng kết quả không đạt ngưỡng. Quyết định chỉ nên được đưa ra sau khi xác minh được cả thực thi và bằng chứng.

## 2. Nguyên tắc thiết kế pipeline theo bằng chứng

### 2.1. Mỗi bước phải có hợp đồng đầu vào và đầu ra

Trước khi thêm một job vào pipeline, hãy xác định:

- Nó cần những artifact hoặc metadata nào?
- Nó tạo ra bằng chứng gì?
- Điều kiện nào cho biết đầu ra hợp lệ?
- Bước nào sẽ tiêu thụ đầu ra?
- Nếu đầu ra thiếu hoặc không hợp lệ thì pipeline chuyển sang trạng thái nào?
- Artifact được giữ lại bao lâu và ai có thể truy cập?

Ví dụ, bước test có thể yêu cầu source checkout đúng commit, dependency đã cài đặt và test configuration hợp lệ. Đầu ra gồm test report, coverage report và metadata revision. Bước scanner tiếp theo cần nhận đúng report và source cùng revision.

### 2.2. Bằng chứng phải gắn với đúng revision

Một pipeline chỉ đáng tin cậy khi mọi kết quả được liên kết với cùng một phiên bản mã hoặc một quan hệ revision được xác định rõ.

Các thông tin nên gắn cùng artifact:

- Project hoặc repository key.
- Branch hoặc pull request identifier.
- Commit SHA.
- Base hoặc target revision khi đánh giá PR.
- Build ID hoặc pipeline run ID.
- Analysis ID hoặc task ID nếu có.
- Thời điểm bắt đầu và hoàn tất.
- Công cụ và phiên bản công cụ.
- Phạm vi source, test và exclusions.

Nếu coverage report thuộc commit A nhưng scanner phân tích commit B, việc nhập report có thể tạo kết quả sai hoặc bị nền tảng từ chối. Không nên chỉ dựa vào tên file hoặc đường dẫn để giả định hai artifact cùng revision.

### 2.3. Bước sau phải tiêu thụ bằng chứng đã xác minh

Không chuyển sang quality gate chỉ vì bước scanner trả về thành công. Trước đó cần xác minh:

1. Scanner đã phân tích đúng project và revision.
2. Task phân tích đã hoàn tất.
3. Kết quả metric đã được công bố.
4. Coverage hoặc các report bắt buộc đã được nhập.
5. Phạm vi và trạng thái dữ liệu đáp ứng chính sách.
6. Quality gate result thuộc đúng analysis vừa hoàn tất.

Nếu một trong các điều kiện bắt buộc chưa có, pipeline phải giữ trạng thái chờ, báo lỗi dữ liệu hoặc yêu cầu chạy lại theo chính sách.

### 2.4. Không biến thiếu bằng chứng thành kết quả tốt

Thiếu test report không có nghĩa là không có test thất bại. Thiếu coverage report không có nghĩa coverage bằng 0% hoặc đã đạt ngưỡng. Scanner không chạy không có nghĩa là không có issue. Metric N/A cũng khác metric measured bằng 0.

Pipeline phải giữ riêng các trạng thái:

- **Measured:** phép đo hoàn tất và có giá trị.
- **Missing:** bằng chứng chưa được tạo hoặc không thể truy cập.
- **Invalid:** artifact tồn tại nhưng sai định dạng, không nhất quán hoặc không dùng được.
- **Pending:** bước xử lý chưa hoàn tất.
- **Not applicable:** metric không có ý nghĩa với phạm vi đã xác minh.
- **Failed:** thực thi hoặc điều kiện kiểm soát thất bại.

Không nên tự động chuyển Missing hoặc Invalid thành Passed.

## 3. Chuỗi bằng chứng trong một pipeline inspection

Một pipeline thường gồm nhiều bước có quan hệ phụ thuộc. Có thể tổ chức thành các giai đoạn:

1. Nhận diện revision và phạm vi.
2. Build và chuẩn bị môi trường.
3. Chạy test và tạo báo cáo.
4. Kiểm tra tính hợp lệ của artifact.
5. Chạy scanner và nhập dữ liệu.
6. Chờ phân tích hoàn tất.
7. Đọc metric và quality gate.
8. Công bố trạng thái cho PR hoặc nhánh.
9. Lưu bằng chứng để truy vết.

~~~mermaid
flowchart TD
    A["Commit / Pull Request"] --> B["Resolve project, branch, commit và baseline"]
    B --> C["Checkout source và chuẩn bị dependency"]
    C --> D["Build"]
    D --> E["Run tests"]
    E --> F["Test report và coverage report"]
    F --> G["Validate artifact và revision"]
    G --> H["Static analysis / security scan"]
    H --> I["Submit analysis task"]
    I --> J["Wait for analysis completion"]
    J --> K["Validate metrics và analysis identity"]
    K --> L["Evaluate Quality Gate"]
    L --> M["Publish PR status"]
    M --> N["Archive evidence và metadata"]
~~~

Sơ đồ thể hiện luồng phụ thuộc cơ bản. Một số scanner có thể chạy song song với test hoặc security scan, miễn là bước tổng hợp cuối cùng đợi đủ các bằng chứng bắt buộc. Không nên ép mọi job chạy tuần tự nếu chúng độc lập; điều quan trọng là bước tiêu thụ phải chờ đầy đủ đầu ra.

### 3.1. Xác định revision và baseline trước khi chạy

Ngay đầu pipeline, cần ghi nhận:

- Commit đang build.
- Nhánh nguồn và nhánh đích của PR.
- Merge base hoặc baseline mà công cụ sử dụng.
- Project key.
- PR identifier.
- Các thư mục source và test.
- Cấu hình exclusions và quality profile.

Thông tin này cần được truyền xuyên suốt các job. Nếu mỗi job tự suy luận branch hoặc commit, kết quả có thể không đồng nhất.

### 3.2. Build phải tạo ra đầu vào rõ ràng

Build có thể tạo binary, package hoặc artifact dùng cho test và scan. Cần xác định bước sau cần source, binary, dependency graph hay build metadata.

Nếu scanner yêu cầu build context để phân tích chính xác, pipeline cần cung cấp kết quả build phù hợp. Nếu build thất bại, các bước phụ thuộc vào output đó không nên tiếp tục như thể source đã sẵn sàng.

### 3.3. Test phải tạo report có thể đọc

Một job test nên xuất ít nhất các báo cáo cần thiết theo chính sách:

- Test execution report.
- Coverage report nếu coverage là metric bắt buộc.
- Test suite metadata hoặc summary.
- Log phục vụ điều tra khi thất bại.

Chỉ lưu stdout của test runner có thể không đủ để hệ thống tổng hợp kết quả. Hãy dùng định dạng mà scanner hoặc hệ thống CI hỗ trợ và xác minh đường dẫn sau khi job kết thúc.

### 3.4. Scanner và analysis server có thể là hai bước khác nhau

Nhiều hệ thống phân tích hoạt động bất đồng bộ:

- Scanner đọc source và report.
- Scanner gửi dữ liệu lên server.
- Server tạo task hoặc analysis ID.
- Server xử lý dữ liệu trong nền.
- Server công bố metric và quality gate.

Vì vậy, bước scanner gửi dữ liệu thành công không đồng nghĩa analysis đã hoàn tất. Pipeline cần dùng task ID hoặc cơ chế chờ do nền tảng cung cấp, sau đó xác minh trạng thái cuối cùng trước khi đọc gate.

## 4. Kiểm tra artifact trước khi chuyển bước

Artifact tồn tại chưa chắc đã hợp lệ. Một bước kiểm tra artifact cần xác nhận cả sự hiện diện và nội dung tối thiểu theo hợp đồng.

### 4.1. Kiểm tra sự tồn tại

Xác nhận các file bắt buộc có ở đúng đường dẫn, không bị ghi vào thư mục tạm đã bị xóa và đã được publish thành artifact nếu job sau chạy trên máy hoặc container khác.

Các trường hợp cần phân biệt:

- File không tồn tại.
- File có tồn tại nhưng kích thước bằng 0.
- File không đọc được do quyền.
- File được tạo ở đường dẫn khác.
- Artifact chưa được tải xuống ở job tiếp theo.
- Artifact đến từ một pipeline run khác.

### 4.2. Kiểm tra định dạng và nội dung

Tùy định dạng, kiểm tra:

- XML hoặc JSON parse được.
- Báo cáo có cấu trúc và trường bắt buộc.
- Test report có test case hoặc summary hợp lệ.
- Coverage report có file/source mapping và dữ liệu đo.
- Report không chỉ chứa thông báo lỗi hoặc trạng thái rỗng.
- Metadata project, branch hoặc revision khớp với pipeline.

Một file XML hợp lệ về cú pháp vẫn có thể chứa 0 test case vì test discovery không hoạt động. Vì vậy, cần kiểm tra cả cấu trúc lẫn các điều kiện nghiệp vụ tối thiểu.

### 4.3. Kiểm tra mẫu số và phạm vi metric

Với coverage, cần biết số dòng hoặc phần tử đủ điều kiện. Nếu mẫu số bằng 0, tỷ lệ không thể tự động coi là 0% hoặc 100%. Nếu không có report, trạng thái là Missing. Nếu phạm vi không có mã thực thi, có thể là N/A theo chính sách.

Với duplication, cần biết source scope và số dòng đủ điều kiện. Với complexity, cần biết metric được tính ở cấp nào. Các con số chỉ có ý nghĩa khi phạm vi và định nghĩa được giữ ổn định.

### 4.4. Kiểm tra revision và nguồn gốc artifact

Một manifest hoặc metadata file có thể ghi lại thông tin nguồn gốc:

~~~yaml
evidence:
  pipeline_run_id: "ci-4821"
  project: "checkout-service"
  branch: "feature/refund"
  commit_sha: "a81f2c7"
  target_branch: "main"
  artifacts:
    test_report:
      path: "reports/tests.xml"
      state: "valid"
    coverage_report:
      path: "reports/coverage.xml"
      state: "valid"
  analysis:
    task_id: "analysis-913"
    state: "completed"
~~~

Đây là ví dụ khái niệm, không phải schema bắt buộc. Hệ thống thực tế có thể lưu metadata trong artifact manifest, CI variables, database hoặc API. Không nên đưa secret hoặc token vào manifest.

## 5. Điều kiện chuyển bước phải được mô tả tường minh

Một pipeline dễ hiểu khi mỗi transition có điều kiện rõ. Tránh cấu hình một bước chỉ phụ thuộc vào việc job trước có exit code 0 nếu đầu ra cần thiết có thể thiếu.

Ví dụ:

| Bước hiện tại | Bằng chứng bắt buộc | Điều kiện chuyển bước |
|---|---|---|
| Build | Build result và artifact nếu cần | Build thành công, artifact hợp lệ |
| Test | Test report | Test suite bắt buộc đã chạy, kết quả được ghi nhận |
| Coverage | Coverage report | Report tồn tại, parse được, đúng revision và scope |
| Scanner | Analysis task ID | Scanner đã gửi dữ liệu và task ID hợp lệ |
| Analysis wait | Analysis status | Server báo hoàn tất hoặc trạng thái lỗi cuối cùng |
| Metric validation | Metric và scope metadata | Metric bắt buộc có trạng thái và phạm vi hợp lệ |
| Quality Gate | Gate result | Gate được đánh giá trên analysis hiện tại |
| PR status | Kết quả tổng hợp | Đã có quyết định cuối cùng theo chính sách |

### 5.1. Điều kiện AND và OR

Một gate có thể cần nhiều bằng chứng đồng thời. Ví dụ, để đánh giá quality gate, nhóm có thể yêu cầu build thành công **và** test report hợp lệ **và** analysis hoàn tất.

Một số kiểm tra tùy chọn có thể dùng điều kiện OR, chẳng hạn có thể lấy coverage từ một trong hai test runner tương thích. Nếu dùng OR, cần bảo đảm chỉ một nguồn được chọn theo quy tắc rõ ràng và không vô tình bỏ qua một suite bắt buộc.

### 5.2. Phân biệt điều kiện bắt buộc và tùy chọn

Mỗi artifact nên được phân loại:

- **Required:** thiếu thì không thể đưa ra quyết định.
- **Optional:** thiếu không làm mất khả năng đánh giá các điều kiện khác.
- **Conditional:** bắt buộc khi một điều kiện hoặc loại project áp dụng.
- **Not applicable:** được miễn theo chính sách có lý do và phạm vi.

Ví dụ, coverage có thể bắt buộc với backend service nhưng không áp dụng cho repository chỉ chứa tài liệu. Không nên để mỗi pipeline tự bỏ qua tùy ý; cần cấu hình theo loại project hoặc quality profile có owner.

### 5.3. Không đánh giá gate trước khi dữ liệu cuối cùng sẵn sàng

Nếu analysis đang Pending, metric có thể chưa đầy đủ. Nếu quality gate API trả về dữ liệu của lần phân tích trước, pipeline cần xác minh analysis ID trước khi sử dụng.

Chỉ chuyển sang quyết định cuối cùng khi:
- Analysis status là trạng thái hoàn tất theo hợp đồng nền tảng.
- Project và revision khớp.
- Metric bắt buộc đã được công bố.
- Gate result thuộc đúng analysis ID.
- Không có lỗi nhập report hoặc lỗi xử lý đang mở.

## 6. Quản lý trạng thái: Passed, Failed, Pending, Missing và Error

Pipeline cần có mô hình trạng thái rõ ràng để người đọc phân biệt lỗi mã nguồn với lỗi dữ liệu và lỗi hạ tầng.

| Trạng thái | Ý nghĩa | Hành động tiếp theo |
|---|---|---|
| Passed | Bằng chứng đầy đủ, điều kiện được đánh giá và đạt | Cho phép chuyển bước theo chính sách |
| Failed | Bằng chứng hợp lệ nhưng điều kiện không đạt, hoặc job bắt buộc thất bại | Hiển thị nguyên nhân và yêu cầu sửa |
| Pending | Công việc bất đồng bộ chưa hoàn tất | Chờ hoặc tiếp tục polling theo giới hạn |
| Missing | Artifact hoặc metric bắt buộc chưa được tạo hoặc không truy cập được | Điều tra bước tạo, publish hoặc truyền artifact |
| Invalid | Artifact có nhưng sai định dạng, sai revision hoặc không đủ dữ liệu | Sửa nguồn dữ liệu và chạy lại |
| Error | Hạ tầng, scanner hoặc server gặp lỗi khiến không thể đánh giá | Retry có kiểm soát hoặc chuyển điều tra |
| Not applicable | Điều kiện không áp dụng theo chính sách đã xác minh | Ghi lý do và tiếp tục theo quy tắc |

### 6.1. Failed khác Missing

Nếu coverage report hợp lệ cho thấy coverage là 45% trong khi gate yêu cầu 80%, đó là Failed. Nếu coverage report không tồn tại, đó là Missing. Hai trường hợp cần hành động khác nhau: một trường hợp cần bổ sung test; trường hợp kia cần khôi phục việc tạo hoặc nhập report.

### 6.2. Error khác Failed

Scanner không kết nối được server là Error. Scanner hoàn tất và phát hiện một vulnerability vi phạm gate là Failed. Không nên báo một lỗi hạ tầng như lỗi chất lượng mã.

### 6.3. Pending không phải Passed

Một analysis đang xử lý không được xem là Passed. Pipeline cần chờ trạng thái cuối cùng hoặc hết thời gian chờ và chuyển sang Error/Pending theo chính sách. Không nên dùng gate result cũ để thay thế kết quả chưa có.

### 6.4. Not applicable cần được xác minh

N/A chỉ hợp lệ khi metric thực sự không áp dụng cho scope. Nếu report thiếu hoặc scanner lỗi, không được gán N/A để đi tiếp. Cần có metadata hoặc chính sách xác nhận lý do không áp dụng.

## 7. Đồng bộ với phân tích bất đồng bộ

Một số nền tảng nhận dữ liệu nhanh nhưng xử lý phân tích ở server mất thêm thời gian. Pipeline cần có cơ chế chờ có giới hạn và nhận diện đúng task.

Một quy trình tổng quát:

1. Gửi dữ liệu phân tích.
2. Nhận analysis task ID.
3. Lưu task ID cùng pipeline run, project và commit.
4. Truy vấn trạng thái task theo API hoặc cơ chế callback được nền tảng hỗ trợ.
5. Nếu Pending, chờ một khoảng thời gian có giới hạn rồi kiểm tra lại.
6. Nếu Completed, đọc metric và gate của đúng task.
7. Nếu Failed hoặc Error, ghi rõ nguyên nhân và kết thúc theo chính sách.
8. Nếu vượt timeout, báo trạng thái chưa có kết quả cuối cùng, không dùng dữ liệu cũ.

### 7.1. Polling cần có giới hạn

Không nên polling vô hạn hoặc gọi API liên tục. Cần định nghĩa:

- Timeout tối đa.
- Khoảng chờ giữa các lần kiểm tra.
- Số lần thử hoặc backoff.
- Cách xử lý rate limit.
- Điều kiện dừng khi task thất bại.
- Nơi lưu task ID để có thể tiếp tục điều tra.

Tên trạng thái và API khác nhau giữa nền tảng. Hãy dùng cơ chế được công cụ cung cấp thay vì suy luận từ thời gian job.

### 7.2. Tránh race condition giữa artifact và analysis

Một job có thể publish report nhưng job scanner chạy trước khi artifact sẵn sàng. Hoặc scanner gửi task trước khi report coverage được import. Để tránh race condition:

- Khai báo dependency giữa job.
- Publish artifact trước khi job tiêu thụ bắt đầu.
- Xác minh file sau khi tải về.
- Không dùng đường dẫn workspace cục bộ nếu job sau chạy trên runner khác.
- Dùng analysis ID để xác định đúng kết quả.
- Không đọc gate status trước khi analysis hoàn tất.

### 7.3. Retry không được làm lẫn các lần phân tích

Nếu một job retry, có thể tạo pipeline run hoặc analysis ID mới. Không nên kết hợp report từ lần đầu với scanner result từ lần retry nếu không chứng minh chúng thuộc cùng commit và cùng scope.

Mỗi lần thử nên có định danh rõ. Khi retry một bước, cần xác định artifact nào được tái sử dụng an toàn và artifact nào phải tạo lại.

## 8. Thiết kế artifact và metadata có thể truy vết

Artifact nên có tên và cấu trúc ổn định, nhưng tên file không phải định danh duy nhất. Metadata phải giúp liên kết artifact với pipeline run và revision.

Một cách tổ chức minh họa:

~~~text
artifacts/
  build/
    build-manifest.json
  tests/
    junit.xml
    test-summary.json
  coverage/
    coverage.xml
    coverage-summary.json
  security/
    sast-report.json
    dependency-report.json
  analysis/
    analysis-task.json
    quality-gate.json
  evidence/
    manifest.json
~~~

### 8.1. Evidence manifest

Manifest có thể liệt kê:

- Artifact bắt buộc và tùy chọn.
- Đường dẫn và checksum.
- Kích thước hoặc thời điểm tạo.
- Project, commit và pipeline run.
- Công cụ tạo artifact và phiên bản.
- Trạng thái xác thực.
- Analysis ID nếu liên quan.

Checksum giúp phát hiện artifact bị thay đổi sau khi tạo. Không cần lưu mọi trường trong một file nếu CI platform đã cung cấp metadata đáng tin cậy; quan trọng là có thể truy xuất và đối chiếu.

### 8.2. Artifact giữa các job và runner

Trong CI nhiều job hoặc nhiều runner, filesystem cục bộ thường không được chia sẻ. Job tạo report cần publish artifact; job tiêu thụ phải tải đúng artifact theo run hoặc dependency.

Cần tránh:
- Đọc file từ workspace không tồn tại trên runner khác.
- Tải artifact mới nhất của branch thay vì artifact của pipeline hiện tại.
- Dùng wildcard có thể chọn nhầm nhiều report cũ.
- Ghi đè artifact của retry hoặc job khác.
- Truyền dữ liệu qua biến môi trường vượt giới hạn kích thước.

### 8.3. Bảo vệ nội dung nhạy cảm

Security report, log và artifact có thể chứa đường dẫn nội bộ, tên package, snippet mã hoặc dữ liệu nhạy cảm. Cần kiểm soát quyền truy cập, retention và việc chia sẻ artifact. Không đưa token, password hoặc secret vào manifest hay log.

## 9. Chạy song song mà vẫn giữ đúng thứ tự bằng chứng

Pipeline không nhất thiết phải tuần tự hoàn toàn. Các bước độc lập có thể chạy song song để giảm thời gian phản hồi.

Ví dụ, sau khi source và dependency sẵn sàng:
- Unit test có thể chạy song song với lint.
- Dependency scan có thể chạy song song với static analysis nếu không phụ thuộc output của nhau.
- Coverage import chỉ chạy sau khi coverage report được tạo.
- Quality gate tổng hợp chỉ chạy sau khi mọi analysis bắt buộc hoàn tất.

~~~mermaid
flowchart TD
    A["Checkout đúng commit"] --> B["Build"]
    B --> C["Unit tests"]
    B --> D["Lint / format check"]
    B --> E["SAST"]
    B --> F["Dependency scan"]
    C --> G["Test report"]
    C --> H["Coverage report"]
    D --> I["Lint evidence"]
    E --> J["Security evidence"]
    F --> K["Dependency evidence"]
    G --> L["Validate required evidence"]
    H --> L
    I --> L
    J --> L
    K --> L
    L --> M["Analysis completion"]
    M --> N["Quality Gate"]
    N --> O["PR decision"]
~~~

Điều kiện là bước tổng hợp phải biết đầy đủ những job nào bắt buộc. Nếu một job tùy chọn thất bại, chính sách cần nói rõ có thể tiếp tục hay không. Nếu một job bảo mật bắt buộc chưa có kết quả, không nên coi pipeline hoàn tất chỉ vì các job khác Passed.

### 9.1. Dependency graph thay cho thứ tự giả định

Khai báo dependency rõ ràng giúp hệ thống biết job nào cần đợi job nào. Chỉ dùng thứ tự khai báo trong file pipeline có thể không bảo đảm job sau đã nhận được artifact hoặc dữ liệu từ job trước.

### 9.2. Tổng hợp trạng thái theo điều kiện

Một bước tổng hợp nên đọc trạng thái từng bằng chứng và áp dụng chính sách:

- Tất cả required evidence hợp lệ và gate Passed → tổng thể Passed.
- Required evidence hợp lệ nhưng gate Failed → tổng thể Failed.
- Required evidence đang Pending → tổng thể Pending.
- Required evidence Missing hoặc Invalid → tổng thể không thể Passed; báo Missing/Invalid.
- Một job tùy chọn không có kết quả → xử lý theo chính sách optional đã định nghĩa.
- N/A chỉ được chấp nhận khi có lý do và điều kiện áp dụng hợp lệ.

Không nên dùng phép OR đơn giản giữa các job để tạo trạng thái tổng thể. Một job Passed không thể bù cho một kiểm soát bắt buộc chưa chạy.

## 10. Quality Gate là bước quyết định cuối, không phải bước thu thập dữ liệu

Quality gate đánh giá các điều kiện chất lượng trên kết quả phân tích. Nó cần được thực hiện sau khi metric đã được tạo và xác minh.

Các điều kiện có thể gồm:

- Không có issue mới ở mức nghiêm trọng đã quy định.
- Coverage của New Code đạt ngưỡng.
- Duplication trên New Code không vượt giới hạn.
- Complexity của các đơn vị mã mới không vượt rule đã cấu hình.
- Không có vulnerability hoặc secret exposure mới chưa được xử lý.
- Dữ liệu bắt buộc phải có và analysis phải hoàn tất.

### 10.1. Gate cần biết trạng thái dữ liệu

Một điều kiện coverage tối thiểu 80% cần phân biệt:

| Dữ liệu | Kết quả điều kiện |
|---|---|
| Measured 86% | Đạt |
| Measured 65% | Không đạt |
| Measured 0% với mẫu số hợp lệ | Không đạt |
| Missing | Chưa thể đánh giá |
| Invalid | Chưa thể đánh giá |
| Pending | Chờ kết quả |
| N/A có xác minh | Áp dụng chính sách N/A |

Gate không nên tự diễn giải Missing thành 0 hoặc Passed. Cần có chính sách riêng về việc chờ, fail-closed hoặc bỏ qua có điều kiện.

### 10.2. Phân biệt quality gate với pipeline infrastructure status

Có thể có hai kết quả riêng:

- **Pipeline execution status:** build, test, scanner và bước tích hợp có chạy thành công không?
- **Quality decision:** mã có đáp ứng chính sách chất lượng không?

Một pipeline có thể chạy hoàn toàn thành công nhưng quality gate Failed vì phát hiện vấn đề. Ngược lại, quality gate chưa thể đánh giá vì scanner hoặc server lỗi dù source code không có bằng chứng vi phạm.

Dashboard và PR nên hiển thị riêng hai loại kết quả để developer biết cần sửa mã hay điều tra hạ tầng.

### 10.3. Ví dụ logic đánh giá

~~~text
if required_evidence_missing:
    result = MISSING
else if required_evidence_invalid:
    result = INVALID
else if analysis_pending:
    result = PENDING
else if analysis_failed:
    result = ERROR
else if quality_gate_failed:
    result = FAILED
else:
    result = PASSED
~~~

Đây là thứ tự ưu tiên minh họa. Hệ thống thực tế cần xác định rõ thứ tự khi có nhiều lỗi đồng thời, chẳng hạn scanner vừa lỗi vừa không tạo report. Điều quan trọng là không phát hành Passed khi bằng chứng bắt buộc chưa có.

## 11. Xử lý lỗi và retry theo nguyên nhân

Khi pipeline không thể chuyển bước, thông báo cần chỉ ra bằng chứng nào thiếu hoặc không hợp lệ và nơi cần điều tra.

### 11.1. Build thất bại

Nếu build thất bại và test phụ thuộc build output, các bước sau không được coi là đã có đầu vào. Giữ log build, commit và thông tin môi trường để tái hiện.

### 11.2. Test thất bại

Test report hợp lệ cho thấy test thất bại là bằng chứng chất lượng không đạt. Không nên xóa report hoặc bỏ qua job chỉ để pipeline tiếp tục. Nếu lỗi là flaky hoặc hạ tầng, cần phân loại và có quy trình retry riêng.

### 11.3. Test Passed nhưng report thiếu

Có thể test runner không bật export, cấu hình report sai hoặc job publish artifact không chạy. Pipeline nên báo Missing/Invalid report và chỉ retry bước tạo report sau khi xác định nguyên nhân.

### 11.4. Scanner không gửi được dữ liệu

Nếu scanner lỗi xác thực, network hoặc cấu hình project, đó là Error. Không được diễn giải là 0 issue. Lưu log và mã lỗi, sau đó retry có giới hạn nếu nguyên nhân có thể tạm thời.

### 11.5. Analysis task bị treo hoặc timeout

Nếu server chưa trả trạng thái cuối cùng, pipeline không được lấy metric cũ. Có thể chờ thêm theo timeout chính sách, rồi báo Pending/Timeout và cho phép điều tra. Không nên tạo vô hạn task mới vì có thể làm server quá tải và gây khó truy vết.

### 11.6. Artifact không khớp revision

Nếu report thuộc commit khác, đánh dấu Invalid và tạo lại trên đúng revision. Không nên đổi metadata để giả vờ report thuộc commit hiện tại.

### 11.7. Bảng điều tra nhanh

| Triệu chứng | Nguyên nhân có thể | Bằng chứng cần kiểm tra |
|---|---|---|
| Job test Passed nhưng coverage Missing | Không xuất report hoặc publish sai | Test log, file path, artifact list |
| Coverage bằng 0 bất thường | Test không chạy qua mã, scope sai hoặc report rỗng | Numerator, denominator, source mapping |
| Scanner thành công nhưng gate cũ | Chưa chờ analysis hoặc dùng sai task ID | Task ID, analysis status, commit SHA |
| PR Passed dù security scan chưa chạy | Job bị đánh dấu optional hoặc aggregate logic sai | Dependency graph, required checks |
| Metric khác giữa retry | Artifact từ run khác bị trộn | Pipeline run ID, artifact provenance |
| New Code scope quá lớn | Baseline hoặc SCM history sai | Merge base, target branch, diff |
| Quality gate không có kết quả | Server chưa hoàn tất hoặc import lỗi | Server task log, report import status |

## 12. Bảo đảm pipeline có thể tái lập và kiểm toán

Một quyết định quality gate cần có đủ dữ liệu để tái lập hoặc ít nhất giải thích lại sau này.

Lưu hoặc tham chiếu:

- Commit SHA và PR metadata.
- Pipeline run ID.
- Build/test/scan tool versions.
- Quality profile và quality gate configuration version nếu có.
- Baseline và New Code definition.
- Source scope và exclusions.
- Test report, coverage report và security reports.
- Analysis task ID và final status.
- Metric và gate result.
- Các ngoại lệ hoặc accepted risk được áp dụng.
- Thời điểm và danh tính service/account thực hiện.

Không nhất thiết phải giữ mọi artifact mãi mãi. Chính sách retention nên phù hợp với nhu cầu điều tra, audit và dung lượng. Tuy nhiên, kết quả PR quan trọng cần có thời gian lưu đủ để truy vết sau khi merge.

### 12.1. Không ghi đè bằng chứng giữa các lần chạy

Mỗi pipeline run cần có định danh riêng. Artifact nên gắn với run ID hoặc commit SHA và không bị ghi đè bởi một job chạy lại.

Nếu retry tạo artifact mới, cần ghi nhận artifact nào là kết quả cuối cùng được dùng. Điều này giúp tránh một báo cáo từ lần chạy trước bị chọn nhầm.

### 12.2. Quản lý thay đổi quality profile và gate

Nếu quality profile hoặc gate thay đổi, kết quả giữa hai lần phân tích có thể khác dù source không đổi. Nên ghi lại cấu hình hoặc phiên bản policy được áp dụng cho từng analysis.

Nếu nền tảng không hỗ trợ versioning đầy đủ, có thể lưu snapshot cấu hình hoặc liên kết tới PR thay đổi policy. Không lưu credential hoặc token trong snapshot.

### 12.3. Tái chạy và tính nhất quán

Khi tái chạy pipeline trên cùng commit, kết quả nên tương đương nếu tool version, configuration, dependencies và dữ liệu ngoài không đổi. Nếu kết quả khác, cần điều tra:

- Dependency không được khóa phiên bản.
- Scanner rule database đã cập nhật.
- Quality profile thay đổi.
- Baseline thay đổi.
- External service trả dữ liệu khác.
- Test không ổn định hoặc phụ thuộc thời gian.

Tính tái lập không phải lúc nào cũng tuyệt đối, nhưng các yếu tố có thể thay đổi cần được ghi nhận.

## 13. Ví dụ xuyên suốt: PR thêm luồng hoàn tiền

Một PR thêm luồng hoàn tiền vào checkout service. Quality policy yêu cầu build, unit test, coverage report, static analysis và security scan hoàn tất trước khi PR được phép merge.

### 13.1. Các bằng chứng cần có

| Bước | Bằng chứng | Trạng thái ví dụ |
|---|---|---|
| Checkout | Commit SHA và target branch | Valid |
| Build | Build result và binary | Passed |
| Unit test | Test report với suite bắt buộc | Passed |
| Coverage | Coverage report đúng commit | Valid, measured 84% |
| Static analysis | Analysis task ID và final status | Completed |
| Security scan | Security report đúng commit | Completed |
| Quality Gate | Gate result gắn với analysis hiện tại | Passed |

Kết quả chỉ được tổng hợp Passed sau khi mọi bằng chứng bắt buộc có trạng thái hợp lệ và quality gate đạt.

### 13.2. Trường hợp test Passed nhưng thiếu coverage report

Build và unit test đều Passed, nhưng file coverage không được tạo. Pipeline phải báo Missing coverage evidence. Developer hoặc người vận hành kiểm tra cấu hình test runner, đường dẫn report và artifact publishing.

Không thể kết luận coverage là 0%, cũng không thể cho quality gate Passed nếu coverage là điều kiện bắt buộc.

### 13.3. Trường hợp scanner submit thành công nhưng analysis Pending

Scanner gửi dữ liệu thành công và trả task ID. Server vẫn đang xử lý. Pipeline giữ trạng thái Pending và chờ theo timeout đã cấu hình. Sau khi server báo Completed, pipeline mới đọc metric và quality gate.

Nếu timeout, kết quả là chưa có quyết định cuối cùng. Không dùng gate của commit trước hoặc analysis cũ.

### 13.4. Trường hợp gate Failed với bằng chứng hợp lệ

Coverage report hợp lệ cho thấy New Code coverage là 68%, trong khi policy yêu cầu 80%. Static analysis và security scan đều hoàn tất. Đây là quality gate Failed, không phải lỗi pipeline.

PR hiển thị điều kiện coverage chưa đạt và liên kết report. Developer bổ sung test cho nhánh hoàn tiền chưa được kiểm tra, chạy lại pipeline trên commit mới và xác nhận gate.

### 13.5. Trường hợp security scan lỗi

Build, test và coverage Passed nhưng security scanner không kết nối được service. Vì security scan là required evidence, tổng thể không được Passed. Pipeline hiển thị Error cho security scan và giữ các kết quả đã có để điều tra. Sau khi khôi phục scanner, chạy lại scan trên đúng revision rồi đánh giá gate.

## 14. Thiết kế thông báo và trải nghiệm PR

Kết quả pipeline nên giúp developer hiểu điều gì đã được chứng minh, điều gì chưa có và bước tiếp theo là gì.

Một thông báo tốt nên nêu:

- Tên bước hoặc kiểm soát.
- Trạng thái.
- Project, branch và commit.
- Artifact hoặc analysis ID liên quan.
- Metric và ngưỡng nếu gate không đạt.
- Lý do Missing, Invalid, Pending hoặc Error.
- Liên kết đến log hoặc report.
- Hành động tiếp theo có thể thực hiện.

Ví dụ:

| Kiểm tra | Trạng thái | Thông báo |
|---|---|---|
| Build | Passed | Artifact build được tạo từ commit hiện tại |
| Unit tests | Passed | Test report hợp lệ, không có test bắt buộc bị bỏ qua |
| Coverage | Missing | Không tìm thấy coverage report ở artifact của run này |
| Static analysis | Pending | Analysis task đang được xử lý |
| Quality Gate | Not evaluated | Chờ coverage và analysis hoàn tất |

Tránh thông báo chung như “Quality check failed” khi nguyên nhân thực tế là thiếu report. Người dùng cần biết họ phải sửa mã, sửa pipeline hay chờ hệ thống.

### 14.1. Không tạo cảm giác Passed khi kiểm tra chưa chạy

PR status cần phân biệt:

- Required check Passed.
- Required check Failed.
- Required check Pending.
- Required check Error.
- Required check Skipped theo chính sách.
- Required check Not applicable có xác minh.

Nếu nền tảng CI cho phép bỏ qua job, hãy bảo đảm job required không thể bị skip âm thầm do điều kiện branch hoặc cấu hình workflow sai.

## 15. Các anti-pattern trong thiết kế pipeline

1. **Dựa vào exit code duy nhất:** bỏ qua việc artifact có được tạo và hợp lệ không.
2. **Dùng log làm bằng chứng:** bước sau phải phân tích chuỗi log thay vì report có cấu trúc.
3. **Không gắn artifact với commit:** report từ revision khác có thể bị sử dụng nhầm.
4. **Không chờ analysis server:** đọc gate trước khi metric cuối cùng được công bố.
5. **Dùng kết quả lần chạy trước:** tạo Passed giả cho lần chạy hiện tại.
6. **Coi Missing là 0 hoặc N/A:** che giấu lỗi tạo hoặc nhập dữ liệu.
7. **Để required job thành optional:** pipeline có thể xanh khi kiểm soát bắt buộc chưa chạy.
8. **Retry vô hạn:** gây tải, tạo nhiều analysis task và khó truy vết.
9. **Ghi đè artifact:** làm mất bằng chứng của lần chạy trước hoặc trộn dữ liệu.
10. **Chạy tất cả job tuần tự:** kéo dài feedback dù các bước độc lập có thể song song.
11. **Không kiểm tra source scope:** scanner có thể phân tích sai thư mục hoặc bỏ sót mã.
12. **Không lưu policy version:** không giải thích được vì sao cùng commit có kết quả khác.
13. **Không phân biệt gate fail với infrastructure error:** developer không biết cần sửa mã hay hạ tầng.
14. **Không kiểm soát retention và quyền truy cập:** artifact có thể bị mất hoặc lộ dữ liệu nhạy cảm.

## 16. Checklist thiết kế pipeline theo bằng chứng

Trước khi đưa pipeline inspection vào sử dụng, hãy kiểm tra:

- [ ] Mỗi bước có đầu vào, đầu ra và điều kiện chuyển tiếp rõ ràng.
- [ ] Commit SHA, branch, PR và baseline được xác định từ đầu.
- [ ] Mọi artifact gắn với project và pipeline run tương ứng.
- [ ] Build output được tạo và publish nếu bước sau cần.
- [ ] Test report được tạo và có thể parse.
- [ ] Coverage report được tạo khi metric là bắt buộc.
- [ ] Artifact được kiểm tra sự tồn tại, định dạng, nội dung và revision.
- [ ] Source scope, exclusions và New Code definition được ghi nhận.
- [ ] Scanner task ID được lưu và phân biệt giữa các lần chạy.
- [ ] Pipeline chờ analysis server hoàn tất trước khi đọc metric.
- [ ] Metric bắt buộc có trạng thái measured hoặc N/A hợp lệ.
- [ ] Missing, Invalid, Pending, Failed và Error được xử lý riêng.
- [ ] Quality gate result thuộc đúng analysis và commit.
- [ ] Required checks không bị skip âm thầm.
- [ ] Các job độc lập có thể chạy song song nhưng bước tổng hợp đợi đủ evidence.
- [ ] Retry có giới hạn và không trộn artifact giữa các run.
- [ ] PR hiển thị nguyên nhân và hành động tiếp theo.
- [ ] Artifact, log và metadata có retention cùng quyền truy cập phù hợp.
- [ ] Quality profile, gate và baseline có dấu vết phiên bản.
- [ ] Có thể điều tra lại quyết định sau khi pipeline hoàn tất.

## Kết luận

Pipeline inspection đáng tin cậy phải chuyển bước dựa trên bằng chứng đã được tạo, xác minh và gắn với đúng project, commit, branch và phạm vi. Exit code chỉ mô tả trạng thái thực thi; artifact, metadata và analysis status mới cho biết dữ liệu cần thiết có thực sự sẵn sàng hay không. Build, test, coverage, scanner và quality gate cần có hợp đồng đầu vào/đầu ra, trạng thái Missing, Invalid, Pending, Failed và Error được phân biệt, cùng cơ chế chờ và retry có giới hạn. Khi thiết kế dependency rõ ràng, cho phép các bước độc lập chạy song song, lưu provenance và công bố kết quả riêng cho pipeline lẫn quality gate, nhóm có thể đưa ra quyết định PR có thể truy vết và tránh Passed giả do thiếu dữ liệu.
