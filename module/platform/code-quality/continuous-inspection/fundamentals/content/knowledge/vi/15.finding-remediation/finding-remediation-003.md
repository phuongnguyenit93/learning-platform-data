# Tái hiện hoặc xác minh vấn đề trong ngữ cảnh mã

## 1. Vì sao cần tái hiện và xác minh finding?

Continuous inspection tự động phát hiện các dấu hiệu có thể là lỗi, code smell hoặc rủi ro bảo mật. Khi scanner tạo một finding, kết quả đó là điểm bắt đầu cho việc điều tra. Nhóm cần xác định finding có phản ánh vấn đề thực sự trong phiên bản mã đang được kiểm tra hay không, điều kiện nào làm vấn đề xuất hiện và tác động của nó đến hệ thống.

**Tái hiện (reproduce)** là thiết lập lại những điều kiện cần thiết để quan sát hành vi được mô tả trong finding. **Xác minh (verify)** là đối chiếu bằng chứng với mã, cấu hình, luồng thực thi và yêu cầu để quyết định finding có đúng trong ngữ cảnh cụ thể hay không.

Hai việc có liên quan nhưng không đồng nhất:

- Một finding có thể được xác minh bằng phân tích source và luồng dữ liệu mà không cần chạy chương trình.
- Một lỗi runtime có thể tái hiện được bằng test hoặc môi trường thử nghiệm dù scanner không báo finding.
- Một lần không tái hiện được chưa chứng minh finding là false positive.
- Một finding tái hiện được trong test không tự động cho biết mức độ ảnh hưởng trong môi trường production.

Quy trình tốt giúp nhóm tránh hai sai lầm: sửa mã dựa trên cảnh báo chưa hiểu rõ, hoặc đóng cảnh báo quá sớm chỉ vì chưa tái hiện được. Mục tiêu là tạo kết luận có bằng chứng, gắn với đúng commit và bối cảnh vận hành.

## 2. Finding cần được đọc cùng metadata

Trước khi thử tái hiện, hãy đọc toàn bộ thông tin của finding thay vì chỉ nhìn tiêu đề và severity.

| Thông tin | Ý nghĩa và câu hỏi cần kiểm tra |
|---|---|
| Finding ID | Mã tham chiếu để theo dõi cùng một phát hiện qua các lần phân tích |
| Rule ID và mô tả | Scanner đang tìm mẫu mã hoặc hành vi nào? |
| Project, branch, commit | Finding thuộc đúng repository và phiên bản đang review không? |
| File và vị trí | Dòng hoặc khối mã nào được báo? Vị trí có còn khớp source hiện tại không? |
| Data flow / trace | Scanner suy luận đường đi từ nguồn dữ liệu đến thao tác nhạy cảm như thế nào? |
| Severity | Công cụ phân loại mức nghiêm trọng ra sao? |
| Confidence | Bằng chứng phát hiện chắc chắn đến mức nào nếu scanner cung cấp trường này? |
| Profile và phiên bản scanner | Rule nào đang active, dùng phiên bản phân tích nào? |
| Baseline / new code | Finding là mới, tồn tại từ trước hay được phát hiện sau khi thay đổi rule? |
| Hướng khắc phục | Scanner gợi ý thay đổi nào và có phù hợp với kiến trúc dự án không? |

Vị trí dòng có thể thay đổi sau khi code được chỉnh sửa. Nếu finding được tạo từ commit trước, cần xem diff hoặc mở đúng commit để tránh phân tích nhầm đoạn mã hiện tại.

Cũng cần phân biệt severity, confidence và priority. Severity là phân loại của công cụ; confidence phản ánh độ tin cậy của phát hiện; priority là quyết định xử lý của nhóm sau khi xem xét exposure, khả năng kích hoạt, tác động và yêu cầu nghiệp vụ.

## 3. Xác định đúng phiên bản và phạm vi mã

Một finding chỉ có thể được xác minh đáng tin cậy khi nhóm biết chính xác nó được tạo từ đâu.

Trước tiên, ghi nhận:

