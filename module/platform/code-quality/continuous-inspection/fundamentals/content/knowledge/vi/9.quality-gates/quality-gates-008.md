# Chờ kết quả xử lý cuối cùng trước khi kết luận cổng

Trong quy trình continuous inspection, quality gate thường phụ thuộc vào kết quả từ nhiều bước xử lý: kiểm tra mã, chạy test, thu thập coverage, phân tích duplication và complexity, quét bảo mật, tổng hợp finding rồi mới đánh giá các điều kiện của gate. Những bước này có thể chạy bất đồng bộ và hoàn thành ở các thời điểm khác nhau.

Vì vậy, trạng thái chưa có kết quả hoặc đang xử lý không thể được xem là đạt hay không đạt. Hệ thống chỉ nên kết luận quality gate sau khi đã nhận đủ kết quả cuối cùng cần thiết, xác minh chúng thuộc đúng commit hoặc phiên bản pull request (PR), rồi đánh giá toàn bộ điều kiện. Nếu kết luận quá sớm, CI có thể cho merge khi phân tích chưa hoàn tất, hoặc chặn nhầm PR vì một tác vụ vẫn đang chạy.

Bài học này giải thích cách quản lý trạng thái xử lý, nhận biết kết quả cuối, đồng bộ với CI/PR và xử lý timeout, retry, kết quả lỗi thời hoặc thiếu dữ liệu để quyết định quality gate có căn cứ.

## 1. Vì sao phải chờ kết quả cuối cùng?

Một lần phân tích chất lượng không nhất thiết trả về kết quả ngay khi CI gửi yêu cầu. Hệ thống có thể cần xếp hàng, tải dependency, biên dịch mã, chạy test, phân tích tĩnh, quét bảo mật và tổng hợp báo cáo. Một số công cụ trả về mã tác vụ ngay lập tức, sau đó cập nhật trạng thái khi xử lý xong.

Ví dụ, pipeline có thể thực hiện:

1. CI gửi yêu cầu phân tích cho commit.
2. Dịch vụ nhận yêu cầu và tạo analysis ID.
3. Worker lấy tác vụ từ queue.
4. Các bộ phân tích chạy song song.
5. Kết quả từng bộ phận được lưu.
6. Dịch vụ tổng hợp dữ liệu và đánh giá quality gate.
7. Kết quả cuối cùng được gửi về CI hoặc PR.

Ở bước 2, hệ thống chỉ biết yêu cầu đã được tiếp nhận. Nó chưa biết test có thành công, có finding nghiêm trọng hay coverage có đạt mục tiêu hay không.

Nếu pipeline coi việc nhận analysis ID là thành công của gate, điều kiện kiểm soát chất lượng đã bị bỏ qua. Nếu pipeline coi trạng thái đang chạy là thất bại, PR có thể bị chặn dù tất cả kiểm tra cuối cùng đều đạt.

Cần tách biệt ba khái niệm:

- **Trạng thái xử lý:** tác vụ đang ở bước nào, đã hoàn thành hay gặp lỗi.
- **Kết quả phân tích:** dữ liệu test, metric và finding được tạo ra.
- **Kết luận quality gate:** các điều kiện chất lượng có đạt trên bộ kết quả hợp lệ hay không.

Chỉ khi quá trình xử lý kết thúc hợp lệ và kết quả cần thiết đã sẵn sàng, hệ thống mới có thể đưa ra kết luận gate đáng tin cậy.

## 2. Phân biệt trạng thái xử lý và trạng thái quality gate

Trạng thái xử lý cho biết công việc phân tích đã đi đến đâu. Trạng thái gate cho biết chất lượng thay đổi có đáp ứng chính sách hay không. Hai trạng thái liên quan nhưng không đồng nghĩa.

### 2.1. Các trạng thái xử lý thường gặp

Tên trạng thái phụ thuộc vào nền tảng, nhưng một mô hình phổ biến gồm:

| Trạng thái | Ý nghĩa | Có thể kết luận gate? |
|---|---|---|
| CREATED hoặc QUEUED | Yêu cầu đã tạo và đang chờ worker | Chưa |
| PENDING | Đang chờ điều kiện hoặc tài nguyên để bắt đầu | Chưa |
| RUNNING hoặc IN_PROGRESS | Đang thực hiện phân tích | Chưa |
| FINALIZING hoặc AGGREGATING | Đang tổng hợp kết quả và tính gate | Chưa |
| COMPLETED | Tác vụ xử lý đã hoàn tất | Có thể, sau khi xác minh kết quả gate |
| FAILED | Tác vụ không thể hoàn tất bình thường | Không có kết luận đạt hợp lệ |
| CANCELLED | Tác vụ bị hủy | Không có kết luận đạt hợp lệ |
| TIMED_OUT | Không hoàn thành trong thời gian cho phép | Chưa có kết luận đạt hợp lệ |

