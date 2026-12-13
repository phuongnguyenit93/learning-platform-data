# Chuyển phát hiện thành hành động sửa hoặc quyết định có lý do

Trong module **CODE_QUALITY_CONTINUOUS_INSPECTION_FUNDAMENTALS**, đánh giá chất lượng mã được tích hợp vào commit, pull request (PR) và CI bằng rule, quality profile, quality gate cùng các chỉ số coverage, duplication và complexity. Các công cụ này tạo ra phát hiện và dữ liệu đo lường; giá trị của quy trình chỉ xuất hiện khi nhóm chuyển kết quả thành hành động phù hợp.

Một phát hiện có thể dẫn đến sửa mã, bổ sung kiểm thử, điều tra thêm, ghi nhận rủi ro, hoặc quyết định chưa xử lý với lý do rõ ràng. Vòng phản hồi cần bảo đảm mỗi kết quả đều được xem xét, có người chịu trách nhiệm, có quyết định và có cách xác minh. Nếu chỉ tạo báo cáo rồi để cảnh báo tồn tại vô thời hạn, continuous inspection sẽ trở thành hoạt động thu thập số liệu thay vì cơ chế cải tiến.

Bài học này trình bày cách đi từ phát hiện đến quyết định, cách ưu tiên và giao việc, cách xác nhận kết quả sau sửa, cũng như cách dùng dữ liệu tích lũy để cải thiện rule, quality profile và quality gate.

## 1. Vòng phản hồi từ phát hiện đến cải tiến

Một vòng phản hồi đầy đủ có thể gồm các bước:

1. **Thu nhận:** ghi nhận issue, metric bất thường hoặc điều kiện quality gate không đạt từ đúng lần phân tích.
2. **Xác minh:** kiểm tra phát hiện có đúng, còn hiệu lực và thuộc phạm vi mã đang xem xét không.
3. **Phân loại:** xác định bản chất, mức độ ảnh hưởng, phạm vi và thời điểm phát sinh.
4. **Ưu tiên:** quyết định xử lý ngay, đưa vào kế hoạch hoặc cần điều tra thêm.
5. **Giao trách nhiệm:** chỉ định người phụ trách, hành động, thời hạn và nơi theo dõi.
6. **Thực hiện:** sửa mã, bổ sung test, refactor, điều chỉnh cấu hình hoặc ghi nhận quyết định chấp nhận rủi ro.
7. **Xác minh:** chạy lại test và phân tích trên revision mới để kiểm tra kết quả.
8. **Học hỏi:** xem xu hướng, nguyên nhân lặp lại và điều chỉnh quy trình nếu cần.

~~~mermaid
flowchart TD
    A["Phát hiện từ CI / PR / báo cáo"] --> B["Xác minh và phân loại"]
    B --> C{"Phát hiện có hợp lệ?"}
    C -->|Chưa rõ| D["Điều tra thêm"]
    D --> B
    C -->|Không| E["Ghi lý do false positive / không áp dụng"]
    C -->|Có| F["Đánh giá tác động và ưu tiên"]
    F --> G{"Chọn hướng xử lý"}
    G -->|Sửa ngay| H["Giao người phụ trách và sửa mã"]
    G -->|Lên kế hoạch| I["Tạo backlog / ticket có thời hạn"]
    G -->|Chấp nhận rủi ro| J["Ghi quyết định và người phê duyệt"]
    H --> K["Test và phân tích lại"]
    I --> K
    J --> L["Theo dõi điều kiện và ngày xem xét"]
    K --> M{"Bằng chứng xác nhận đạt?"}
    M -->|Có| N["Đóng phát hiện"]
    M -->|Không| F
    E --> O["Lưu dấu vết quyết định"]
    N --> P["Rà soát xu hướng và cải tiến"]
    L --> P
    O --> P
~~~

Các nền tảng có thể đặt tên trạng thái khác nhau, chẳng hạn Open, Confirmed, Resolved, Accepted hoặc Closed. Nhóm cần hiểu ý nghĩa thực tế và quy tắc chuyển trạng thái của công cụ đang dùng; không nên giả định tên trạng thái giống nhau giữa các sản phẩm.

## 2. Thu nhận và xác minh phát hiện

Trước khi giao việc, hãy xác nhận dữ liệu mô tả đúng mã và lần phân tích cần xử lý. Một issue có thể xuất hiện từ phân tích cũ, nhánh khác hoặc một commit không còn là revision hiện tại.

Thông tin tối thiểu nên kiểm tra:

- Project key và repository.
- Branch hoặc PR liên quan.
- Commit SHA của lần phân tích.
- Đường dẫn tệp và vị trí phát hiện.
- Rule ID, mô tả và loại vấn đề.
- Mức độ hoặc mức ưu tiên do công cụ cung cấp.
- Phạm vi New Code hay toàn bộ mã.
- Thời điểm phát hiện và trạng thái hiện tại.
- Quality profile và cấu hình có liên quan nếu cần điều tra.

Nếu phát hiện được gắn với một dòng mã, hãy mở đúng revision để xác nhận dòng đó còn tồn tại và ngữ cảnh chưa thay đổi. Một issue có thể đã được sửa trong commit mới nhưng dashboard chưa cập nhật, hoặc vị trí dòng đã dịch chuyển sau refactor.

### 2.1. Kiểm tra tính đúng đắn

Đọc rule và mô tả để hiểu điều kiện kích hoạt. Sau đó xem mã xung quanh và xác định:

- Mẫu mã có thực sự thỏa điều kiện của rule không?
- Có dữ liệu hoặc luồng thực thi nào làm phát hiện trở nên nguy hiểm?
- Rule có áp dụng cho framework hoặc phiên bản thư viện đang dùng không?
- Mã có được sinh tự động hoặc nằm ngoài phạm vi sở hữu không?
- Có bằng chứng mới cho thấy issue đã được xử lý không?

Không nên đóng issue chỉ vì không thể tái hiện ngay. Một số rule phát hiện rủi ro từ cấu trúc mã mà không cần tái hiện lỗi khi chạy. Ngược lại, cũng không nên mặc định mọi cảnh báo đều là lỗi thật. Cần dùng mô tả rule, ngữ cảnh mã và bằng chứng phù hợp.

### 2.2. Phân biệt các kết quả xác minh

| Kết quả xác minh | Ý nghĩa | Hành động tiếp theo |
|---|---|---|
| Confirmed | Phát hiện đúng và có thể giải thích tác động | Ưu tiên, giao người xử lý |
| False positive | Rule nhận diện nhầm trong ngữ cảnh cụ thể | Ghi bằng chứng và xử lý theo quy trình của nền tảng |
| Not applicable | Rule đúng nói chung nhưng không áp dụng cho thành phần hoặc tình huống này | Ghi lý do, phạm vi và người xem xét |
| Duplicate | Phát hiện trùng với issue đã được theo dõi | Liên kết với issue gốc và giữ một nơi quản lý |
| Already fixed | Mã hiện tại đã khắc phục nhưng kết quả chưa đồng bộ | Chạy hoặc chờ phân tích revision mới rồi xác nhận |
| Needs investigation | Chưa đủ dữ liệu để kết luận | Giao việc điều tra với câu hỏi và thời hạn rõ ràng |

Tên trạng thái và khả năng đánh dấu các loại kết quả phụ thuộc nền tảng. Nếu công cụ không hỗ trợ một trạng thái riêng, nhóm có thể lưu kết luận trong ticket hoặc hệ thống quản lý công việc được thống nhất.

### 2.3. Phát hiện từ metric cần xác minh theo cách khác

Metric không phải lúc nào cũng gắn với một dòng mã. Coverage giảm, duplication tăng hoặc complexity vượt ngưỡng có thể cần so sánh giữa các lần phân tích.

Khi metric thay đổi bất thường, kiểm tra:

- Commit và phạm vi mã của hai lần đo có tương đương không?
- Báo cáo coverage có được tạo và nhập từ đúng revision không?
- Cấu hình source path, test path hoặc exclusions có thay đổi không?
- Phiên bản scanner hoặc cách tính metric có thay đổi không?
- Thay đổi mã có thực sự làm metric xấu đi hay chỉ thay đổi phạm vi đo?

Nếu dữ liệu đầu vào thiếu hoặc sai, hãy sửa pipeline và tạo lại kết quả trước khi giao một nhiệm vụ refactor dựa trên số liệu không đáng tin cậy.

## 3. Phân loại phát hiện để chọn hành động phù hợp

Phân loại giúp nhóm hiểu loại công việc cần thực hiện. Các nền tảng có thể dùng nhóm và thang mức độ khác nhau; bảng sau mô tả cách suy nghĩ ở mức khái niệm.