- Repository và project key.
- Branch, pull request và commit SHA được phân tích.
- File, module và vị trí finding.
- Thời điểm phân tích.
- Phiên bản scanner, rule set hoặc quality profile liên quan.
- Phiên bản build tool, runtime và dependency nếu cần tái hiện.
- Cấu hình exclusions và phạm vi file đã quét.

Nếu finding xuất hiện trong PR, xác nhận scanner đã phân tích đúng commit của PR và đúng nhánh đích. Nếu branch đã rebase hoặc file đã thay đổi, finding cũ có thể không còn ánh xạ trực tiếp đến dòng hiện tại.

Không nên kết luận finding đã biến mất chỉ vì không còn thấy ở vị trí dòng cũ. Hãy tìm theo Finding ID, rule, file và đoạn logic liên quan; sau đó chạy phân tích lại trên commit mới để biết trạng thái hiện tại.

## 4. Đọc đường dẫn phát hiện và hiểu quy tắc

Với finding từ static analysis, scanner thường cung cấp rule, vị trí và đôi khi là data flow hoặc trace. Hãy đọc mô tả rule để hiểu điều kiện nào khiến công cụ tạo cảnh báo.

Một số câu hỏi hữu ích:

1. Rule đang tìm lỗi logic, cấu trúc khó bảo trì hay một điểm yếu bảo mật?
2. Điều kiện kích hoạt rule là gì?
3. Scanner đã xác định source, sink hoặc nhánh điều khiển nào?
4. Có API an toàn, validation hoặc sanitizer ở giữa đường dữ liệu không?
5. Rule có hiểu framework, wrapper hoặc helper nội bộ của dự án không?
6. Có trường hợp ngoại lệ hợp lệ nào được tài liệu rule nêu ra không?

Không nên suy luận chỉ từ tên rule. Hai rule có tên gần giống nhau có thể kiểm tra điều kiện khác nhau. Hãy đọc mô tả và ví dụ của đúng rule/version nếu thông tin có sẵn trong finding hoặc tài liệu công cụ.

## 5. Xác minh ngữ cảnh source code

### 5.1. Đọc đủ phạm vi xung quanh finding

Đừng chỉ xem một dòng được highlight. Hãy đọc:

- Hàm hoặc method chứa finding.
- Các hàm gọi vào và được gọi từ vị trí đó.
- Kiểu dữ liệu và điều kiện kiểm tra đầu vào.
- Các lớp hoặc module chịu trách nhiệm cho hành vi.
- Exception handling và nhánh lỗi.
- Cấu hình hoặc feature flag có thể thay đổi hành vi.
- Test liên quan và cách caller sử dụng kết quả.

Một dòng có thể trông nguy hiểm khi đứng riêng nhưng được bảo vệ bởi một invariant ở lớp gọi. Ngược lại, một helper có vẻ an toàn có thể được gọi với dữ liệu không tin cậy từ một endpoint khác.

### 5.2. Xác định dữ liệu có đáng tin hay không

Với các finding liên quan đến injection, path traversal hoặc xử lý dữ liệu, cần xác định nguồn dữ liệu:

- Request từ người dùng.
- File upload hoặc nội dung import.
- Message từ queue.
- Dữ liệu từ database.
- Cấu hình triển khai.
- API hoặc dịch vụ bên ngoài.
- Dữ liệu được tạo nội bộ và đã được xác thực.

Không nên gắn nhãn trusted chỉ vì dữ liệu đến từ một service nội bộ. Cần biết service đó có thể nhận dữ liệu không tin cậy từ đâu và hợp đồng xác thực ở ranh giới nào.

### 5.3. Kiểm tra validation và API an toàn

Nếu finding cho rằng dữ liệu không được kiểm tra trước khi đến sink, hãy tìm validation hoặc API bảo vệ tương ứng. Cần đánh giá validation có đúng ngữ cảnh hay không.

Ví dụ:

- SQL nên dùng parameterized query thay vì nối chuỗi đầu vào.
- HTML output cần encode theo đúng context.
- Đường dẫn file cần được chuẩn hóa và xác minh nằm trong thư mục cho phép.
- URL đích của outbound request cần được kiểm soát theo chính sách SSRF.
- Kiểm tra quyền phải dựa trên principal và resource phù hợp, không chỉ dựa vào việc người dùng đã đăng nhập.