Một số hệ thống dùng trạng thái SUCCESS hoặc FINISHED thay cho COMPLETED. Cần đọc hợp đồng API của công cụ đang tích hợp và ánh xạ các trạng thái về mô hình nội bộ thống nhất.

### 2.2. Trạng thái quality gate

Sau khi có kết quả phân tích, gate có thể có các trạng thái:

- **PASSED:** tất cả điều kiện bắt buộc được đáp ứng.
- **FAILED:** ít nhất một điều kiện bắt buộc không đạt.
- **WARN:** có điều kiện cảnh báo nhưng chính sách không chặn.
- **NOT_EVALUATED:** chưa đủ dữ liệu hoặc chưa thực hiện đánh giá.
- **ERROR:** không thể đưa ra kết luận do lỗi hệ thống hoặc dữ liệu không hợp lệ.

Không nên đồng nhất COMPLETED với PASSED. Một tác vụ có thể hoàn thành thành công nhưng gate vẫn FAILED vì phát hiện vulnerability nghiêm trọng hoặc coverage không đạt mục tiêu.

Ngược lại, một tác vụ RUNNING chưa thể có kết luận gate cuối cùng, dù các bước đã chạy xong trước đó đều đang xanh.

### 2.3. Hai trục trạng thái độc lập

| Trạng thái xử lý | Trạng thái gate | Cách diễn giải |
|---|---|---|
| RUNNING | NOT_EVALUATED | Đang phân tích, chờ kết quả |
| COMPLETED | PASSED | Phân tích xong và đạt điều kiện |
| COMPLETED | FAILED | Phân tích xong nhưng có điều kiện không đạt |
| COMPLETED | WARN | Phân tích xong, có cảnh báo theo chính sách |
| FAILED | ERROR hoặc NOT_EVALUATED | Không có kết quả hoàn chỉnh để kết luận |
| TIMED_OUT | ERROR hoặc NOT_EVALUATED | Hết thời gian chờ; cần xử lý theo chính sách |
| COMPLETED | ERROR | Tác vụ hoàn tất một phần nhưng không thể đánh giá hợp lệ |

Mô hình này tránh việc một trạng thái duy nhất phải diễn đạt cả tiến trình xử lý và kết quả chất lượng.

## 3. Xác định thế nào là kết quả cuối cùng

Kết quả cuối cùng phải đáp ứng cả điều kiện về trạng thái, tính đầy đủ và tính liên quan.

### 3.1. Tác vụ đã vào trạng thái kết thúc

Trước tiên, trạng thái xử lý phải thuộc nhóm terminal state được công cụ quy định, chẳng hạn COMPLETED, FAILED hoặc CANCELLED. Trạng thái QUEUED, PENDING, RUNNING và FINALIZING đều chưa phải kết thúc.

Không nên chỉ kiểm tra một chuỗi tên trạng thái mà bỏ qua hợp đồng của API. Có hệ thống đánh dấu FINISHED ngay khi worker dừng nhưng vẫn cần một bước xử lý kết quả phía server. Khi đó, phải chờ tín hiệu tổng hợp hoặc gate status riêng.

### 3.2. Tất cả phép kiểm tra bắt buộc đã có kết quả

Một tác vụ có thể hoàn thành phần lớn nhưng thiếu một nguồn dữ liệu bắt buộc. Ví dụ:

- Static analysis đã hoàn tất nhưng test report chưa được tải lên.
- Test đã chạy nhưng coverage artifact bị thiếu.
- Dependency scan chưa trả về kết quả.
- Một worker phân tích module con thất bại.
- Báo cáo được tạo nhưng chưa được gắn với commit cần kiểm tra.

Cần có danh sách check bắt buộc và trạng thái của từng check. Không được tự suy ra PASS cho check bị thiếu.

Ví dụ:

~~~json
{
  "analysisId": "analysis-7842",
  "commitSha": "8a4f2c1",
  "checks": {
    "unitTests": "COMPLETED",
    "coverage": "COMPLETED",
    "staticAnalysis": "COMPLETED",
    "dependencyScan": "RUNNING",
    "duplication": "COMPLETED"
  },
  "gateStatus": "NOT_EVALUATED"
}
~~~