| Loại phát hiện | Câu hỏi cần trả lời | Hành động thường phù hợp |
|---|---|---|
| Bug hoặc Reliability | Mã có thể tạo hành vi sai hoặc làm hệ thống mất ổn định không? | Sửa logic, bổ sung test tái hiện và regression test |
| Vulnerability | Có điểm yếu bảo mật có thể bị khai thác không? | Đánh giá rủi ro, xử lý ưu tiên, kiểm thử bảo mật sau sửa |
| Security hotspot | Mẫu mã cần con người xem xét có thực sự tạo rủi ro trong ngữ cảnh này không? | Đánh giá luồng dữ liệu, ranh giới tin cậy và cách kiểm soát |
| Code smell | Cấu trúc hiện tại có làm tăng chi phí đọc, thay đổi hoặc bảo trì không? | Refactor có mục tiêu, chia nhỏ trách nhiệm hoặc cải thiện tên gọi |
| Duplication | Các đoạn lặp có cùng ý nghĩa và có thể thay đổi cùng nhau không? | Đánh giá trừu tượng hóa hoặc giữ riêng nếu khác trách nhiệm |
| Complexity | Hàm hoặc thành phần có quá nhiều đường đi hay khó hiểu không? | Tách trách nhiệm, đơn giản hóa điều kiện và tăng test nhánh |
| Coverage giảm | Phần mã mới nào chưa được chạy bởi test? | Xác định nhánh thiếu và bổ sung test có assertion phù hợp |
| Quy ước mã | Cách viết có lệch quy ước đã thống nhất không? | Sửa định dạng, tên gọi hoặc cấu trúc theo chuẩn dự án |

Một phát hiện có thể liên quan đến nhiều nhóm. Ví dụ, một hàm xử lý quyền truy cập có thể vừa có complexity cao vừa chứa lỗi kiểm tra quyền. Khi đó, cần ưu tiên sửa hành vi và rủi ro bảo mật trước, rồi refactor để cải thiện khả năng bảo trì mà vẫn giữ được kiểm thử bảo vệ hành vi.

## 4. Ưu tiên dựa trên rủi ro và bằng chứng

Mức độ do công cụ gán là một đầu vào quan trọng, nhưng không phải yếu tố duy nhất. Nhóm cần xem khả năng xảy ra, tác động, phạm vi ảnh hưởng và mức độ phơi lộ.

Có thể đánh giá một phát hiện theo các chiều sau:

- **Tác động:** hậu quả nếu vấn đề xảy ra, ví dụ sai dữ liệu, gián đoạn dịch vụ, lộ thông tin hoặc tăng chi phí vận hành.
- **Khả năng xảy ra:** điều kiện kích hoạt có thường xuất hiện trong luồng sử dụng thực tế không?
- **Mức độ phơi lộ:** mã có thể được gọi từ bên ngoài, xử lý dữ liệu không tin cậy hoặc nằm trên luồng quan trọng không?
- **Phạm vi:** một hàm, một dịch vụ hay nhiều thành phần bị ảnh hưởng?
- **Tính mới:** vấn đề vừa được đưa vào PR hay đã tồn tại từ lâu?
- **Khả năng phát hiện và phục hồi:** hệ thống có giám sát để nhận ra và giảm tác động không?

Ví dụ, một vulnerability mới trong luồng xác thực có thể cần xử lý trước một code smell cũ ở tiện ích nội bộ. Một lỗi tính tiền có khả năng gây sai số cho khách hàng có thể cần ưu tiên cao dù công cụ xếp mức độ trung bình. Một cảnh báo định dạng trong mã cũ có thể chờ xử lý theo đợt.

### 4.1. Ma trận ưu tiên tham khảo

| Mức ưu tiên | Dấu hiệu thường gặp | Kỳ vọng xử lý |
|---|---|---|
| Khẩn cấp | Rủi ro bảo mật hoặc tính đúng đắn nghiêm trọng, có thể ảnh hưởng trực tiếp đến người dùng hoặc dữ liệu | Đánh giá ngay, hạn chế phát hành hoặc xử lý theo quy trình ứng phó |
| Cao | Vấn đề mới trên luồng nghiệp vụ quan trọng, khả năng xảy ra và tác động đáng kể | Ưu tiên trong PR hoặc sprint gần nhất |
| Trung bình | Vấn đề bảo trì, duplication hoặc complexity có tác động rõ nhưng chưa tạo sự cố tức thời | Đưa vào kế hoạch có chủ sở hữu và thời hạn |
| Thấp | Cải thiện nhỏ, phạm vi hẹp, ít ảnh hưởng | Gom vào công việc bảo trì phù hợp |

Đây là khung tham khảo, không phải thang severity chính thức của mọi công cụ. Nhóm cần ánh xạ nó với chính sách incident, bảo mật và mức độ nghiêm trọng của nền tảng.