Một bộ lọc ký tự chung không nhất thiết bảo vệ được mọi sink. Xác minh phải dựa trên API và mô hình đe dọa cụ thể.

## 6. Xác minh cấu hình và điều kiện runtime

Không phải finding nào cũng có thể kết luận chỉ từ source. Hành vi có thể phụ thuộc vào cấu hình hoặc môi trường thực thi.

Kiểm tra các yếu tố liên quan:

- Environment variables và cấu hình runtime.
- Feature flags và tham số khởi động.
- Quyền của process, service account hoặc container.
- Phiên bản runtime, framework và dependency.
- Database schema, transaction và dữ liệu đầu vào.
- Network route, proxy và quyền truy cập dịch vụ.
- Concurrency, timeout, retry và lịch thực thi.
- Cấu hình build hoặc profile khác nhau giữa CI và production.

Nếu vấn đề chỉ xuất hiện trong một cấu hình cụ thể, cần ghi rõ điều kiện đó. Không nên dùng cấu hình local mặc định để kết luận rằng production không bị ảnh hưởng.

Khi so sánh môi trường, hãy ghi lại những khác biệt có thể làm thay đổi hành vi. Một lần tái hiện trên local chỉ có ý nghĩa khi nhóm biết môi trường đó tương ứng với môi trường bị ảnh hưởng ở mức nào.

## 7. Chuẩn bị môi trường tái hiện an toàn và có thể lặp lại

Một môi trường tái hiện tốt cần kiểm soát được phiên bản mã, dữ liệu, cấu hình và phụ thuộc.

Trước khi chạy:

1. Checkout đúng commit hoặc tạo worktree/branch thử nghiệm từ commit đó.
2. Cài đúng phiên bản runtime, build tool và dependency.
3. Dùng cấu hình thử nghiệm tương ứng với điều kiện finding mô tả.
4. Chuẩn bị dữ liệu giả hoặc dữ liệu đã được làm sạch.
5. Cô lập kết nối tới dịch vụ bên ngoài nếu test có thể gây side effect.
6. Ghi lại lệnh chạy, biến môi trường cần thiết và phiên bản công cụ.
7. Xác định trước hành vi mong đợi và dấu hiệu quan sát được.

Với finding bảo mật, chỉ thực hiện kiểm tra trong môi trường được phép và có kiểm soát. Không dùng dữ liệu production nhạy cảm hoặc thực hiện thao tác phá hoại để chứng minh một cảnh báo. Có thể dùng test fixture, mock service hoặc container riêng để kiểm tra điều kiện mà không ảnh hưởng hệ thống thật.

Nếu không thể tái hiện an toàn bằng môi trường local, hãy tìm phương pháp xác minh khác như code review, unit test cô lập, staging được phê duyệt hoặc bằng chứng từ log đã loại bỏ dữ liệu nhạy cảm.

## 8. Thiết kế bước tái hiện có thể kiểm chứng

Một bước tái hiện tốt nên đủ cụ thể để người khác có thể lặp lại.

Ghi rõ:

- **Điều kiện ban đầu:** phiên bản mã, cấu hình, dữ liệu và trạng thái hệ thống.
- **Thao tác:** test, request giả lập hoặc lệnh chạy được thực hiện.
- **Kết quả mong đợi:** hành vi đúng theo yêu cầu hoặc invariant.
- **Kết quả quan sát:** điều thực tế xảy ra, gồm exception, response, log hoặc assertion.
- **Tính lặp lại:** kết quả có xuất hiện ổn định qua nhiều lần chạy không?
- **Giới hạn:** môi trường thử nghiệm khác production ở điểm nào?

Ví dụ mẫu ghi nhận:

~~~text
Finding:
  Rule: dữ liệu đầu vào có thể đi vào truy vấn động
  Commit: <commit đã phân tích>

Điều kiện:
  Dùng test database riêng
  Tạo fixture có giá trị đầu vào đặc biệt

Thao tác:
  Chạy test của repository/service liên quan