Dù bốn kiểm tra đã hoàn tất, dependency scan vẫn đang chạy nên gate chưa đủ dữ liệu để kết luận.

### 3.3. Kết quả phải thuộc đúng revision

Kết quả cuối cùng cần gắn với đúng commit SHA, PR head SHA hoặc revision mà CI đang đánh giá. Đây là điều kiện quan trọng khi PR được cập nhật trong lúc phân tích.

Ví dụ:

1. CI bắt đầu phân tích commit A.
2. Lập trình viên push commit B lên cùng PR.
3. Phân tích A hoàn thành sau khi B đã trở thành head mới.
4. Hệ thống nhận kết quả A.

Kết quả A có thể hợp lệ cho commit A, nhưng không được dùng để kết luận gate của commit B. Hệ thống phải so sánh revision trước khi cập nhật trạng thái check của PR.

Nên lưu tối thiểu:

- Repository và project ID.
- PR number hoặc change request ID.
- Commit SHA được phân tích.
- Analysis ID.
- Profile revision và phiên bản analyzer.
- Thời điểm bắt đầu và hoàn tất.
- Trạng thái từng check.
- Gate status và lý do.

### 3.4. Kết quả phải được tổng hợp và lưu bền vững

Trạng thái cuối cần được ghi vào nơi có thể truy xuất lại. Nếu webhook báo PASSED nhưng dịch vụ chưa lưu kết quả, một lần retry hoặc sự cố mạng có thể khiến CI không biết gate đã kết thúc.

Nên có một bản ghi kết quả cuối chứa:

- Analysis ID và revision.
- Processing status.
- Gate status.
- Các điều kiện đạt và không đạt.
- Các check bị thiếu hoặc lỗi.
- Thời điểm kết luận.
- Phiên bản policy đã áp dụng.

Khi nhận thông báo hoàn tất, CI có thể gọi API đọc kết quả cuối cùng để xác minh. Không nên chỉ tin payload webhook nếu hợp đồng yêu cầu xác minh lại hoặc chữ ký webhook không hợp lệ.

## 4. Luồng xử lý bất đồng bộ trong CI và pull request

Một quy trình phổ biến sử dụng submit, theo dõi tiến trình và lấy kết quả cuối. Có hai cách đồng bộ chính: polling và callback/webhook.

### 4.1. Luồng tổng thể

~~~mermaid
flowchart TD
    A[CI nhận commit hoặc PR] --> B[Gửi yêu cầu phân tích]
    B --> C[Nhận analysis ID]
    C --> D[Theo dõi trạng thái xử lý]
    D --> E{Đã kết thúc?}
    E -- Chưa --> F[Chờ hoặc nhận callback]
    F --> D
    E -- Có --> G{Xử lý hoàn tất hợp lệ?}
    G -- Không --> H[Đánh dấu check lỗi hoặc chưa kết luận]
    G -- Có --> I[Đọc kết quả gate cuối]
    I --> J{Revision có khớp?}
    J -- Không --> K[Bỏ qua kết quả cũ và phân tích revision mới]
    J -- Có --> L{Gate PASSED?}
    L -- Có --> M[Đánh dấu CI check thành công]
    L -- Không --> N[Đánh dấu CI check thất bại hoặc cảnh báo]
~~~

Trong luồng này, việc nhận analysis ID chỉ là xác nhận yêu cầu đã được tiếp nhận. CI cần chờ kết quả cuối hoặc nhận một sự kiện hoàn tất có thể xác minh.

### 4.2. Cách polling

Polling là cách CI định kỳ gọi API trạng thái theo analysis ID cho đến khi tác vụ kết thúc.

Ví dụ luồng:

1. Gửi yêu cầu phân tích.
2. Nhận analysis ID.
3. Gọi endpoint trạng thái.
4. Nếu còn QUEUED hoặc RUNNING, chờ một khoảng thời gian rồi gọi lại.
5. Nếu COMPLETED, lấy gate result và kiểm tra revision.
6. Nếu FAILED, CANCELLED hoặc TIMED_OUT, xử lý theo chính sách lỗi.

Ưu điểm của polling là dễ triển khai, không cần endpoint callback có thể truy cập từ dịch vụ phân tích. Nhược điểm là tạo request lặp lại và có thể tăng độ trễ phát hiện hoàn tất.

Cần tránh polling liên tục với khoảng cách quá ngắn. Nên dùng backoff tăng dần, giới hạn số lần gọi và thêm jitter nếu có nhiều pipeline cùng chạy.

