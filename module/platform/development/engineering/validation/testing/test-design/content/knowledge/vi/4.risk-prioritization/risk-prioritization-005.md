# Phân biệt mức ưu tiên test với mức độ nghiêm trọng của lỗi

Trong kiểm thử, **mức ưu tiên test (test priority)** và **mức độ nghiêm trọng của lỗi (defect severity)** trả lời hai câu hỏi khác nhau. Mức ưu tiên test cho biết trường hợp kiểm thử nào cần được thực hiện trước hoặc được dành nguồn lực sớm hơn. Mức độ nghiêm trọng cho biết một lỗi, nếu xảy ra, gây ảnh hưởng lớn đến sản phẩm, dữ liệu, người dùng hoặc hoạt động kinh doanh đến đâu.

Hai khái niệm có liên quan thông qua rủi ro nhưng không thể dùng thay thế nhau. Một test case có thể được ưu tiên cao dù lần chạy không phát hiện lỗi. Ngược lại, một test case được xếp ưu tiên thấp vẫn có thể phát hiện lỗi nghiêm trọng. Sau khi phát hiện lỗi, nhóm còn cần xác định **mức ưu tiên sửa lỗi (defect priority)** để quyết định thời điểm xử lý. Đây là trục thứ ba, khác với cả test priority và severity.

Trong phạm vi **VALIDATION_TESTING_TEST_DESIGN**, việc phân biệt đúng ba khái niệm giúp nhóm thiết kế test case theo rủi ro, sắp xếp thứ tự thực thi hợp lý và đánh giá lỗi nhất quán. Điều này đặc biệt quan trọng khi thời gian kiểm thử có hạn hoặc nhiều lỗi cùng xuất hiện trước một đợt phát hành.

## 1. Ba khái niệm cần tách biệt

| Khái niệm | Câu hỏi chính | Đối tượng được đánh giá | Thời điểm thường dùng |
|---|---|---|---|
| Mức ưu tiên test (test priority) | Test case nào cần chạy trước? | Test case, test suite hoặc hoạt động kiểm thử | Khi lập kế hoạch, sắp xếp và điều chỉnh thứ tự chạy |
| Mức độ nghiêm trọng của lỗi (defect severity) | Lỗi gây hậu quả nặng đến đâu? | Tác động của lỗi đã được quan sát hoặc xác nhận | Khi phân loại và đánh giá defect |
| Mức ưu tiên sửa lỗi (defect priority) | Lỗi nào cần được sửa trước và khi nào? | Nhu cầu xử lý defect theo kế hoạch phát hành và hoạt động | Khi triage, lập backlog và quyết định sửa lỗi |

Có thể nhớ bằng ba cách diễn đạt:

- **Test priority** hướng đến thứ tự kiểm tra.
- **Severity** hướng đến mức độ tác động của lỗi.
- **Defect priority** hướng đến thứ tự xử lý lỗi.

Ví dụ, trước khi chạy kiểm thử thanh toán, nhóm xếp test case kiểm tra tính đúng đắn của số tiền phải trả ở mức ưu tiên cao vì lỗi có thể ảnh hưởng trực tiếp đến giao dịch. Nếu test case chạy thành công, không có defect nào được tạo ra và cũng không có severity để gán cho lần chạy đó. Nếu một test case khác phát hiện lỗi làm lộ dữ liệu của khách hàng, lỗi đó có thể có severity rất cao dù test case ban đầu được xếp ưu tiên thấp. Nhóm sau đó quyết định defect cần sửa ngay hay có thể đưa vào kế hoạch sửa tiếp theo; quyết định này là defect priority.

## 2. Mức ưu tiên test (test priority)

Mức ưu tiên test thể hiện tầm quan trọng tương đối của một test case trong kế hoạch kiểm thử. Nó giúp nhóm quyết định nên chạy trường hợp nào trước, trường hợp nào cần bảo đảm chạy trong vòng kiểm thử hiện tại và trường hợp nào có thể thực hiện sau nếu nguồn lực cho phép.

Mức ưu tiên không mô tả kết quả test đã chạy. Nó là quyết định lập kế hoạch dựa trên rủi ro, mục tiêu phát hành và nguồn lực.