Mong đợi:
  Dữ liệu được xử lý như một giá trị, không thay đổi cấu trúc truy vấn

Quan sát:
  Ghi assertion, exception hoặc kết quả truy vấn

Kết luận:
  Confirmed / False positive / Needs investigation
~~~

Mẫu này là cấu trúc ghi chép, không phải lệnh khai thác. Với từng finding, hãy dùng test hoặc thao tác phù hợp với hành vi đang kiểm tra.

## 9. Phân biệt tái hiện lỗi và xác minh finding tĩnh

### 9.1. Finding có thể xác minh bằng phân tích tĩnh

Một số finding mô tả đường dữ liệu hoặc cấu trúc mã có thể chứng minh trực tiếp bằng source. Ví dụ, một tham số không tin cậy được nối vào truy vấn SQL mà không qua parameterized API. Reviewer có thể lần theo source và sink, kiểm tra wrapper, rồi xác minh điều kiện mà không cần chạy một payload thực tế.

### 9.2. Finding cần kiểm thử runtime

Các vấn đề phụ thuộc vào thời điểm hoặc môi trường thường cần test:

- Lỗi chỉ xuất hiện khi hai request chạy đồng thời.
- Retry có thể tạo tác dụng phụ lặp.
- Timeout hoặc xử lý exception không đúng.
- Cấu hình quyền làm một nhánh code hoạt động khác nhau.
- Dữ liệu biên khiến tính toán sai.
- Tài nguyên không được giải phóng sau một chu kỳ xử lý.

Trong trường hợp này, cần tạo test có kiểm soát, ghi rõ điều kiện và kiểm tra kết quả.

### 9.3. Kết hợp nhiều nguồn bằng chứng

Một kết luận đáng tin cậy có thể kết hợp:

- Static analysis trace.
- Unit test và integration test.
- Build log và cấu hình.
- Review kiến trúc và hợp đồng API.
- Log hoặc metrics từ staging/production đã được xử lý an toàn.
- Advisory của dependency hoặc tài liệu nhà cung cấp.
- Lịch sử thay đổi và các lần sửa trước đó.

Không phải finding nào cũng cần mọi nguồn. Hãy chọn bằng chứng đủ để trả lời câu hỏi rủi ro cụ thể.

## 10. Phân loại kết quả xác minh

Sau khi điều tra, cần chọn trạng thái phản ánh đúng mức độ bằng chứng.

| Kết quả | Khi nào sử dụng | Hành động |
|---|---|---|
| Confirmed | Có bằng chứng vấn đề tồn tại trong ngữ cảnh đang xét | Gán owner, đánh giá tác động và tạo kế hoạch sửa |
| False positive | Đã chứng minh điều kiện rule không đúng hoặc đường dữ liệu được bảo vệ đầy đủ | Ghi lý do cụ thể và phạm vi ngoại lệ |
| Needs investigation | Thiếu source, cấu hình, dữ liệu hoặc quyền truy cập để kết luận | Ghi bằng chứng còn thiếu và người cần cung cấp |
| Not reproducible | Đã thử theo điều kiện đã ghi nhưng chưa quan sát được hành vi | Giữ nguyên sự chưa chắc chắn; kiểm tra khác biệt môi trường và điều kiện kích hoạt |
| Accepted risk | Vấn đề có thật nhưng được phê duyệt chưa xử lý trong một phạm vi/thời hạn xác định | Ghi người phê duyệt, biện pháp giảm thiểu và ngày xem xét |
| Fixed, pending verification | Đã thay đổi mã hoặc cấu hình nhưng chưa có kết quả kiểm tra lại | Chạy test và scanner trên commit mới |
| Verified fixed | Test hoặc phân tích mới xác nhận nguyên nhân đã được xử lý | Đóng finding theo quy trình |

**Not reproducible không đồng nghĩa với false positive.** Có thể test chưa tái tạo đúng dữ liệu, cấu hình, thứ tự thực thi hoặc trạng thái hệ thống. Nếu chưa đủ bằng chứng để bác bỏ finding, không nên đóng nó như một cảnh báo sai.