Ví dụ mã giả:

~~~typescript
type ProcessingStatus =
  | "QUEUED"
  | "RUNNING"
  | "FINALIZING"
  | "COMPLETED"
  | "FAILED"
  | "CANCELLED";

type GateStatus =
  | "NOT_EVALUATED"
  | "PASSED"
  | "FAILED"
  | "WARN"
  | "ERROR";

type AnalysisResult = {
  analysisId: string;
  commitSha: string;
  processingStatus: ProcessingStatus;
  gateStatus: GateStatus;
};

async function waitForFinalResult(
  analysisId: string,
  expectedCommitSha: string,
  deadline: number
): Promise<AnalysisResult> {
  let delayMs = 1000;

  while (Date.now() < deadline) {
    const result = await getAnalysisStatus(analysisId);

    if (result.commitSha !== expectedCommitSha) {
      throw new Error("ANALYSIS_REVISION_MISMATCH");
    }

    if (
      result.processingStatus === "FAILED" ||
      result.processingStatus === "CANCELLED"
    ) {
      throw new Error("ANALYSIS_DID_NOT_COMPLETE");
    }

    if (result.processingStatus === "COMPLETED") {
      if (result.gateStatus === "NOT_EVALUATED") {
        throw new Error("FINAL_GATE_RESULT_MISSING");
      }

      return result;
    }

    await sleepWithJitter(delayMs);
    delayMs = Math.min(delayMs * 2, 15000);
  }

  throw new Error("ANALYSIS_TIMEOUT");
}
~~~

Đây là mã giả minh họa; hàm truy xuất, sleep và cách tính deadline phải được triển khai theo runtime của pipeline. Nếu hệ thống trả trạng thái COMPLETED trước khi gate được tổng hợp, API cần có trạng thái FINALIZING hoặc một endpoint riêng để CI tiếp tục chờ.

### 4.3. Cách callback hoặc webhook

Với callback, dịch vụ phân tích gửi thông báo đến CI khi trạng thái thay đổi hoặc khi có kết quả cuối.

Ưu điểm:

- Không cần CI gọi API liên tục.
- Có thể phản hồi nhanh khi tác vụ hoàn tất.
- Phù hợp với queue và worker chạy lâu.

Cần bảo đảm:

- Xác minh chữ ký hoặc cơ chế xác thực của webhook.
- Kiểm tra event ID để chống xử lý trùng.
- Kiểm tra analysis ID và commit SHA.
- Xử lý sự kiện đến sai thứ tự.
- Đọc lại kết quả cuối từ API khi cần xác minh.
- Có cơ chế dự phòng nếu callback bị mất.

Webhook không đảm bảo chỉ gửi một lần. Một sự kiện có thể được gửi lại do timeout hoặc lỗi mạng. Handler cần idempotent: xử lý lại cùng event không được tạo ra nhiều kết luận hoặc ghi đè kết quả mới bằng kết quả cũ.

### 4.4. Kết hợp webhook và polling dự phòng

Một kiến trúc bền vững có thể dùng webhook làm tín hiệu chính, còn polling là cơ chế dự phòng. Khi callback đến, CI xác minh analysis ID, revision và trạng thái. Nếu không nhận được callback trong thời gian hợp lý, CI hỏi API trạng thái.

Không nên để hai cơ chế cùng cập nhật kết quả mà không có kiểm soát phiên bản. Mọi cập nhật cần gắn với analysis ID và revision, đồng thời chỉ chấp nhận trạng thái hợp lệ theo state machine.

## 5. State machine và chuyển trạng thái hợp lệ

State machine giúp xác định trạng thái nào có thể chuyển sang trạng thái nào, tránh các chuyển đổi tùy tiện do callback trùng hoặc dữ liệu đến sai thứ tự.

### 5.1. Mô hình chuyển trạng thái

~~~mermaid
stateDiagram-v2
    [*] --> QUEUED
    QUEUED --> RUNNING
    QUEUED --> CANCELLED
    RUNNING --> FINALIZING
    RUNNING --> FAILED
    RUNNING --> CANCELLED
    FINALIZING --> COMPLETED
    FINALIZING --> FAILED
    COMPLETED --> [*]
    FAILED --> [*]
    CANCELLED --> [*]
~~~

Tên và số trạng thái có thể thay đổi theo nền tảng. Điều quan trọng là chỉ cho phép chuyển đổi được định nghĩa. Ví dụ, một callback RUNNING đến muộn không được đưa tác vụ đã COMPLETED quay ngược lại RUNNING.