### 2.1. Những yếu tố dùng để xếp ưu tiên

Khi đánh giá một test case, có thể xem xét các yếu tố sau:

- **Tác động nghiệp vụ nếu hành vi sai:** chức năng liên quan đến tiền, dữ liệu quan trọng, quyền truy cập, tuân thủ hoặc luồng vận hành cốt lõi thường cần được kiểm tra sớm.
- **Khả năng xảy ra lỗi:** phần vừa thay đổi, logic phức tạp, nhiều nhánh, nhiều tích hợp hoặc từng có lỗi thường cần ưu tiên hơn.
- **Phạm vi ảnh hưởng:** lỗi có thể tác động đến một người dùng, một nhóm khách hàng hay phần lớn hệ thống.
- **Mức độ phụ thuộc:** test case kiểm tra thành phần nền tảng hoặc luồng mà nhiều chức năng khác phụ thuộc có thể cần chạy sớm.
- **Khả năng phát hiện và khắc phục sớm:** chạy sớm giúp tìm lỗi trước khi chúng lan sang các bước tích hợp hoặc phát hành tiếp theo.
- **Mục tiêu và thời hạn:** tiêu chí chấp nhận bắt buộc, cam kết phát hành và điều kiện nghiệm thu có thể quyết định test nào phải hoàn tất trước.
- **Chi phí và thời gian thực thi:** khi thời gian giới hạn, nhóm cần cân bằng độ bao phủ, khả năng phát hiện lỗi và nguồn lực.

Không nên xếp ưu tiên chỉ dựa vào tên chức năng hoặc cảm nhận rằng một test case “có vẻ quan trọng”. Cần ghi lại lý do gắn với yêu cầu, rủi ro và phạm vi thay đổi để người khác hiểu được quyết định.

### 2.2. Ví dụ thang ưu tiên test

Một dự án có thể dùng ba mức như sau. Tên mức và tiêu chí cần được thống nhất trong nhóm; đây là ví dụ, không phải chuẩn bắt buộc cho mọi tổ chức.

| Mức | Ý nghĩa | Cách sử dụng thường gặp |
|---|---|---|
| P1 – Cao | Rủi ro hoặc tầm quan trọng rất cao; cần chạy sớm và thường là điều kiện của vòng kiểm thử/phát hành | Luồng nghiệp vụ cốt lõi, quyền truy cập, giao dịch, dữ liệu quan trọng, thay đổi có phạm vi ảnh hưởng rộng |
| P2 – Trung bình | Cần kiểm tra trong phạm vi phù hợp, sau nhóm P1 hoặc theo lịch của tính năng | Nhánh nghiệp vụ thông dụng, tích hợp ít rủi ro hơn, trường hợp thay đổi có ảnh hưởng giới hạn |
| P3 – Thấp | Có thể chạy sau khi các trường hợp quan trọng đã được bảo đảm hoặc trong vòng kiểm thử mở rộng | Biến thể ít dùng, tình huống hiếm và có tác động thấp hơn, kiểm tra trình bày không ảnh hưởng luồng chính |

P1 không có nghĩa là test case chắc chắn thất bại. Nó có nghĩa là nhóm cần có bằng chứng kiểm thử cho hành vi đó sớm hơn. P3 cũng không có nghĩa là test case vô ích; nó có thể cần thiết cho độ bao phủ đầy đủ, nhưng ít cấp thiết hơn trong một cửa sổ thời gian ngắn.

### 2.3. Ưu tiên test có thể thay đổi

Test priority không nhất thiết cố định trong suốt dự án. Một test case từng ở P3 có thể được nâng lên P1 khi:

- Một thay đổi mới ảnh hưởng trực tiếp đến chức năng đó.
- Lỗi tương tự vừa được phát hiện ở môi trường production.
- Một tích hợp bên ngoài thay đổi hợp đồng hoặc cấu hình.
- Có dữ liệu mới cho thấy một nhóm người dùng đang gặp sự cố.
- Một yêu cầu pháp lý hoặc tiêu chí phát hành mới làm tăng mức quan trọng.

Ngược lại, khi rủi ro giảm, một thành phần ổn định và đã có bằng chứng tốt có thể được giảm tần suất chạy trong một số vòng kiểm thử. Việc thay đổi ưu tiên nên có lý do và được cập nhật trong kế hoạch hoặc hệ thống quản lý test.