## 11. Đánh giá mức độ ảnh hưởng trong ngữ cảnh sản phẩm

Sau khi xác minh finding có cơ sở, nhóm cần đánh giá tác động thực tế. Không nên dựa duy nhất vào severity mà scanner gán.

Xem xét:

- Thành phần có tiếp xúc với người dùng hoặc hệ thống bên ngoài không?
- Dữ liệu nào có thể đi qua đoạn mã?
- Có yêu cầu xác thực và phân quyền nào liên quan?
- Điều kiện kích hoạt có thể xảy ra trong hoạt động bình thường không?
- Hậu quả có ảnh hưởng đến tính bí mật, toàn vẹn, sẵn sàng hoặc tính đúng đắn nghiệp vụ không?
- Có biện pháp giảm thiểu hiện hữu nào đang hoạt động?
- Vấn đề ảnh hưởng một request, một tenant hay toàn bộ dịch vụ?
- Có thể phát hiện hoặc khôi phục khi vấn đề xảy ra không?

Ví dụ, một lỗi kiểm tra quyền trong endpoint công khai cần được ưu tiên khác với một cảnh báo style trong script nội bộ. Tuy nhiên, mức độ ưu tiên cuối cùng phải dựa trên bằng chứng và chính sách của tổ chức.

## 12. Xác minh sau khi sửa

Sửa mã không tự động có nghĩa finding đã được giải quyết. Cần kiểm tra lại nguyên nhân và bảo đảm hành vi đúng được giữ nguyên.

Một quy trình xác minh sau sửa:

1. Xác định nguyên nhân gốc mà thay đổi muốn xử lý.
2. Bổ sung hoặc cập nhật test tái hiện điều kiện lỗi trước đó.
3. Chạy test liên quan trên commit mới.
4. Chạy build và các kiểm tra regression phù hợp.
5. Chạy lại scanner với profile và phạm vi thích hợp.
6. Xác nhận finding đã biến mất hoặc trạng thái đã thay đổi đúng.
7. Kiểm tra các finding mới có thể phát sinh do refactor.
8. Ghi lại commit sửa, test run và analysis ID làm bằng chứng.

Nếu finding không còn xuất hiện, vẫn cần xác minh nó biến mất vì nguyên nhân đã sửa chứ không phải do file bị loại khỏi phạm vi, rule bị tắt hoặc scanner không phân tích được module.

Với lỗi có thể tái hiện bằng test, nên giữ regression test để ngăn lỗi quay lại. Với false positive, ghi lý do và phạm vi suppression để người khác có thể đánh giá lại khi code hoặc rule thay đổi.

## 13. Ví dụ: xác minh cảnh báo về kiểm tra quyền

Giả sử scanner báo một endpoint lấy thông tin đơn hàng có thể thiếu kiểm tra quyền sở hữu.

### Bước 1: Đọc finding

Xác định file, method, rule, commit và đường gọi từ request đến thao tác đọc dữ liệu. Tìm hiểu scanner đang cho rằng request ID được dùng trực tiếp mà chưa xác minh người gọi có quyền truy cập.

### Bước 2: Đọc ngữ cảnh

Kiểm tra controller, service, repository và middleware. Xác định kiểm tra quyền nằm ở endpoint, service hay một lớp dùng chung. Không giả định middleware đã bảo vệ chỉ vì nó được khai báo ở một nơi khác; cần xác minh cấu hình thực tế áp dụng cho route.

### Bước 3: Tạo test có kiểm soát

Dùng test database với hai tài khoản và các đơn hàng giả. Kiểm tra:

- Người dùng được phép đọc đơn hàng của mình.
- Người dùng không được phép đọc đơn hàng thuộc tài khoản khác.
- Request không có principal hợp lệ bị từ chối.
- Quyền quản trị hoặc quyền hỗ trợ được xử lý theo đúng chính sách.

Test chỉ sử dụng dữ liệu giả và môi trường cô lập.

### Bước 4: Đối chiếu kết quả