### 5.2. Trạng thái cuối là bất biến

Khi tác vụ đã kết thúc, trạng thái cuối nên được coi là bất biến đối với cùng analysis ID. Nếu cần chạy lại phân tích, hãy tạo analysis ID mới thay vì đổi một kết quả COMPLETED thành RUNNING.

Các nguyên tắc:

- Không cho phép chuyển từ COMPLETED về RUNNING.
- Không cho phép callback cũ ghi đè gate result mới.
- Không coi FAILED là PASSED chỉ vì một retry HTTP thành công.
- Retry xử lý phải có ID mới hoặc attempt ID riêng.
- Lưu lịch sử attempt để có thể điều tra.

Nếu một hệ thống hỗ trợ resume cùng tác vụ, cần định nghĩa rõ trạng thái nào có thể tiếp tục và trạng thái nào đã đóng vĩnh viễn. Hành vi này phải nằm trong hợp đồng API, không nên được suy ra từ tên trạng thái.

### 5.3. Processing attempt và analysis identity

Có thể tách analysis ID khỏi attempt ID:

- **Analysis ID:** đại diện cho một lần phân tích logic trên một revision.
- **Attempt ID:** đại diện cho một lần thực thi cụ thể, chẳng hạn lần retry sau khi worker bị lỗi.
- **Event ID:** định danh sự kiện trạng thái hoặc callback.
- **Commit SHA:** xác định chính xác mã nguồn được phân tích.

Cách tách này giúp retry không tạo ra nhiều kết quả cuối mâu thuẫn cho cùng một tác vụ.

## 6. Kết quả một phần và các check chưa hoàn tất

Không phải tất cả công cụ đều trả về một kết quả tổng hợp duy nhất. Một số pipeline có nhiều check độc lập, chạy song song và gửi kết quả từng phần.

Ví dụ:

| Check | Trạng thái | Kết quả |
|---|---|---|
| Unit tests | COMPLETED | PASS |
| Coverage | COMPLETED | 82% |
| Static analysis | COMPLETED | 2 finding mức thấp |
| Dependency scan | RUNNING | Chưa có |
| Duplication | COMPLETED | 3.1% |
| Complexity | COMPLETED | Không vượt ngưỡng |

Dù các check đã hoàn tất đều đạt, dependency scan vẫn chưa kết thúc. Nếu dependency scan là bắt buộc, gate phải ở trạng thái NOT_EVALUATED hoặc PENDING.

### 6.1. Phân biệt check bắt buộc và check tùy chọn

Mỗi pipeline cần khai báo rõ:

- Check bắt buộc để đánh giá gate.
- Check chỉ cung cấp thông tin.
- Check được phép bỏ qua theo chính sách.
- Check có thể bị loại khỏi phạm vi vì ngôn ngữ hoặc module không áp dụng.

Không nên coi một check bị thiếu là thành công. Nếu check không áp dụng, hệ thống cần ghi rõ NOT_APPLICABLE kèm lý do. Nếu check được phép bỏ qua, cần có chính sách và người chịu trách nhiệm.

### 6.2. Tổng hợp kết quả

Một bộ tổng hợp có thể đánh giá:

1. Tất cả check bắt buộc đã ở trạng thái kết thúc hợp lệ chưa?
2. Có check nào FAILED hoặc không có báo cáo không?
3. Kết quả có cùng commit SHA và cùng analysis ID không?
4. Các báo cáo có được tạo bằng profile/policy revision được yêu cầu không?
5. Các điều kiện gate có đủ dữ liệu để đánh giá không?

Chỉ khi câu trả lời đáp ứng chính sách, hệ thống mới chuyển gate sang PASSED hoặc FAILED.

Nếu một check bắt buộc lỗi kỹ thuật, kết quả thường nên là ERROR hoặc NOT_EVALUATED thay vì FAILED do chất lượng mã. Điều này phân biệt lỗi của mã với lỗi của hạ tầng phân tích.

## 7. Timeout, retry và xử lý sự cố

Một tác vụ phân tích có thể bị treo, queue quá tải, worker mất kết nối hoặc dịch vụ không gửi callback. Hệ thống cần giới hạn thời gian chờ và quy định hành vi khi không có kết quả.

### 7.1. Timeout

Timeout là giới hạn thời gian CI chờ một tác vụ hoặc toàn bộ quy trình. Có thể có nhiều cấp:

- **Request timeout:** thời gian chờ API nhận yêu cầu.
- **Queue timeout:** thời gian tác vụ chờ worker.
- **Processing timeout:** thời gian cho phép analyzer chạy.
- **Aggregation timeout:** thời gian chờ tổng hợp kết quả.
- **Pipeline deadline:** tổng thời gian CI cho phép trước khi dừng.

Không nên dùng một timeout duy nhất cho mọi repository nếu thời gian phân tích phụ thuộc kích thước và ngôn ngữ. Có thể dùng mức cơ sở cộng với giới hạn tối đa theo loại dự án, nhưng phải có ngưỡng để tác vụ không chờ vô hạn.

Khi timeout, cần ghi rõ bước nào hết thời gian. CI có thể đánh dấu check là ERROR hoặc TIMED_OUT, hiển thị analysis ID và cung cấp cách xem log hoặc chạy lại.

### 7.2. Retry

Retry phù hợp với lỗi tạm thời như HTTP 503, kết nối bị ngắt hoặc worker chưa sẵn sàng. Không nên retry vô hạn hoặc retry mọi lỗi.

Nên phân loại:

- **Lỗi tạm thời:** có thể retry với backoff và giới hạn.
- **Lỗi đầu vào:** cấu hình sai, commit không hợp lệ hoặc profile không tồn tại; cần sửa cấu hình.
- **Lỗi phân tích:** analyzer crash hoặc không hỗ trợ cấu trúc mã; cần xem log và có thể tạo attempt mới.
- **Lỗi chính sách:** gate FAILED vì finding; retry cùng đầu vào không làm thay đổi kết quả chất lượng.
- **Lỗi xác thực/quyền:** cần sửa credential hoặc quyền truy cập, không nên retry liên tục.

Mỗi retry cần idempotency key hoặc attempt ID để tránh tạo tác vụ trùng và trừ tài nguyên nhiều lần.

### 7.3. Hết thời gian chờ không phải là PASS

Khi pipeline đạt deadline mà chưa có kết quả cuối, không được suy ra gate đạt. Tùy chính sách, hệ thống có thể:

- Giữ check ở trạng thái pending trong giới hạn của nền tảng CI.
- Đánh dấu check ERROR/TIMED_OUT và yêu cầu chạy lại.
- Chặn merge với các thay đổi thuộc phạm vi rủi ro cao.
- Cho phép ngoại lệ có thời hạn nếu có quy trình phê duyệt rõ ràng.

Với kiểm tra bảo mật bắt buộc, việc thiếu kết quả thường không đủ căn cứ để cho qua. Với một phép đo thông tin không bắt buộc, nhóm có thể cho pipeline tiếp tục nhưng phải ghi rõ check bị bỏ qua. Chính sách cần phân biệt mức rủi ro và không biến lỗi hạ tầng thành một kết quả chất lượng đạt.

## 8. Bảo vệ khỏi kết quả lỗi thời hoặc không đúng phạm vi

Kết quả phân tích chỉ có ý nghĩa khi gắn với đúng mã nguồn và cấu hình.

### 8.1. Commit mới xuất hiện khi tác vụ cũ đang chạy

Một PR có thể được cập nhật nhiều lần. Nếu hệ thống nhận kết quả của commit cũ sau commit mới, phải tránh cập nhật trạng thái check của head hiện tại bằng dữ liệu cũ.

Cách xử lý:

1. Lưu commit SHA trong yêu cầu phân tích.
2. Khi nhận kết quả, đọc head SHA hiện tại của PR.
3. So sánh hai giá trị.
4. Nếu không khớp, lưu kết quả cũ vào lịch sử nhưng không dùng làm gate cho head mới.
5. Bắt đầu hoặc chờ phân tích tương ứng với revision mới.

### 8.2. Profile hoặc policy thay đổi trong lúc chạy

Nếu quality profile hoặc gate policy thay đổi khi tác vụ đang xử lý, kết quả cần ghi rõ revision đã được sử dụng. Không nên đánh giá báo cáo bằng policy mới nhưng lại giả định nó được tạo từ profile mới.

Có hai cách thường gặp:

- **Snapshot policy:** tác vụ dùng profile và gate policy đã chốt tại thời điểm bắt đầu.
- **Re-evaluation:** giữ nguyên finding nhưng tính lại gate bằng policy revision mới, nếu hệ thống hỗ trợ và dữ liệu đủ đầy đủ.

Dù chọn cách nào, báo cáo cần lưu revision để có thể giải thích kết luận.

### 8.3. Không trộn kết quả từ nhiều analysis