## 3. Mức độ nghiêm trọng của lỗi (defect severity)

Severity mô tả mức độ tác động của một lỗi đến hệ thống hoặc người sử dụng. Đây là đánh giá về hậu quả của hành vi sai đã được quan sát, dựa trên bằng chứng và phạm vi ảnh hưởng.

Severity thường tập trung vào các câu hỏi:

- Chức năng cốt lõi có bị hỏng hoặc không thể sử dụng không?
- Có mất mát, sai lệch hoặc lộ dữ liệu không?
- Có ảnh hưởng đến tiền, giao dịch hoặc tài nguyên quan trọng không?
- Bao nhiêu người dùng, quy trình hoặc thành phần bị ảnh hưởng?
- Có cách thay thế an toàn để tiếp tục công việc không?
- Lỗi có làm hệ thống ngừng hoạt động, mất tính toàn vẹn hoặc vi phạm yêu cầu bắt buộc không?

Severity không nên được quyết định chỉ theo mức độ khó chịu của người báo lỗi hoặc độ dễ tái hiện. Một lỗi hiếm khi xảy ra vẫn có thể nghiêm trọng nếu hậu quả rất lớn. Một lỗi xuất hiện thường xuyên có thể có severity thấp hơn nếu chỉ ảnh hưởng một chi tiết trình bày và không làm sai dữ liệu hay cản trở nghiệp vụ.

### 3.1. Ví dụ thang severity

Dự án có thể dùng bốn mức minh họa:

| Mức | Tác động | Ví dụ |
|---|---|---|
| S1 – Critical | Hệ thống hoặc chức năng cốt lõi không thể vận hành; mất dữ liệu nghiêm trọng, truy cập trái phép hoặc hậu quả rất lớn | Người dùng có thể xem dữ liệu riêng tư của tài khoản khác; giao dịch bị ghi nhận sai trên diện rộng |
| S2 – High | Chức năng quan trọng bị hỏng hoặc kết quả nghiệp vụ sai đáng kể; nhiều người dùng bị ảnh hưởng; chưa có cách thay thế phù hợp | Không thể hoàn tất thanh toán cho một phương thức được hỗ trợ; đơn hàng bị tính sai tổng tiền |
| S3 – Medium | Một phần chức năng bị ảnh hưởng nhưng luồng chính còn hoạt động hoặc có cách thay thế tạm thời | Bộ lọc tìm kiếm cho kết quả thiếu trong một điều kiện cụ thể; người dùng phải thao tác thêm để hoàn thành công việc |
| S4 – Low | Tác động nhỏ, chủ yếu về nội dung hoặc trình bày, không làm sai nghiệp vụ chính | Sai khoảng cách hoặc căn lề ở một nhãn trong màn hình ít dùng |

Tên mức, số lượng mức và tiêu chí cụ thể tùy thuộc quy ước của dự án. Một số tổ chức dùng Blocker, Critical, Major, Minor hoặc một hệ thống khác. Không nên mặc định S1 luôn có cùng ý nghĩa giữa các tổ chức nếu chưa đọc quy định phân loại của nhóm.

### 3.2. Đánh giá severity dựa trên bằng chứng

Khi phát hiện lỗi, cần ghi rõ:

- Điều kiện và dữ liệu làm phát sinh lỗi.
- Hành vi thực tế và hành vi mong đợi.
- Phạm vi người dùng hoặc thành phần bị ảnh hưởng.
- Mức độ mất mát hoặc sai lệch dữ liệu.
- Khả năng tiếp tục công việc và phương án thay thế.
- Tính bảo mật, toàn vẹn và sẵn sàng của hệ thống.
- Tần suất hoặc điều kiện tái hiện nếu đã xác định.

Không nên nâng severity chỉ vì lỗi khó sửa về mặt kỹ thuật. Độ phức tạp sửa chữa là thông tin hữu ích cho lập kế hoạch nhưng không trực tiếp đo hậu quả đối với người dùng. Tương tự, một lỗi có thể dễ tái hiện nhưng chỉ ảnh hưởng nhỏ; khả năng tái hiện không tự động làm nó thành Critical.