### 4.2. Ưu tiên mã mới và nợ kỹ thuật cũ

Với PR, nên xem xét trước những phát hiện mới do thay đổi hiện tại đưa vào. Cách này tạo trách nhiệm rõ ràng cho người tạo thay đổi và giúp ngăn nợ kỹ thuật tăng thêm.

Các issue cũ vẫn cần được quản lý. Có thể đưa chúng vào backlog, lập kế hoạch theo khu vực rủi ro hoặc xử lý khi chạm đến phần mã liên quan. Không nên để chúng biến mất khỏi tầm nhìn chỉ vì gate của PR không xét toàn bộ codebase.

Một cách thực tế là duy trì hai luồng:

- **Luồng PR:** xử lý vấn đề mới và những vấn đề cũ bị thay đổi hiện tại làm lộ rõ hoặc làm tăng rủi ro.
- **Luồng cải tiến định kỳ:** giảm dần nợ kỹ thuật cũ theo mức độ ảnh hưởng, tần suất thay đổi và chi phí bảo trì.

### 4.3. Tránh ưu tiên chỉ theo số lượng

Một PR có mười cảnh báo nhỏ không nhất thiết nguy hiểm hơn một cảnh báo bảo mật nghiêm trọng. Số lượng issue cũng không phản ánh đầy đủ chất lượng vì rule có thể khác nhau về tác động và độ chính xác.

Nên ưu tiên theo tác động và bối cảnh, đồng thời ghi lại lý do khi nhóm xử lý một issue ít nghiêm trọng trước vì nó chặn công việc hoặc nằm trên luồng đang thay đổi.

## 5. Giao trách nhiệm và tạo công việc có thể hoàn thành

Một phát hiện chỉ trở thành công việc thực tế khi có người phụ trách và kết quả mong đợi rõ ràng.

Một ticket tốt nên bao gồm:

- **Liên kết bằng chứng:** project, branch, commit, analysis, rule và vị trí phát hiện.
- **Mô tả vấn đề:** điều gì xảy ra và tại sao cần xử lý.
- **Tác động:** rủi ro hoặc chi phí nếu không sửa.
- **Phạm vi:** tệp, thành phần, luồng nghiệp vụ bị ảnh hưởng.
- **Hành động mong đợi:** sửa logic, thêm test, refactor hoặc điều tra.
- **Điều kiện hoàn thành:** bằng chứng nào chứng minh công việc đã đạt.
- **Người phụ trách và thời hạn:** ai chịu trách nhiệm, khi nào cần xem lại.
- **Liên kết PR:** nơi thực hiện và xác minh thay đổi.

Tránh tạo ticket chỉ có tiêu đề như “Fix code smell” hoặc “Improve quality”. Người nhận cần biết vị trí, nguyên nhân, tác động và tiêu chí hoàn thành.

### 5.1. Chọn người phụ trách

Có thể giao việc theo:

- Người tạo PR hoặc người hiểu rõ thay đổi.
- Chủ sở hữu của thành phần theo quy ước CODEOWNERS hoặc ownership nội bộ.
- Nhóm bảo mật cho vấn đề cần đánh giá chuyên sâu.
- Nhóm nền tảng khi phát hiện bắt nguồn từ cấu hình CI hoặc scanner.
- Người phụ trách kỹ thuật của dịch vụ khi cần quyết định trade-off.

Không phải mọi cảnh báo đều nên giao cho cùng một nhóm chất lượng. Người có ngữ cảnh về mã và nghiệp vụ thường xử lý nhanh hơn; các vấn đề bảo mật hoặc kiến trúc cần người có thẩm quyền phù hợp.

### 5.2. Xác định điều kiện hoàn thành

Điều kiện hoàn thành cần kiểm chứng được. Ví dụ:

- Rule không còn phát hiện trên revision mới.
- Test tái hiện lỗi trước sửa đã Passed sau sửa.
- Regression test bao phủ trường hợp gây lỗi.
- Coverage của phần mã mới đạt mục tiêu đã thống nhất và assertion có ý nghĩa.
- Duplication giảm sau khi xác nhận các đoạn mã có cùng trách nhiệm.
- Complexity được giảm mà không làm luồng xử lý khó hiểu hơn.
- Ngoại lệ được ghi nhận với lý do, phạm vi và người phê duyệt.

Không nên xem việc chuyển trạng thái ticket thành Done là bằng chứng duy nhất. Cần đối chiếu với PR, test report và lần phân tích mới.