Nếu test report đến từ commit A nhưng static analysis đến từ commit B, bộ tổng hợp không nên ghép chúng thành một kết quả duy nhất. Mọi check cần được liên kết với cùng revision hoặc có cơ chế chứng minh tính tương thích.

Tương tự, không ghép kết quả từ profile khác nhau nếu chính sách yêu cầu một profile cụ thể. Nếu có nhiều profile cho các module, mỗi kết quả phải ghi rõ phạm vi và revision trước khi tổng hợp.

## 9. Tích hợp kết quả cuối với trạng thái PR và CI

CI thường cần một check status có thể cập nhật nhiều lần:

- Ban đầu: PENDING hoặc IN_PROGRESS.
- Khi xử lý: RUNNING.
- Khi có kết luận: SUCCESS hoặc FAILURE theo gate.
- Khi lỗi kỹ thuật: ERROR hoặc trạng thái failure tương ứng của nền tảng CI.

Tên trạng thái khác nhau giữa Git provider và CI server. Điều quan trọng là mapping phải rõ ràng.

### 9.1. Mapping gợi ý

| Processing status | Gate status | Trạng thái check CI gợi ý |
|---|---|---|
| QUEUED/RUNNING/FINALIZING | NOT_EVALUATED | PENDING |
| COMPLETED | PASSED | SUCCESS |
| COMPLETED | FAILED | FAILURE |
| COMPLETED | WARN | SUCCESS hoặc WARNING tùy branch protection policy |
| FAILED | ERROR | ERROR/FAILURE |
| CANCELLED | NOT_EVALUATED | CANCELLED hoặc FAILURE theo chính sách |
| TIMED_OUT | ERROR | ERROR/FAILURE |

Không nên tự động map WARN thành SUCCESS nếu branch protection yêu cầu kiểm tra warning. Cũng không nên map processing FAILED thành quality gate FAILED vì nguyên nhân có thể là lỗi hạ tầng. Có thể dùng trạng thái check thất bại để chặn merge, nhưng thông điệp phải nêu rõ đây là lỗi xử lý và chưa có kết luận chất lượng.

### 9.2. Nội dung phản hồi cho người phát triển

Khi chưa có kết quả cuối, giao diện PR nên nói rõ:

- Phân tích đã được tiếp nhận hay đang xếp hàng.
- Check nào còn đang chạy.
- Analysis ID hoặc liên kết xem tiến trình.
- Thời gian bắt đầu và thời gian chờ hiện tại.
- Hành động cần làm nếu vượt timeout.

Khi đã có kết quả cuối, thông báo nên nêu:

- Gate PASSED, FAILED, WARN hoặc ERROR.
- Commit SHA được đánh giá.
- Điều kiện nào đạt hoặc không đạt.
- Finding cần xử lý và vị trí tương ứng.
- Check nào lỗi hoặc không áp dụng.
- Hướng chạy lại nếu cần.

Thông báo rõ ràng giúp người phát triển phân biệt việc chờ phân tích với việc mã không đạt tiêu chí.

## 10. Ví dụ: CI chờ kết quả quality gate

Giả sử CI gửi phân tích cho commit hiện tại. Dịch vụ trả về analysis ID và trạng thái QUEUED. Một quy trình an toàn có thể thực hiện:

**Bước 1 — Tạo tác vụ và lưu định danh.**

~~~json
{
  "analysisId": "analysis-7842",
  "commitSha": "8a4f2c1",
  "processingStatus": "QUEUED",
  "gateStatus": "NOT_EVALUATED"
}
~~~

CI lưu analysis ID, repository, PR và commit SHA để tiếp tục theo dõi.

**Bước 2 — Chờ kết quả xử lý.**

CI nhận các cập nhật QUEUED, RUNNING và FINALIZING. Trong thời gian đó, check PR ở trạng thái PENDING. CI không đánh dấu thành công chỉ vì yêu cầu đã được nhận.

**Bước 3 — Kiểm tra kết quả cuối.**

Dịch vụ trả:

~~~json
{
  "analysisId": "analysis-7842",
  "commitSha": "8a4f2c1",
  "processingStatus": "COMPLETED",
  "gateStatus": "FAILED",
  "conditions": [
    {
      "key": "new_critical_findings",
      "status": "FAILED",
      "actual": 1,
      "expected": 0
    },
    {
      "key": "new_code_coverage",
      "status": "PASSED",
      "actual": 86,
      "expected": 80
    }
  ]
}
~~~