## 4. Mức ưu tiên sửa lỗi (defect priority)

Sau khi đánh giá severity, nhóm cần quyết định khi nào phải xử lý defect. Đây là defect priority. Nó thể hiện tính cấp thiết của việc sửa lỗi theo bối cảnh sản phẩm, lịch phát hành, cam kết với khách hàng, rủi ro còn lại và nguồn lực.

Một defect có severity cao thường cần ưu tiên sửa cao, nhưng hai giá trị không phải lúc nào cũng trùng nhau. Ví dụ, một lỗi nghiêm trọng chỉ xuất hiện trong một tính năng chưa được bật và có thể bị vô hiệu hóa hoàn toàn có thể được xử lý theo kế hoạch khác với lỗi nghiêm trọng đang ảnh hưởng đến toàn bộ khách hàng. Việc thay đổi ưu tiên sửa phải dựa trên đánh giá rủi ro được ghi nhận, không được dùng để che giấu mức tác động thực tế.

### 4.1. Những yếu tố ảnh hưởng đến defect priority

- Mức severity và hậu quả nếu tiếp tục để lỗi tồn tại.
- Số người dùng hoặc khách hàng đang chịu ảnh hưởng.
- Có phương án tạm thời an toàn hay không.
- Lỗi có chặn phát hành hoặc vi phạm tiêu chí nghiệm thu không.
- Thời điểm lỗi xuất hiện và thay đổi nào gây ra lỗi.
- Mức độ phụ thuộc của các nhóm hoặc chức năng khác.
- Chi phí, thời gian và rủi ro của bản sửa.
- Khả năng triển khai bản sửa và xác minh hồi quy.

### 4.2. Ví dụ thang defect priority

| Mức | Ý nghĩa | Cách xử lý thường gặp |
|---|---|---|
| P1 – Immediate | Cần xử lý ngay; có thể chặn phát hành hoặc cần biện pháp giảm thiểu khẩn cấp | Điều phối người xử lý, đánh giá ảnh hưởng và xác minh bản sửa ưu tiên |
| P2 – High | Cần sửa trong chu kỳ gần nhất hoặc trước mốc phát hành đã thống nhất | Đưa vào kế hoạch sprint/release với người phụ trách và hạn xử lý |
| P3 – Normal | Có thể lên lịch theo thứ tự backlog và nguồn lực | Theo dõi trong backlog, xử lý khi phù hợp |
| P4 – Low | Chưa cấp thiết; có thể cân nhắc cùng các cải tiến khác | Giữ lại để xem xét hoặc xử lý khi có thay đổi liên quan |

Các mức này cũng là ví dụ. Nếu dự án dùng P1 cho test priority và cũng dùng P1 cho defect priority, cần ghi rõ trường đang nói đến để tránh hiểu nhầm. Có thể dùng tiền tố khác nhau như TP1 cho test priority và DP1 cho defect priority nếu công cụ không tách trường.

## 5. Vì sao ba khái niệm không thể thay thế nhau?

Điểm khác biệt nằm ở đối tượng và câu hỏi mà mỗi thước đo phục vụ.

| Tình huống | Test priority | Defect severity | Defect priority |
|---|---|---|---|
| Trước khi chạy test | Có thể đã xác định | Chưa có defect để đánh giá | Chưa có defect để triage |
| Test case quan trọng chạy thành công | Vẫn có thể là P1 | Không áp dụng cho lần chạy thành công | Không áp dụng |
| Test case ít ưu tiên phát hiện lỗi rò rỉ dữ liệu | Vẫn là P3 theo kế hoạch ban đầu, trừ khi kế hoạch test được cập nhật | Có thể là S1 | Có thể là P1 |
| Lỗi giao diện nhỏ ở trang ít dùng | Test case tương ứng có thể là P3 | Có thể là S4 | Có thể là P4 |
| Lỗi chặn một đợt demo sắp diễn ra nhưng tác động giới hạn | Test case kiểm tra luồng demo có thể được nâng ưu tiên | Severity phản ánh tác động thực tế, không tự tăng chỉ vì demo gần đến | Có thể được nâng lên P1 hoặc P2 do thời hạn |