## 6. Chọn hành động sửa phù hợp

### 6.1. Sửa lỗi hoặc rủi ro trong mã

Với bug hoặc vulnerability, xác định nguyên nhân gốc và thay đổi tối thiểu cần thiết để loại bỏ điều kiện gây lỗi. Sau đó, bổ sung test cho tình huống đã phát hiện và các trường hợp biên liên quan.

Ví dụ, một truy vấn SQL ghép trực tiếp đầu vào không tin cậy cần được chuyển sang cơ chế tham số hóa phù hợp với thư viện đang dùng. Test nên xác minh dữ liệu hợp lệ vẫn trả kết quả đúng và đầu vào đặc biệt không làm thay đổi cấu trúc truy vấn.

### 6.2. Refactor code smell và complexity

Với code smell, mục tiêu là cải thiện khả năng đọc và thay đổi. Có thể tách hàm theo trách nhiệm, đặt tên phản ánh ý nghĩa nghiệp vụ, giảm lồng nhau hoặc làm rõ luồng lỗi.

Trước khi refactor, nên có test bảo vệ hành vi quan trọng. Sau refactor, chạy lại test để xác nhận kết quả không đổi. Đừng chia nhỏ hàm chỉ để hạ metric nếu thiết kế trở nên phân mảnh hoặc việc theo dõi luồng xử lý khó hơn.

### 6.3. Xử lý duplication

Khi có cảnh báo duplication, xác minh các đoạn mã có thực hiện cùng một quy tắc nghiệp vụ không. Nếu chúng có cùng lý do thay đổi, có thể đưa logic vào một hàm hoặc thành phần dùng chung. Nếu chúng chỉ giống cú pháp nhưng có trách nhiệm hoặc vòng đời thay đổi khác nhau, giữ riêng có thể là quyết định tốt hơn.

Điều kiện hoàn thành không chỉ là tỷ lệ duplication giảm. Reviewer cần xác nhận abstraction có tên rõ nghĩa, không tạo coupling quá mức và không làm thay đổi hành vi.

### 6.4. Bổ sung test khi coverage thấp

Coverage thấp là điểm bắt đầu để tìm phần mã chưa được thực thi. Hãy xác định nhánh chưa có test và đánh giá rủi ro của nó. Bổ sung test với assertion kiểm tra kết quả, trạng thái hoặc side effect cần thiết.

Nếu test chỉ chạy qua dòng mã mà không xác minh điều gì, coverage có thể tăng nhưng mức bảo vệ hành vi không tăng tương ứng. Nên xem cả branch coverage, trường hợp biên và chất lượng assertion.

### 6.5. Sửa pipeline hoặc dữ liệu phân tích

Nếu metric thiếu hoặc issue sai do pipeline, hãy sửa nguyên nhân ở cấu hình nguồn, báo cáo coverage, SCM metadata hoặc phiên bản công cụ. Chạy lại trên đúng commit để tạo dữ liệu đáng tin cậy trước khi kết luận mã cần sửa.

Không tạo ticket refactor dựa trên coverage trống do báo cáo chưa được nhập. Không đóng issue dựa trên một analysis không hoàn tất.

## 7. Khi chưa sửa: quyết định phải có lý do

Không phải phát hiện nào cũng cần sửa ngay. Có thể có trường hợp cảnh báo không áp dụng, rủi ro được chấp nhận, chi phí sửa lớn hơn lợi ích hiện tại hoặc cần chờ thay đổi kiến trúc. Quyết định chưa sửa vẫn phải có căn cứ và người chịu trách nhiệm.

### 7.1. False positive

Dùng khi rule nhận diện sai trong ngữ cảnh cụ thể. Cần ghi:

- Điều kiện rule cho rằng đang xảy ra.
- Bằng chứng trong mã cho thấy điều kiện đó không đúng.
- Phạm vi bị ảnh hưởng và phiên bản hoặc cấu hình liên quan.
- Người xác minh và thời điểm xác minh.

Nếu có thể, cung cấp ví dụ hoặc test chứng minh tình huống. False positive không nên được dùng chỉ vì nhóm không muốn xử lý cảnh báo.

### 7.2. Chấp nhận rủi ro (Accepted risk)

Dùng khi phát hiện là có thật nhưng người có thẩm quyền quyết định tạm chấp nhận rủi ro. Hồ sơ cần nêu:

- Rủi ro và tác động có thể xảy ra.
- Lý do chưa xử lý ngay.
- Biện pháp giảm thiểu đang có.
- Phạm vi và thời hạn chấp nhận.
- Người phê duyệt.
- Điều kiện hoặc ngày xem xét lại.

Ví dụ, một thành phần cũ chỉ chạy trong mạng nội bộ có thể còn một vấn đề bảo trì hoặc rủi ro đã được giới hạn bằng kiểm soát khác. Nhóm cần đánh giá xem biện pháp đó có thực sự giảm rủi ro và có còn hiệu lực không.

### 7.3. Hoãn xử lý (Deferred)

Dùng khi vấn đề hợp lệ nhưng được lên kế hoạch ở thời điểm sau. Cần có ticket liên kết, chủ sở hữu, mức ưu tiên và mốc xem lại. Nếu không có các thông tin này, “để sau” dễ trở thành trì hoãn vô thời hạn.

### 7.4. Không sửa vì không phù hợp (Won't fix / Not applicable)

Một số phát hiện có thể không phù hợp với kiến trúc hoặc quy ước của thành phần. Ghi rõ lý do và phạm vi để người khác không phải điều tra lại. Nếu thay đổi bối cảnh khiến quyết định không còn đúng, nhóm cần có cách xem xét lại.

### 7.5. Ví dụ hồ sơ quyết định

Cấu trúc minh họa:

~~~yaml
finding_decision:
  project: payment-platform
  rule: example-rule-id
  revision: a81f2c7
  finding: "Mẫu xử lý được cảnh báo tại refund-service"
  disposition: accepted_risk
  rationale: "Luồng chỉ chạy trong phạm vi đã giới hạn và có kiểm soát bổ sung"
  mitigation:
    - "Ghi log và giám sát các lần xử lý"
    - "Giới hạn quyền gọi thành phần"
  owner: payment-platform-maintainer
  approved_by: service-owner
  review_by: 2026-07-31
~~~

Đây là mẫu dữ liệu minh họa, không phải schema bắt buộc của một nền tảng. Không đưa secret hoặc thông tin nhạy cảm vào hồ sơ quyết định.

## 8. Xác minh sau sửa và đóng phát hiện

Sau khi có thay đổi, cần chạy lại những bước liên quan trên revision mới. Việc xác minh thường gồm:

1. Kiểm tra diff để bảo đảm thay đổi đúng phạm vi và không vô tình bỏ sót logic.
2. Chạy test liên quan, bao gồm test tái hiện lỗi và regression test.
3. Tạo báo cáo coverage từ đúng revision nếu metric này được dùng.
4. Chạy scanner với đúng project, branch/PR và commit SHA.
5. Chờ analysis hoàn tất và đọc kết quả mới.
6. Xác nhận issue đã được xử lý hoặc metric thay đổi đúng dự kiến.
7. Cập nhật ticket và trạng thái issue kèm liên kết bằng chứng.

Một số nền tảng tự động chuyển issue sang trạng thái Resolved khi không còn phát hiện. Một số nền tảng yêu cầu xác nhận hoặc có thể giữ lịch sử issue. Hãy làm theo cách quản lý vòng đời của công cụ và quy ước nhóm.

### 8.1. Phân biệt fixed, resolved và closed

- **Fixed:** mã đã được thay đổi để khắc phục nguyên nhân.
- **Resolved:** kết quả phân tích mới cho thấy điều kiện phát hiện không còn tồn tại hoặc đã được xử lý theo quy tắc nền tảng.
- **Closed:** người phụ trách hoặc quy trình xác nhận issue không còn cần theo dõi.

Các trạng thái này có thể được gộp hoặc đặt tên khác nhau trong từng hệ thống. Điều quan trọng là có bằng chứng từ revision mới và không đóng chỉ dựa trên lời xác nhận.

### 8.2. Nếu phát hiện vẫn còn

Nếu scanner vẫn báo issue:

- Kiểm tra scanner đã phân tích commit mới chưa.
- Xác nhận rule và profile vẫn áp dụng.
- Xem phát hiện cũ có cùng vị trí hoặc cùng nguyên nhân không.
- Kiểm tra thay đổi đã xử lý mọi đường đi liên quan chưa.
- Xem có cần test bổ sung hoặc điều tra thêm không.

Nếu phát hiện được mở lại sau khi đã đóng, hãy xem đây là tín hiệu về chất lượng khắc phục hoặc kiểm thử hồi quy. Ghi nhận nguyên nhân để tránh lặp lại.

### 8.3. Nếu metric không thay đổi như mong đợi