Tác vụ đã hoàn tất, nhưng gate FAILED vì có một finding nghiêm trọng mới. CI phải đánh dấu check thất bại và hiển thị điều kiện không đạt.

**Bước 4 — Xác minh revision.**

Trước khi cập nhật PR, CI so sánh commit SHA trong kết quả với head SHA hiện tại. Nếu PR đã có commit mới, kết quả này chỉ được lưu vào lịch sử của commit cũ.

**Bước 5 — Cập nhật trạng thái check.**

Nếu revision khớp, CI cập nhật check thành FAILURE với liên kết đến báo cáo. Khi lập trình viên sửa và push commit mới, pipeline tạo analysis ID mới và bắt đầu chu kỳ mới.

## 11. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách cải thiện |
|---|---|---|
| Xem HTTP 202 hoặc analysis ID là gate PASS | Bỏ qua các bước phân tích chưa chạy | Xem phản hồi đó là tiếp nhận yêu cầu và tiếp tục chờ |
| Xem RUNNING là FAILED | Chặn PR trong lúc tác vụ bình thường đang xử lý | Dùng PENDING/IN_PROGRESS cho trạng thái chưa kết thúc |
| Xem COMPLETED luôn là PASSED | Tác vụ hoàn tất nhưng finding vẫn có thể làm gate thất bại | Đọc gate status riêng |
| Thiếu một check nhưng vẫn tính gate | Có thể cho qua khi kiểm tra bắt buộc chưa chạy | Khai báo required checks và xử lý missing result |
| Polling quá thường xuyên | Tăng tải API và làm chậm hệ thống | Backoff, jitter và giới hạn deadline |
| Retry mọi lỗi | Tạo tác vụ trùng và tiêu tốn tài nguyên | Phân loại lỗi và dùng idempotency |
| Chấp nhận webhook không xác thực | Có thể bị giả mạo trạng thái hoàn tất | Xác minh chữ ký, event ID và nguồn gửi |
| Callback đến sai thứ tự ghi đè trạng thái | Tác vụ hoàn tất có thể bị đưa về RUNNING | Dùng state machine và kiểm tra transition |
| Kết quả cũ cập nhật PR mới | Gate không phản ánh đúng commit hiện tại | So sánh commit SHA trước khi cập nhật |
| Timeout được coi là đạt | Không có bằng chứng nhưng vẫn cho merge | Chuyển sang ERROR/TIMED_OUT và áp dụng chính sách rõ |
| Trộn kết quả của nhiều revision | Báo cáo tổng hợp không nhất quán | Ràng buộc mọi check với analysis ID và revision |

## 12. Checklist trước khi kết luận quality gate

- [ ] Yêu cầu phân tích đã có analysis ID hoặc định danh tương đương.
- [ ] Trạng thái xử lý đã ở trạng thái kết thúc theo hợp đồng API.
- [ ] Tất cả check bắt buộc đã có kết quả hợp lệ.
- [ ] Check không áp dụng được ghi rõ NOT_APPLICABLE và có lý do.
- [ ] Không có check bắt buộc bị thiếu, đang chạy hoặc thất bại kỹ thuật.
- [ ] Kết quả thuộc đúng repository, PR và commit SHA hiện tại.
- [ ] Profile revision và gate policy revision được ghi nhận.
- [ ] Processing status và gate status được lưu tách biệt.
- [ ] Gate status được đọc từ kết quả cuối đã tổng hợp.
- [ ] Webhook được xác thực và xử lý idempotent nếu dùng callback.
- [ ] Polling có backoff, jitter và deadline nếu dùng truy vấn định kỳ.
- [ ] Retry được phân loại và không tạo tác vụ trùng.
- [ ] Timeout không được chuyển thành PASS.
- [ ] Callback cũ không thể ghi đè kết quả mới.
- [ ] PR hiển thị rõ check đang chờ, kết quả cuối và lý do thất bại.
- [ ] Lịch sử kết quả đủ để truy vết và điều tra khi có sự cố.

Quality gate chỉ có ý nghĩa khi kết luận được tạo từ kết quả phân tích cuối cùng, đầy đủ và gắn với đúng revision. Bằng cách tách trạng thái xử lý khỏi trạng thái gate, theo dõi các check bắt buộc, xác minh commit SHA, quản lý timeout/retry và xử lý callback an toàn, nhóm có thể tránh kết luận sớm hoặc sử dụng kết quả lỗi thời. CI khi đó phản ánh chính xác việc thay đổi đã được kiểm tra xong và có đáp ứng chính sách chất lượng hay chưa.