Một ví dụ khác: nhóm chuẩn bị phát hành thay đổi tính phí vận chuyển. Test case kiểm tra tổng tiền và phí vận chuyển được xếp P1 vì đây là phần vừa thay đổi, có thể tác động trực tiếp đến số tiền khách hàng phải trả. Nếu test pass, test priority vẫn là P1 và không có severity. Trong cùng đợt, một test case P3 về cách hiển thị tên khu vực giao hàng phát hiện một lỗi làm lộ địa chỉ của người khác. Test priority ban đầu không dự báo chính xác severity của mọi lỗi mà test có thể tìm thấy. Khi có bằng chứng về rò rỉ dữ liệu, severity được đánh giá theo hậu quả và defect priority được quyết định theo nhu cầu xử lý khẩn cấp.

## 6. Mối quan hệ giữa ưu tiên test, rủi ro và severity

Test priority thường được hình thành trước khi biết lỗi cụ thể sẽ xảy ra. Vì vậy, nó dựa trên **rủi ro**: khả năng một hành vi sai xảy ra kết hợp với hậu quả nếu nó xảy ra. Severity được đánh giá sau khi có lỗi và mô tả tác động thực tế của lỗi đó. Defect priority dùng severity cùng bối cảnh vận hành để quyết định hành động sửa.

Có thể mô tả dòng suy luận như sau:

~~~mermaid
flowchart TD
    A["Yêu cầu, thay đổi và bối cảnh"] --> B["Đánh giá rủi ro"]
    B --> C["Xếp test priority"]
    C --> D["Thiết kế và thực thi test"]
    D --> E{"Có defect?"}
    E -->|Không| F["Ghi nhận kết quả kiểm thử"]
    E -->|Có| G["Thu thập bằng chứng và đánh giá severity"]
    G --> H["Triage: đánh giá defect priority"]
    H --> I["Sửa lỗi, retest và kiểm thử hồi quy"]
    I --> J["Cập nhật rủi ro và test priority nếu cần"]
~~~

Ví dụ, một thay đổi ở cơ chế xác thực có thể làm tăng khả năng lỗi phân quyền. Nhóm nâng test priority cho các trường hợp truy cập theo vai trò, truy cập tài nguyên của người khác và hết hạn phiên. Nếu phát hiện một lỗi cho phép truy cập trái phép, severity được xác định theo phạm vi dữ liệu và quyền bị vi phạm. Defect priority được quyết định dựa trên mức phơi nhiễm, người dùng bị ảnh hưởng, khả năng giảm thiểu và kế hoạch phát hành. Sau khi sửa, test case liên quan và các trường hợp hồi quy có thể tiếp tục giữ ưu tiên cao vì rủi ro của khu vực đó vẫn đáng chú ý.

Không nên biến test priority thành dự đoán severity. Một test case P1 có thể phát hiện lỗi S4; một test case P3 có thể phát hiện lỗi S1. Điều này không có nghĩa việc xếp ưu tiên test ban đầu sai: test priority là quyết định trước khi biết kết quả, còn severity là đánh giá dựa trên defect đã được phát hiện.

## 7. Ví dụ thực tế: hệ thống đặt hàng và thanh toán

Giả sử một hệ thống bán hàng có các chức năng tạo đơn, thanh toán, tìm kiếm đơn và xuất báo cáo. Nhóm đang chuẩn bị kiểm thử hồi quy trước phát hành.

### 7.1. Xếp test priority trước khi chạy

| Test case | Mục tiêu | Rủi ro nếu lỗi | Test priority | Lý do |
|---|---|---|---|---|
| TC-PAY-01 | Tính tổng tiền phải thanh toán | Khách bị thu thừa hoặc thiếu tiền | P1 | Tác động tài chính và liên quan luồng cốt lõi |
| TC-AUTH-02 | Người dùng không xem được đơn của tài khoản khác | Lộ dữ liệu riêng tư | P1 | Tác động bảo mật và quyền riêng tư |
| TC-ORD-03 | Giữ tồn kho khi tạo đơn | Bán vượt số lượng có thể cung cấp | P1 | Ảnh hưởng dữ liệu tồn kho và cam kết đơn hàng |
| TC-ORD-04 | Hủy đơn đang chờ thanh toán | Trạng thái và tồn kho không nhất quán | P2 | Ảnh hưởng một nhánh nghiệp vụ quan trọng |
| TC-SEARCH-05 | Lọc đơn theo tên người nhận | Khó tìm một số đơn | P2 | Có ảnh hưởng vận hành nhưng còn cách tìm khác |
| TC-REPORT-06 | Căn lề tiêu đề báo cáo | Hiển thị chưa đẹp | P3 | Tác động trình bày, không làm sai dữ liệu |