Ví dụ duplication vẫn cao sau refactor. Có thể đoạn mã được tách nhưng công cụ vẫn nhận diện các khối giống nhau; hoặc phạm vi phân tích đã thay đổi. Cần đọc chi tiết các khối bị tính trùng và kiểm tra cấu hình trước khi tiếp tục thay đổi thiết kế.

Với coverage, xác nhận báo cáo mới đã được nhập và phạm vi New Code đúng. Nếu test được thêm nhưng coverage không tăng, có thể test chưa chạy qua nhánh mục tiêu hoặc báo cáo không bao gồm tệp đó.

## 9. Phản hồi ở PR và quản lý nợ kỹ thuật dài hạn

### 9.1. Phản hồi ngay trong PR

PR là nơi phù hợp để xử lý phát hiện mới vì tác giả và reviewer còn hiểu rõ ngữ cảnh thay đổi. Một vòng phản hồi PR nên:

- Hiển thị issue gắn với dòng mã hoặc phần diff.
- Cho biết rule và tác động.
- Hiển thị trạng thái test và quality gate riêng biệt.
- Cho phép trao đổi hoặc liên kết ticket nếu cần điều tra.
- Chạy lại phân tích sau mỗi revision quan trọng.

Phản hồi càng gần thời điểm tạo mã thì chi phí hiểu và sửa thường càng thấp. Tuy nhiên, nhóm cần tránh tạo quá nhiều cảnh báo trùng lặp hoặc không có giá trị khiến reviewer mất tập trung.

### 9.2. Quản lý issue cũ

Issue đã tồn tại trên main branch cần được quản lý như nợ kỹ thuật. Có thể phân loại theo thành phần, mức rủi ro, tần suất thay đổi và chi phí bảo trì. Những phần mã thường xuyên thay đổi hoặc liên quan đến luồng quan trọng thường đáng được ưu tiên.

Không cần giải quyết toàn bộ nợ kỹ thuật trong một lần. Hãy lập kế hoạch theo nhóm vấn đề, gắn với công việc sản phẩm hoặc một đợt cải tiến có mục tiêu, rồi đo kết quả sau mỗi giai đoạn.

### 9.3. Ngăn issue tái xuất hiện

Khi một loại issue lặp lại ở nhiều PR, hãy tìm nguyên nhân hệ thống:

- Rule có đang bị tắt hoặc cấu hình quá lỏng không?
- Developer có thiếu hướng dẫn hoặc ví dụ tốt không?
- Có thể thêm template, helper hoặc thư viện chuẩn không?
- Test hiện tại có thiếu trường hợp bảo vệ không?
- Review checklist có cần bổ sung một câu hỏi cụ thể không?
- Pipeline có phát hiện đủ sớm không?

Mục tiêu là sửa cách làm khiến vấn đề lặp lại, thay vì chỉ đóng từng issue riêng lẻ.

## 10. Đo hiệu quả của vòng phản hồi

Để biết quy trình có tạo ra cải thiện hay không, nhóm có thể theo dõi một số chỉ số vận hành:

| Chỉ số | Cách hiểu | Cách sử dụng |
|---|---|---|
| Time to triage | Thời gian từ khi phát hiện đến khi được phân loại | Nhận ra cảnh báo đang chờ xem xét quá lâu |
| Time to remediate | Thời gian từ khi xác nhận đến khi khắc phục | Đánh giá khả năng xử lý vấn đề |
| Issue aging | Tuổi của issue còn mở | Tìm vấn đề bị bỏ quên |
| Reopen rate | Tỷ lệ issue đã xử lý nhưng xuất hiện lại | Đánh giá độ bền của cách sửa |
| False positive rate | Tỷ lệ phát hiện được xác minh là cảnh báo nhầm | Xem lại rule, profile hoặc cấu hình |
| New issue trend | Xu hướng issue mới theo thời gian | Đánh giá chất lượng thay đổi mới |
| Gate failure causes | Nguyên nhân phổ biến khiến gate không đạt | Xác định điểm nghẽn của quy trình |
| Coverage/duplication/complexity trend | Xu hướng các metric trong phạm vi ổn định | Theo dõi cải thiện có bằng chứng |

Các chỉ số này cần được diễn giải trong bối cảnh. Time to remediate ngắn không nhất thiết tốt nếu issue bị đóng mà chưa được xác minh. False positive rate cao có thể do rule không phù hợp, nhưng cũng có thể do cách phân loại chưa nhất quán. Coverage tăng không có ý nghĩa nếu assertion yếu.