Nếu người dùng thứ hai có thể đọc đơn hàng không thuộc quyền của mình, finding được xác nhận. Nếu service luôn kiểm tra ownership bằng một policy đã được gọi chắc chắn trước khi truy vấn dữ liệu, cần chứng minh điều đó bằng đường gọi, test và cấu hình; khi đó có thể đánh giá finding là false positive trong phạm vi cụ thể.

### Bước 5: Sửa và xác minh

Nếu vấn đề tồn tại, đặt kiểm tra quyền tại ranh giới có thể bảo đảm mọi caller đều tuân thủ chính sách. Chạy lại test với các trường hợp trên, regression test và scanner. Chỉ đóng finding khi có bằng chứng mới.

## 14. Ví dụ: finding không tái hiện được ngay

Giả sử scanner báo một lỗi có thể xảy ra khi hai worker cùng xử lý một bản ghi. Developer chạy unit test thông thường nhiều lần nhưng không thấy lỗi.

Không nên đóng finding ngay. Hãy xem xét:

1. Test có chạy hai worker đồng thời hay chỉ gọi tuần tự?
2. Có sử dụng cùng một bản ghi và trạng thái ban đầu không?
3. Database trong test có transaction/isolation giống môi trường mục tiêu không?
4. Có khóa hoặc retry trong môi trường thật mà test không bật không?
5. Scanner đang cảnh báo dựa trên shared mutable state nào?
6. Có thể tạo một concurrency test có barrier/latch để kiểm soát thứ tự thực thi không?

Nếu chưa thể tái hiện, ghi rõ những điều kiện đã thử và giới hạn. Có thể cần review thiết kế đồng thời, kiểm tra transaction hoặc bổ sung telemetry ở staging. Kết luận phù hợp lúc này là Needs investigation hoặc Not reproducible với bằng chứng, không phải tự động False positive.

## 15. Xử lý finding phụ thuộc môi trường hoặc dependency

Một số finding không thể tái hiện nếu môi trường local dùng phiên bản dependency hoặc cấu hình khác.

Cần xác minh:

- Lockfile hoặc dependency tree có đúng phiên bản được phân tích không?
- Runtime và framework có cùng major/minor version cần thiết không?
- Feature flag hoặc cấu hình bảo mật có được bật như môi trường mục tiêu không?
- Artifact được triển khai có chứa dependency đó không?
- Advisory áp dụng cho phiên bản và tính năng thực tế nào?
- Finding đến từ mã vendored, generated code hay package được tải trong build?

Với dependency vulnerability, có thể xác minh phiên bản qua lockfile, SBOM và artifact manifest; đọc advisory để hiểu affected range và điều kiện. Không cần cố kích hoạt hành vi khai thác nếu thông tin phiên bản và advisory đã đủ để xác định thành phần bị ảnh hưởng.

Nếu dependency chỉ có trong test scope và không được đóng gói, ghi nhận điều đó cùng bằng chứng build. Không nên khẳng định không có rủi ro chỉ vì package không được gọi trong một test cụ thể.

## 16. Quản lý finding không thể tái hiện hoặc chưa đủ bằng chứng

Với finding chưa kết luận, ticket cần cho thấy điều gì đã được thử và còn thiếu gì.

Nên ghi:

- Finding ID, rule và commit ban đầu.
- Commit hiện tại và vị trí mã đã kiểm tra.
- Môi trường, runtime, dependency và cấu hình đã dùng.
- Các bước tái hiện đã thực hiện.
- Kết quả mong đợi và kết quả quan sát.
- Test hoặc log tham chiếu.
- Những điều kiện chưa thể mô phỏng.
- Người hoặc nhóm cần cung cấp thêm bằng chứng.
- Ngày xem xét tiếp theo.

Không nên ghi chung chung “không tái hiện được” rồi đóng finding. Ghi rõ giới hạn giúp người khác tiếp tục điều tra mà không phải lặp lại những bước đã thực hiện.

Nếu nhóm quyết định chấp nhận rủi ro tạm thời, phải có người có thẩm quyền phê duyệt, lý do, biện pháp giảm thiểu, phạm vi áp dụng và thời điểm xem xét lại. Accepted risk không đồng nghĩa vấn đề đã được sửa.

## 17. Các sai lầm thường gặp