Các mức ưu tiên này được xác định trước khi thực thi. Chúng giúp nhóm chọn thứ tự chạy khi thời gian có hạn. Sau khi chạy, mỗi test case sẽ có trạng thái pass, fail, blocked hoặc not run theo kết quả thực tế.

### 7.2. Severity của các defect được phát hiện

Giả sử các lần chạy phát hiện các lỗi sau:

| Defect | Hành vi thực tế | Severity minh họa | Căn cứ |
|---|---|---|---|
| BUG-101 | Tổng tiền đôi khi bị tính cao hơn số tiền phải trả | S2 – High | Sai lệch tài chính ảnh hưởng giao dịch |
| BUG-102 | Người dùng có thể đọc địa chỉ của tài khoản khác | S1 – Critical | Vi phạm quyền truy cập và lộ dữ liệu cá nhân |
| BUG-103 | Bộ lọc tên người nhận không phân biệt đúng một số dấu tiếng Việt | S3 – Medium | Một phần chức năng tìm kiếm bị ảnh hưởng, còn cách tìm theo mã đơn |
| BUG-104 | Tiêu đề báo cáo bị lệch trên một kích thước màn hình | S4 – Low | Lỗi trình bày, không làm sai nội dung báo cáo |

BUG-102 có thể được phát hiện từ TC-AUTH-02 vốn đã P1. Tuy nhiên, nếu một test case P3 khác tình cờ phát hiện cùng lỗi, severity của BUG-102 vẫn phải dựa trên hậu quả rò rỉ dữ liệu, không phụ thuộc test case đã tìm thấy nó có mức ưu tiên nào.

### 7.3. Defect priority khi lập kế hoạch sửa

| Defect | Severity | Bối cảnh | Defect priority minh họa |
|---|---|---|---|
| BUG-101 | S2 – High | Ảnh hưởng giao dịch đang diễn ra; cần sửa trước khi phát hành | P1 – Immediate |
| BUG-102 | S1 – Critical | Dữ liệu cá nhân có thể bị truy cập trái phép; cần giảm thiểu và sửa khẩn cấp | P1 – Immediate |
| BUG-103 | S3 – Medium | Có cách tìm thay thế; có thể lên lịch trong chu kỳ gần | P3 – Normal |
| BUG-104 | S4 – Low | Lỗi trình bày ở báo cáo ít dùng; chưa ảnh hưởng tiêu chí phát hành | P4 – Low |

Bảng này minh họa rằng severity và defect priority có quan hệ nhưng không phải cùng một con số. BUG-101 có thể được ưu tiên sửa ngay do đang ảnh hưởng trực tiếp đến giao dịch và là điều kiện phát hành. BUG-103 có thể được lên lịch sau vì có cách thay thế. Nếu bối cảnh thay đổi, ví dụ báo cáo trở thành tài liệu pháp lý bắt buộc phải xuất đúng định dạng vào ngày hôm sau, defect priority của BUG-104 có thể tăng dù severity về mặt trình bày vẫn thấp.

## 8. Ma trận đọc kết quả mà không nhầm lẫn

Khi review báo cáo kiểm thử, hãy đọc các trường theo đúng đối tượng:

| Trường | Giá trị ví dụ | Cách diễn giải đúng |
|---|---|---|
| Test ID | TC-PAY-01 | Định danh trường hợp kiểm thử |
| Test priority | P1 | Cần thực hiện sớm theo kế hoạch |
| Execution status | Fail | Lần chạy không đáp ứng kỳ vọng |
| Defect ID | BUG-101 | Lỗi được ghi nhận từ bằng chứng |
| Defect severity | S2 | Hậu quả của lỗi ở mức High theo quy ước dự án |
| Defect priority | P1 | Cần xử lý ngay theo triage |