Không nên dùng số lượng issue đóng làm mục tiêu duy nhất hoặc đánh giá cá nhân. Điều đó có thể khuyến khích đóng cảnh báo thiếu căn cứ. Hãy kết hợp metric vận hành với chất lượng khắc phục, mức độ rủi ro và phản hồi từ developer.

## 11. Ví dụ xuyên suốt: phát hiện ngoại lệ bị bỏ qua

Một PR bổ sung luồng hoàn tiền. Scanner tạo issue vì một khối catch nhận ngoại lệ từ dịch vụ thanh toán nhưng không ghi nhận và trả về trạng thái thành công.

### Bước 1: Xác minh

Reviewer mở đúng commit và đọc rule. Mã cho thấy ngoại lệ thực sự bị bỏ qua, trong khi yêu cầu sản phẩm quy định giao dịch lỗi phải được ghi nhận để đối soát. Phát hiện được xác nhận.

### Bước 2: Ưu tiên

Vấn đề ảnh hưởng đến khả năng phát hiện giao dịch thất bại trong luồng tài chính. Nhóm ưu tiên cao và yêu cầu xử lý trong PR.

### Bước 3: Giao việc

Ticket liên kết project, PR, commit, rule ID, vị trí mã và tiêu chí hoàn thành. Người tạo PR chịu trách nhiệm sửa cùng với reviewer phụ trách luồng thanh toán.

### Bước 4: Sửa và kiểm thử

Developer cập nhật xử lý lỗi để ghi nhận trạng thái chờ hoặc thất bại theo hợp đồng của dịch vụ. Bổ sung test cho trường hợp dịch vụ trả lỗi, timeout và phản hồi thành công. Test xác minh trạng thái lưu trữ và kết quả trả về.

### Bước 5: Phân tích lại

CI chạy test và scanner trên commit mới. Test liên quan Passed, issue không còn xuất hiện và quality gate đạt. Reviewer kiểm tra diff, test report và analysis mới trước khi đóng ticket.

### Bước 6: Cải tiến phòng ngừa

Nhóm nhận thấy các dịch vụ khác cũng có mẫu catch tương tự. Họ bổ sung hướng dẫn xử lý lỗi, thêm rule phù hợp nếu công cụ hỗ trợ và đưa kiểm tra trạng thái lỗi vào review checklist.

Ví dụ này cho thấy vòng phản hồi không dừng ở việc xóa một cảnh báo. Bằng chứng từ một phát hiện có thể dẫn đến thay đổi mã, test, quy ước và cách ngăn vấn đề lặp lại.

## 12. Checklist chuyển phát hiện thành hành động

Khi xử lý một issue hoặc metric bất thường, hãy kiểm tra:

- [ ] Kết quả thuộc đúng project, branch, commit và lần phân tích.
- [ ] Rule, vị trí mã và phạm vi New Code đã được xác nhận.
- [ ] Phát hiện đã được phân loại và xác minh trong ngữ cảnh.
- [ ] Tác động, khả năng xảy ra và phạm vi ảnh hưởng đã được đánh giá.
- [ ] Quyết định ưu tiên có lý do.
- [ ] Có người phụ trách, thời hạn và ticket hoặc PR liên quan.
- [ ] Điều kiện hoàn thành có thể kiểm chứng.
- [ ] Test phù hợp được bổ sung hoặc chạy lại sau sửa.
- [ ] Scanner phân tích revision mới và dữ liệu coverage đúng revision.
- [ ] Issue hoặc metric được xác nhận bằng báo cáo mới.
- [ ] False positive, accepted risk hoặc deferred decision có lý do, người chịu trách nhiệm và mốc xem lại.
- [ ] Xu hướng và nguyên nhân lặp lại được dùng để cải thiện quy trình.

## Kết luận

Vòng phản hồi biến kết quả continuous inspection thành cải tiến có thể kiểm chứng. Nhóm cần xác minh và phân loại phát hiện, ưu tiên theo rủi ro, giao người chịu trách nhiệm, sửa hoặc ghi nhận quyết định có lý do, rồi chạy lại test và phân tích trên revision mới. Với những trường hợp chưa sửa, hồ sơ cần nêu căn cứ, biện pháp giảm thiểu, người phê duyệt và thời điểm xem xét lại. Khi theo dõi thời gian xử lý, issue tái xuất hiện, cảnh báo nhầm và xu hướng metric, nhóm có thể điều chỉnh rule, quality profile, quality gate và cách làm việc dựa trên bằng chứng thay vì chỉ chạy công cụ và thu thập báo cáo.