| Sai lầm | Vì sao không đáng tin | Cách làm phù hợp |
|---|---|---|
| Chỉ đọc dòng được highlight | Bỏ qua caller, validation và cấu hình xung quanh | Lần theo toàn bộ luồng và ranh giới liên quan |
| Tái hiện trên commit khác | Hành vi có thể đã thay đổi | Checkout đúng commit và ghi SHA |
| Không tái hiện được thì đóng false positive | Điều kiện kích hoạt có thể chưa được tái tạo | Ghi Not reproducible hoặc Needs investigation |
| Dùng dữ liệu production để thử | Có thể gây side effect hoặc lộ dữ liệu nhạy cảm | Dùng fixture giả và môi trường cô lập |
| Chỉ sửa để scanner hết cảnh báo | Có thể tắt rule hoặc loại trừ file mà nguyên nhân còn tồn tại | Xác minh nguyên nhân và chạy regression test |
| Chỉ dựa vào severity | Bỏ qua exposure, khả năng kích hoạt và tác động | Đánh giá trong bối cảnh sản phẩm |
| Không lưu bước tái hiện | Người khác không thể kiểm tra lại | Ghi điều kiện, thao tác và kết quả cụ thể |
| Đóng finding ngay sau khi commit sửa | Chưa chứng minh thay đổi giải quyết vấn đề | Chạy test và scanner trên commit mới |
| Suppress rộng một rule | Có thể che finding khác trong tương lai | Giới hạn ngoại lệ theo vị trí và lý do |

## 18. Checklist tái hiện và xác minh finding

### Trước khi tái hiện

- [ ] Có Finding ID, rule ID và mô tả chính xác.
- [ ] Đã xác định project, branch, commit SHA và vị trí source.
- [ ] Đã đọc data flow, trace và hướng khắc phục nếu có.
- [ ] Đã ghi phiên bản scanner, profile và cấu hình liên quan.
- [ ] Đã xác định runtime, dependency và điều kiện môi trường cần thiết.
- [ ] Đã chuẩn bị dữ liệu giả và môi trường an toàn.

### Trong khi xác minh

- [ ] Đã đọc caller, callee, validation, exception path và cấu hình liên quan.
- [ ] Đã xác định source, sink và trust boundary nếu finding liên quan dữ liệu.
- [ ] Đã ghi điều kiện ban đầu, thao tác, kết quả mong đợi và kết quả thực tế.
- [ ] Đã phân biệt bằng chứng tĩnh với bằng chứng runtime.
- [ ] Đã ghi giới hạn nếu chưa thể tái hiện.
- [ ] Đã đánh giá exposure, khả năng kích hoạt và tác động.

### Sau khi xử lý

- [ ] Finding đã được phân loại với lý do rõ ràng.
- [ ] Finding confirmed có owner và kế hoạch khắc phục.
- [ ] False positive có bằng chứng và ngoại lệ đủ hẹp.
- [ ] Accepted risk có phê duyệt, biện pháp giảm thiểu và hạn xem xét.
- [ ] Sau sửa đã chạy regression test và scanner trên commit mới.
- [ ] Đã xác nhận finding biến mất do nguyên nhân được xử lý, không phải do thay đổi phạm vi.
- [ ] Đã lưu test run, commit và analysis làm bằng chứng.

## 19. Kết luận

Tái hiện và xác minh finding là bước chuyển từ cảnh báo tự động sang kết luận có căn cứ. Nhóm cần xác định đúng commit, hiểu rule và đường dữ liệu, kiểm tra source cùng cấu hình, tạo môi trường tái hiện an toàn và ghi lại kết quả có thể lặp lại.

Một finding không tái hiện được chưa chắc là false positive; một finding đã tái hiện cũng cần được đánh giá tác động trong ngữ cảnh sản phẩm. Sau khi sửa, phải chạy test và phân tích lại để chứng minh nguyên nhân đã được xử lý. Khi mỗi quyết định có bằng chứng, owner và trạng thái rõ ràng, continuous inspection giúp nhóm xử lý cảnh báo nhất quán và cải thiện chất lượng mã qua từng commit, pull request và chu kỳ CI.