Không nên đọc một giá trị P1 đơn lẻ mà không biết nó thuộc trường nào. Một công cụ quản lý kiểm thử có thể dùng từ Priority cho test case; hệ thống quản lý lỗi cũng có trường Priority riêng. Khi xuất báo cáo hoặc trao đổi giữa các nhóm, cần ghi rõ “test priority” hay “defect priority”, đồng thời tách severity thành trường riêng.

Nếu hệ thống chỉ có một trường Priority dùng chung, nhóm nên thống nhất quy tắc đặt tên hoặc cách lưu để tránh việc một người gán P1 cho test case, người khác hiểu đó là mức khẩn cấp sửa defect. Có thể bổ sung tiền tố TP, DP và S trong báo cáo hoặc tài liệu quy ước.

## 9. Cách tổ chức buổi triage defect

Một buổi triage tốt tách việc xác minh lỗi, đánh giá tác động và quyết định thời điểm xử lý.

1. **Xác nhận lỗi có thể tái hiện.** Kiểm tra bước thực hiện, dữ liệu, môi trường, phiên bản và bằng chứng. Nếu chưa đủ thông tin, ghi trạng thái cần điều tra thay vì vội gán severity.
2. **Mô tả hành vi sai.** Nêu rõ kết quả mong đợi và kết quả thực tế, liên kết với yêu cầu và test case.
3. **Đánh giá severity.** Xem hậu quả, phạm vi người dùng, dữ liệu, bảo mật, tính sẵn sàng và khả năng có phương án thay thế.
4. **Quyết định defect priority.** Cân nhắc thời hạn, cam kết phát hành, khả năng giảm thiểu, chi phí sửa và rủi ro nếu trì hoãn.
5. **Giao người phụ trách và điều kiện hoàn tất.** Ghi người xử lý, mốc dự kiến, cách retest và các test hồi quy cần chạy.
6. **Cập nhật kế hoạch kiểm thử.** Nếu lỗi cho thấy một khu vực có rủi ro cao hơn dự kiến, xem xét nâng test priority cho các trường hợp liên quan.

Không nên hạ severity chỉ để tránh chặn phát hành hoặc nâng severity chỉ để buộc một nhóm xử lý nhanh. Severity cần phản ánh tác động. Nếu cần đẩy nhanh việc xử lý vì thời hạn kinh doanh, hãy thể hiện điều đó ở defect priority và ghi rõ lý do.

## 10. Những nhầm lẫn thường gặp

| Nhầm lẫn | Vì sao sai | Cách hiểu đúng |
|---|---|---|
| Test priority cao nghĩa là lỗi sẽ nghiêm trọng | Test priority được xác định trước khi biết kết quả chạy | Nó chỉ cho biết cần kiểm tra sớm theo rủi ro |
| Test priority thấp thì lỗi phát hiện được cũng nhẹ | Mức ưu tiên của test không giới hạn hậu quả mà test có thể phát hiện | Đánh giá severity độc lập theo bằng chứng |
| Severity cao luôn đồng nghĩa phải sửa ngay trong mọi tình huống | Severity mô tả tác động; thời điểm sửa còn phụ thuộc khả năng giảm thiểu và bối cảnh phát hành | Dùng defect priority để quyết định tính cấp thiết, ghi rõ lý do |
| Lỗi khó tái hiện luôn có severity thấp | Tần suất tái hiện không phản ánh đầy đủ hậu quả | Đánh giá cả tác động tiềm ẩn và điều kiện xảy ra |
| Lỗi giao diện luôn có severity thấp | Một giao diện có thể làm lộ dữ liệu hoặc khiến người dùng xác nhận sai giao dịch | Đánh giá hậu quả nghiệp vụ và bảo mật, không chỉ loại thành phần |
| P1 có cùng nghĩa ở mọi dự án | Mỗi nhóm có thể định nghĩa thang đo khác nhau | Thống nhất tiêu chí và ghi rõ trường đang nói đến |
| Gán severity và priority một lần rồi giữ nguyên | Bối cảnh và bằng chứng có thể thay đổi | Rà soát lại khi có thông tin mới hoặc phạm vi ảnh hưởng thay đổi |

## 11. Mẫu ghi nhận và tiêu chí sử dụng

Để tránh nhầm lẫn, mỗi test case và defect nên có trường riêng.

**Thông tin test case**

| Trường | Nội dung |
|---|---|
| Test Case ID | Mã định danh |
| Requirement / Risk | Yêu cầu và rủi ro được bao phủ |
| Test Priority | Mức ưu tiên thực hiện và lý do |
| Preconditions / Data | Tiền điều kiện và dữ liệu |
| Expected Result | Kết quả mong đợi |
| Execution Status | Pass, Fail, Blocked hoặc Not run |
| Evidence | Log, ảnh, dữ liệu hoặc kết quả truy vấn |

**Thông tin defect**

| Trường | Nội dung |
|---|---|
| Defect ID | Mã định danh lỗi |
| Related Test Case | Test case phát hiện hoặc xác minh lỗi |
| Actual / Expected | Hành vi thực tế và mong đợi |
| Scope / Impact | Phạm vi và hậu quả |
| Severity | Mức độ nghiêm trọng cùng căn cứ |
| Defect Priority | Mức cấp thiết sửa cùng lý do |
| Workaround | Phương án tạm thời nếu có |
| Owner / Target | Người phụ trách và mốc xử lý |
| Retest / Regression | Cách xác minh bản sửa và kiểm thử liên quan |

Một test case có thể liên kết đến nhiều defect qua các lần chạy khác nhau; một defect cũng có thể được phát hiện bởi nhiều test case. Giữ liên kết này giúp truy ngược từ lỗi về điều kiện kiểm thử và yêu cầu nguồn, đồng thời giúp nhóm chọn đúng bộ hồi quy sau khi sửa.

## 12. Checklist rà soát

**Khi xếp test priority**
- Đã gắn test case với yêu cầu, thay đổi và rủi ro cụ thể chưa?
- Đã cân nhắc tác động, khả năng xảy ra, phạm vi ảnh hưởng và phụ thuộc chưa?
- Đã xác định trường hợp nào phải chạy trước mốc phát hành chưa?
- Lý do xếp P1/P2/P3 có được ghi lại và có thể xem xét lại không?

**Khi đánh giá severity**
- Có bằng chứng về kết quả thực tế và kết quả mong đợi không?
- Đã xem xét tác động đến chức năng, dữ liệu, bảo mật và người dùng chưa?
- Đã đánh giá phạm vi ảnh hưởng và phương án thay thế chưa?
- Severity phản ánh hậu quả thay vì mức độ khó sửa hoặc áp lực thời hạn chưa?

**Khi quyết định defect priority**
- Đã xem xét severity, thời hạn phát hành và người dùng đang bị ảnh hưởng chưa?
- Có biện pháp giảm thiểu an toàn trong thời gian chờ sửa không?
- Đã ghi lý do nếu defect priority khác với mức severity dự kiến chưa?
- Đã xác định người phụ trách, thời hạn và test cần retest/hồi quy chưa?

**Khi báo cáo**
- Test priority, execution status, severity và defect priority có được lưu thành các trường riêng không?
- Các nhãn P1/P2/P3 có định nghĩa thống nhất trong dự án không?
- Báo cáo có liên kết test case, defect, yêu cầu và bằng chứng không?
- Các mức ưu tiên có được cập nhật khi rủi ro hoặc bối cảnh thay đổi không?

## 13. Kết luận

Mức ưu tiên test quyết định thứ tự thực hiện kiểm thử dựa trên rủi ro và mục tiêu của dự án. Severity đánh giá hậu quả của lỗi đã được phát hiện. Defect priority quyết định mức cấp thiết của việc sửa lỗi trong bối cảnh vận hành và phát hành.

Tách ba khái niệm giúp nhóm tránh suy luận sai từ một test case sang hậu quả của defect, hoặc từ severity sang lịch sửa lỗi. Khi mỗi quyết định có tiêu chí, bằng chứng và lý do riêng, nhóm có thể phân bổ thời gian kiểm thử hợp lý, đánh giá lỗi nhất quán và bảo vệ các mục tiêu chất lượng quan trọng của sản phẩm.
