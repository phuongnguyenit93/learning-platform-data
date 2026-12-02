# Checklist rà soát một module Java

Một module Java có thể không có lỗi phân quyền rõ ràng nhưng vẫn gây rủi ro quyền riêng tư: trả thêm trường trong JSON, ghi dữ liệu cá nhân vào log, phát sự kiện chứa toàn bộ hồ sơ hoặc giữ dữ liệu phân tích vô thời hạn. Vì vậy, rà soát quyền riêng tư phải đi từ mục đích và luồng dữ liệu đến mã nguồn, cấu hình, cách vận hành và trải nghiệm của cá nhân.

Trong bài này, “module” là một thành phần nghiệp vụ hoặc nhóm chức năng của ứng dụng Java, chẳng hạn quản lý hồ sơ, tiến độ học, thông báo hoặc báo cáo. Checklist không phụ thuộc vào việc ứng dụng có dùng Java Platform Module System hay một framework cụ thể. Các ví dụ gần với ứng dụng dịch vụ thông thường; khi dùng Spring, Jakarta, JPA hoặc thư viện khác, cần điều chỉnh theo phiên bản và kiến trúc thực tế.

Mục tiêu rà soát là xác định module có xử lý dữ liệu cá nhân đúng mục đích, thu thập vừa đủ, minh bạch, giới hạn chia sẻ, hỗ trợ quyền của cá nhân và thực thi thời hạn lưu giữ hay không. Đây là một cách áp dụng Privacy by Design vào công việc kỹ thuật; việc rà soát không thay thế đánh giá nghĩa vụ pháp lý theo bối cảnh cụ thể.

## 1. Cách sử dụng checklist

Mỗi hạng mục được đánh dấu bằng một trong bốn trạng thái:

| Trạng thái | Cách dùng |
| --- | --- |
| Đạt | Có bằng chứng phù hợp với phạm vi đang rà soát |
| Chưa đạt | Có thiếu sót hoặc kiểm tra cho kết quả không đáp ứng |
| Chưa xác minh | Chưa đủ thông tin hoặc chưa thử được hành vi cần kiểm tra |
| Không áp dụng | Có lý do cụ thể cho phạm vi này, không chỉ để trống |

Không coi “chưa thấy lỗi” là “đạt”. Một chú thích trong mã hoặc tài liệu nói rằng dữ liệu được xóa không đủ nếu tác vụ xóa chưa hoạt động trong môi trường triển khai. Tương tự, trạng thái “không áp dụng” cho chức năng chia sẻ chỉ hợp lý khi đã kiểm tra rằng module không gửi dữ liệu qua API khác, sự kiện, log hoặc nhà cung cấp.

Với mỗi điểm chưa đạt, ghi: kịch bản tổn hại, phạm vi ảnh hưởng, người phụ trách, cách khắc phục, bằng chứng cần có và mốc xử lý. Những điểm ảnh hưởng nghiêm trọng đến điều kiện xử lý, quyền truy cập hoặc khả năng thực hiện quyền của cá nhân cần được giải quyết hoặc nâng cấp quyết định trước khi mở xử lý tương ứng.

## 2. Chốt phạm vi và mục đích trước khi đọc mã

Một bản rà soát nên bắt đầu bằng vài câu mô tả module làm gì và vì sao cần dữ liệu cá nhân. Ví dụ:

> Module tiến độ học lưu trạng thái hoàn thành để người học tiếp tục khóa học và xem tiến độ của mình. Báo cáo cho người quản lý là một luồng sử dụng riêng, có phạm vi dữ liệu và quyền truy cập được xác định.

Mô tả này tốt hơn “module quản lý dữ liệu người dùng”, vì nó cho phép hỏi trường nào thực sự cần và luồng sử dụng nào nằm ngoài mục đích ban đầu.

| Hạng mục cần kiểm tra | Bằng chứng có thể dùng |
| --- | --- |
| Mục đích của từng hoạt động xử lý đã rõ và không chỉ là “để cải thiện dịch vụ” | Mô tả chức năng, quyết định sản phẩm, danh sách mục đích |
| Các điều kiện xử lý và yêu cầu áp dụng đã được người phụ trách phù hợp xác định | Hồ sơ quyết định và các yêu cầu chuyển thành tiêu chí kỹ thuật |
| Đã liệt kê người có dữ liệu được xử lý, kể cả người không trực tiếp đăng nhập | Bản đồ chủ thể và nguồn dữ liệu |
| Đã nhận diện dữ liệu trực tiếp, dữ liệu phát sinh và dữ liệu suy luận | Danh mục trường, phép tính và đầu ra phân tích |
| Đã xem xét quan hệ quyền lực, nhóm người dễ bị bất lợi và khả năng từ chối thực tế | Đánh giá tình huống sử dụng, thiết kế lựa chọn |
| Đã đánh giá xem thay đổi có cần đánh giá tác động quyền riêng tư sâu hơn không | Kết quả sàng lọc, người quyết định, lý do và việc cần làm |

Không suy ra điều kiện xử lý chỉ từ tên trường `consent` trong cơ sở dữ liệu. Một cờ kỹ thuật không giải thích được mục đích, nội dung lựa chọn, ai đưa ra lựa chọn và lựa chọn đó có được áp dụng đúng hay không.

## 3. Lập bản đồ dữ liệu xuyên qua module

Đừng chỉ đọc entity chính. Hãy theo một bản ghi từ điểm vào đến điểm cuối của vòng đời, bao gồm cả các bản sao phụ.

```text
Biểu mẫu / API / nguồn nhập
            |
            v
   Controller -> Service -> Repository -> Cơ sở dữ liệu
                    |
                    +--> Sự kiện -> Hàng đợi -> Consumer
                    +--> Log / trace / giám sát lỗi
                    +--> Bộ nhớ đệm / chỉ mục tìm kiếm
                    +--> Báo cáo / tệp xuất / đối tác
                    +--> Kho phân tích / bản sao lưu
```

Sơ đồ chỉ là khung kiểm tra; một hệ thống cụ thể có thể có nhiều hoặc ít nhánh hơn. Mỗi nhánh cần chỉ rõ dữ liệu gì đi qua, mục đích gì, ai truy cập và khi nào dữ liệu được loại bỏ.

| Hạng mục cần kiểm tra | Bằng chứng có thể dùng |
| --- | --- |
| Đã liệt kê nguồn nhập qua API, tác vụ định kỳ, quản trị, tệp và đồng bộ | Danh sách điểm vào và cấu hình tác vụ |
| Mỗi trường cá nhân có mục đích và nơi lưu tương ứng | Ma trận trường dữ liệu – mục đích – kho lưu |
| Dữ liệu suy luận, thuộc tính tính toán và đầu ra thống kê được đưa vào phạm vi | Mã biến đổi và lược đồ đầu ra |
| Cache, chỉ mục, kho tệp, hàng đợi và log được tính là nơi có thể chứa dữ liệu | Sơ đồ triển khai, cấu hình và mẫu dữ liệu đã kiểm soát |
| Có cách xác định các bản ghi liên quan khi sửa hoặc xóa dữ liệu của một người | Bản đồ định danh và quan hệ giữa các hệ thống |
| Mỗi nơi lưu có người chịu trách nhiệm và thời hạn hoặc điều kiện kết thúc lưu | Danh mục tài sản dữ liệu và quy tắc lưu giữ |

Mã định danh nội bộ, địa chỉ IP hoặc mã thiết bị có thể liên quan đến cá nhân khi cho phép liên kết hoặc nhận diện trong bối cảnh sử dụng. Không tự loại chúng khỏi danh mục chỉ vì không chứa tên hoặc email.

## 4. Rà soát DTO, API và hợp đồng dữ liệu

### 4.1. Thu thập đúng những gì cần thiết

Kiểm tra cả biểu mẫu lẫn API. Giao diện có thể ẩn một trường nhưng API vẫn nhận và lưu trường đó. Một dịch vụ cũng có thể tự thêm vị trí, thông tin thiết bị hoặc dữ liệu suy luận mà người dùng không trực tiếp nhập.

| Hạng mục cần kiểm tra | Bằng chứng có thể dùng |
| --- | --- |
| Request DTO chỉ nhận các trường cần cho thao tác và mục đích đó | DTO, tài liệu API và đối chiếu với mục đích |
| Các trường không cần thiết đã được loại bỏ hoặc giảm độ chi tiết | So sánh lược đồ trước và sau thay đổi |
| Dữ liệu do hệ thống quản lý như chủ sở hữu hoặc phạm vi tổ chức không bị ghi đè từ request | Mã ánh xạ và kiểm thử gửi tham số ngoài quyền |
| Các giá trị ngoài hợp đồng được xử lý rõ, không âm thầm đi vào vùng lưu mở rộng | Hành vi với thuộc tính JSON lạ, map tùy ý và trường metadata |
| Đã phân biệt trường bắt buộc cho dịch vụ với trường phục vụ mục đích tùy chọn | Thiết kế biểu mẫu và xử lý phía máy chủ |
| Query string, đường dẫn và tên tệp không chứa dữ liệu cá nhân không cần thiết | Mẫu URL, cấu hình ghi truy cập và luồng tải xuống |

Validation kiểm tra định dạng và giới hạn đầu vào; nó không chứng minh rằng trường dữ liệu cần thiết hoặc người gửi có quyền thay đổi trường đó. Một email hợp lệ vẫn có thể là dữ liệu không cần thu cho thao tác đang xét.

### 4.2. Trả về dữ liệu theo mục đích sử dụng

Trả trực tiếp entity từ controller dễ khiến cấu trúc lưu trữ trở thành hợp đồng công khai. Khi một cột mới được thêm hoặc quan hệ được nạp, trường đó có thể đi vào JSON ngoài dự kiến, tùy cách serialization được cấu hình.

Mẫu sau minh họa việc tạo đầu ra rõ ràng cho một màn hình chỉ cần số lượng bài đã hoàn thành:

```java
public final class ProgressView {
    private final int completedLessons;
    private final int totalLessons;

    public ProgressView(int completedLessons, int totalLessons) {
        this.completedLessons = completedLessons;
        this.totalLessons = totalLessons;
    }

    public int getCompletedLessons() {
        return completedLessons;
    }

    public int getTotalLessons() {
        return totalLessons;
    }
}
```

DTO này không cần chứa email, số điện thoại hoặc lịch sử truy cập từng lần. Việc kiểm tra quyền vẫn phải diễn ra trước khi lấy và trả dữ liệu; DTO nhỏ chỉ giảm phạm vi đầu ra.

| Hạng mục cần kiểm tra | Bằng chứng có thể dùng |
| --- | --- |
| Response DTO được thiết kế cho từng nhóm người nhận và mục đích | DTO, projection và mã ánh xạ |
| Không có endpoint hoặc đường xuất phụ trả entity đầy đủ ngoài ý muốn | Controller, resolver, serializer và chức năng xuất |
| Quan hệ ORM không làm xuất thêm hồ sơ liên quan | Mẫu response và kiểm thử serialization |
| Thay đổi entity không tự mở rộng dữ liệu đầu ra | Kiểm thử hợp đồng với danh sách trường được phép |
| Các thuộc tính mở rộng và thông báo lỗi không chứa dữ liệu ngoài phạm vi | Response lỗi, trường debug và metadata |
| API tài liệu hóa dữ liệu thực sự trả về, bao gồm hành vi phân trang và lọc | Đối chiếu hợp đồng với kết quả chạy |

Các annotation loại trừ trường khi serialization có thể hữu ích nhưng không nên là điểm kiểm soát duy nhất. Cần xem cả tệp xuất, sự kiện, `toString()`, thư viện ánh xạ và các đường sử dụng entity khác.

## 5. Kiểm tra phân quyền đến từng đối tượng dữ liệu

Đăng nhập thành công không đồng nghĩa được đọc mọi bản ghi. Với module có nhiều tổ chức hoặc nhóm, việc kiểm tra phải bao gồm phạm vi dữ liệu và quan hệ của người gọi với đối tượng đích.

Ví dụ minh họa cấu trúc dịch vụ:

```java
public ProgressView readProgress(Actor actor, UUID learnerId) {
    AccessScope scope = authorization.requireProgressRead(actor, learnerId);

    ProgressRow row = progressRepository
        .findWithinAuthorizedScope(scope, learnerId)
        .orElseThrow(ResourceNotFoundException::new);

    return new ProgressView(row.getCompletedLessons(), row.getTotalLessons());
}
```

`Actor`, `AccessScope` và các lớp liên quan là thành phần minh họa của ứng dụng. Chúng phải lấy thông tin danh tính từ ngữ cảnh đã xác thực; phần triển khai chính sách và truy vấn phải thực sự kiểm tra người gọi, tổ chức, đối tượng và quyền cần thiết. Chỉ đặt tên phương thức là `findWithinAuthorizedScope` không tạo ra bảo đảm bảo mật.

| Hạng mục cần kiểm tra | Bằng chứng có thể dùng |
| --- | --- |
| Kiểm tra quyền được áp dụng phía máy chủ cho đọc, sửa, xóa và xuất | Mã chính sách và các điểm gọi |
| Không lấy phạm vi tổ chức chỉ từ tham số do người dùng gửi | Nguồn xác định danh tính và phạm vi |
| Repository hoặc lớp truy vấn ràng buộc đúng phạm vi được cho phép | Truy vấn và kiểm thử dữ liệu thuộc các phạm vi khác nhau |
| Quyền được kiểm tra cho từng đối tượng, không chỉ dựa vào vai trò rộng | Trường hợp chủ sở hữu, người quản lý, hỗ trợ và quản trị |
| Endpoint quản trị, batch API và tác vụ nền không bỏ qua chính sách cần thiết | Các đường thực thi ngoài controller chính |
| Kết quả lỗi không làm lộ sự tồn tại hoặc thuộc tính của người ngoài phạm vi không cần thiết | So sánh hành vi với đối tượng có và không có quyền |
| Quyền thay đổi hoặc bị thu hồi được áp dụng ở các luồng liên quan | Kiểm thử phiên, cache quyền và tác vụ đang chờ |

Cần có kiểm thử truy cập chéo: cùng vai trò nhưng khác tổ chức; cùng tổ chức nhưng khác đối tượng được phụ trách; tài khoản bị thu hồi quyền; gọi thẳng API thay vì qua giao diện. Không chỉ kiểm tra một trường hợp hợp lệ và một người chưa đăng nhập.

## 6. Rà soát entity, ORM và tầng lưu trữ

Tầng dữ liệu ảnh hưởng trực tiếp đến khả năng giảm thu thập, giới hạn mục đích, sửa và xóa. Một thiết kế lưu tiện cho phát triển có thể khiến mọi chức năng cùng đọc một hồ sơ quá rộng.

| Hạng mục cần kiểm tra | Bằng chứng có thể dùng |
| --- | --- |
| Cột và quan hệ đang lưu đều có mục đích hiện tại, kể cả cột cũ không còn dùng | Entity, migration và danh mục trường |
| Truy vấn phục vụ màn hình hoặc báo cáo không lấy dữ liệu chi tiết không cần thiết một cách mặc định | Projection, truy vấn và dữ liệu trả về |
| `toString()`, phương thức debug hoặc mã tự sinh không đưa trường nhạy cảm vào log | Entity, DTO, cấu hình sinh mã và mẫu log |
| Cache ORM hoặc cache ứng dụng có phạm vi, thời hạn và cơ chế làm mới phù hợp | Cấu hình và kiểm thử sửa/xóa dữ liệu |
| Khóa, token và thông tin xác thực không bị quản lý như trường hồ sơ thông thường | Thiết kế lưu bí mật, cấu hình và phân quyền |
| Cơ chế bảo vệ khi lưu và truyền phù hợp với rủi ro và phạm vi truy cập | Kiến trúc, quản lý khóa và kiểm tra cấu hình |
| Migration không tạo bản sao dữ liệu cá nhân tồn tại ngoài kế hoạch | Script chuyển đổi, bảng tạm, tệp xuất và kế hoạch dọn |
| Bản sao đọc, môi trường phân tích và công cụ quản trị nằm trong phạm vi lưu giữ | Danh sách nơi nhận bản sao và quy trình xử lý |

Mã hóa là một lớp bảo vệ, không làm dữ liệu trở thành ít cần thiết hơn và không thay thế phân quyền. Tương tự, đổi tên bằng mã thường chỉ làm giảm khả năng nhận diện trực tiếp; nếu có thể liên kết lại, vẫn cần đánh giá nguy cơ và quản lý phù hợp.

Không tự xóa cột hoặc quan hệ chỉ vì có vẻ không dùng. Trước hết xác minh phụ thuộc, nghĩa vụ lưu giữ và đường dữ liệu khác; sau đó thực hiện thay đổi có kiểm soát, bao gồm dọn dữ liệu cũ ở các bản sao liên quan.

## 7. Rà soát log, trace, metric và xử lý ngoại lệ

Trong ứng dụng Java, dữ liệu thường đi vào log qua câu lệnh debug, interceptor ghi request, exception hoặc thư viện giám sát. Việc che dữ liệu ở giao diện không ngăn những đường này.

| Hạng mục cần kiểm tra | Bằng chứng có thể dùng |
| --- | --- |
| Không ghi mặc định toàn bộ request, response, cookie hoặc header xác thực | Cấu hình filter/interceptor và mẫu log |
| Thông báo lỗi không nối nguyên đầu vào cá nhân vào chuỗi | Mã ném và xử lý exception |
| Stack trace và thông báo từ tầng dữ liệu được kiểm soát trước khi gửi ra ngoài | Exception handler, hệ thống theo dõi lỗi |
| Trace và metric không dùng email, tên hoặc định danh người dùng làm nhãn tùy tiện | Quy ước nhãn và cấu hình instrumentation |
| Log kiểm toán có mục đích, trường dữ liệu, quyền đọc và thời hạn lưu rõ | Thiết kế audit và chính sách vận hành |
| Cơ chế che dữ liệu được kiểm tra với định dạng lồng nhau và lỗi đầu vào | Kiểm thử log ở đường thành công lẫn thất bại |
| Công cụ giám sát bên ngoài nhận đúng phạm vi dữ liệu được phê duyệt | Cấu hình SDK, lọc dữ liệu và hồ sơ bên nhận |

Ví dụ rủi ro:

```java
logger.info("Updating learner: {}", learnerEntity);
```

Nếu entity có `toString()` chứa hồ sơ, một thao tác cập nhật đơn giản có thể sao chép toàn bộ dữ liệu sang hệ thống log. Có thể thiết kế sự kiện vận hành theo mục đích:

```java
logger.info("progress_update completed; requestId={}", requestId);
```

Ví dụ sau chỉ minh họa việc bỏ payload cá nhân khỏi thông báo. `requestId` vẫn có thể cho phép liên kết hoạt động và cần được quản lý theo bối cảnh. Những trường hợp cần dấu vết ai tác động lên đối tượng nào nên dùng thiết kế audit có kiểm soát, thay vì ghi tùy ý vào mọi log ứng dụng.

## 8. Kiểm tra sự kiện, hàng đợi và tác vụ nền

Một module có thể bảo vệ API tốt nhưng phát một sự kiện quá rộng cho nhiều consumer. Tác vụ nền cũng có thể chạy sau khi mục đích, quyền hoặc lựa chọn của cá nhân đã thay đổi.

| Hạng mục cần kiểm tra | Bằng chứng có thể dùng |
| --- | --- |
| Payload sự kiện chỉ có thông tin consumer cần cho mục đích đã xác định | Lược đồ sự kiện và danh sách consumer |
| Không phát toàn bộ entity chỉ để thuận tiện cho bên nhận | Mã publisher và mẫu payload |
| Topic, queue, consumer và công cụ quản trị có quyền truy cập phù hợp | Cấu hình quyền và tài khoản dịch vụ |
| Retry, dead-letter queue và dữ liệu lỗi có thời hạn lưu và người xử lý | Cấu hình hàng đợi, tác vụ dọn và quy trình vận hành |
| Tác vụ xác định rõ danh tính dịch vụ, phạm vi dữ liệu và quyền thực hiện | Mã job, chính sách tài khoản dịch vụ |
| Tác vụ trì hoãn đánh giá lại các điều kiện cần thiết tại lúc chạy hoặc giao kết quả | Kiểm thử khi quyền hoặc lựa chọn thay đổi giữa lúc tạo và chạy |
| Tệp xuất tạm, bộ nhớ đệm kết quả và liên kết tải được kiểm soát | Vị trí tệp, quyền tải, thời hạn và cơ chế dọn |
| Xóa hoặc sửa dữ liệu có cơ chế phối hợp với các consumer liên quan | Luồng thông báo thay đổi và kiểm thử xuyên hệ thống |

Không giả định một sự kiện “xóa người dùng” được gửi là mọi bản sao đã bị xóa. Cần biết consumer nào phải xử lý, cách thử lại, cách phát hiện thất bại và bằng chứng hoàn tất. Nếu chọn cách đồng bộ, sự kiện hoặc một mẫu giao dịch như outbox, vẫn phải đánh giá tính nhất quán và các tình huống lỗi của thiết kế thực tế.

Một liên kết tải hết hạn không thu hồi được tệp đã tải. Nếu yêu cầu nghiệp vụ chỉ cần xem kết quả tổng hợp, cần xem xét thiết kế đầu ra đó trước khi thêm cơ chế tải dữ liệu chi tiết.

## 9. Kiểm tra thông báo, lựa chọn và việc thực hiện quyền

Quyền riêng tư là hành vi mà cá nhân có thể trải nghiệm, không chỉ là thuộc tính của cơ sở dữ liệu. Rà soát cần nối giao diện, API và các hệ thống phía sau.

| Hạng mục cần kiểm tra | Bằng chứng có thể dùng |
| --- | --- |
| Thông báo mô tả đúng dữ liệu, mục đích, bên nhận và cách liên hệ trong phạm vi liên quan | Đối chiếu nội dung với luồng xử lý thực tế |
| Thông báo xuất hiện ở thời điểm có ý nghĩa trước hoặc khi thu thập theo yêu cầu áp dụng | Luồng giao diện và điểm gọi API |
| Nếu có lựa chọn, lựa chọn đó tách bạch, dễ hiểu và có hiệu lực trong hệ thống | Trạng thái lựa chọn và thử nghiệm luồng đầy đủ |
| Thay đổi hoặc rút lại lựa chọn được truyền đến nơi xử lý liên quan khi cần | Kiểm thử sự kiện, cache và tác vụ chờ |
| Có đầu mối tiếp nhận yêu cầu truy cập, sửa, xóa và các yêu cầu liên quan theo phạm vi áp dụng | Quy trình, API hoặc công cụ hỗ trợ |
| Xác minh người yêu cầu tương xứng với rủi ro và không thu thêm dữ liệu không cần thiết | Kịch bản hỗ trợ và dữ liệu xác minh |
| Có cách tìm dữ liệu đúng người trong các hệ thống liên quan | Bản đồ định danh và kết quả thử với dữ liệu tổng hợp |
| Dữ liệu trả cho người yêu cầu được rà soát để tránh lộ thông tin của người khác | Mẫu kết quả và cơ chế lọc |
| Yêu cầu có trạng thái, người chịu trách nhiệm, xử lý lỗi và phản hồi rõ | Hồ sơ xử lý và cảnh báo quá hạn theo quy tắc áp dụng |

Không mặc định mọi yêu cầu xóa đều có cùng kết quả. Cần phân loại phần có thể xóa, phần cần giữ theo nghĩa vụ phù hợp và cách hạn chế sử dụng phần giữ lại. Quyết định và thông báo phải phản ánh bối cảnh cụ thể; một cờ `deleted = true` không chứng minh đã hoàn thành toàn bộ yêu cầu.

## 10. Kiểm tra lưu giữ và xóa dữ liệu

Thời hạn lưu chỉ có tác dụng khi có cơ chế thực thi và xử lý ngoại lệ. Với module Java, cần kiểm tra cả mã job, cấu hình lịch chạy, múi giờ, phép tính thời gian và việc giám sát thất bại.

| Hạng mục cần kiểm tra | Bằng chứng có thể dùng |
| --- | --- |
| Mỗi nhóm dữ liệu có thời hạn hoặc điều kiện kết thúc lưu gắn với mục đích | Ma trận lưu giữ và người phê duyệt |
| Mốc tính thời hạn phù hợp: tạo dữ liệu, kết thúc dịch vụ hoặc sự kiện khác | Mã xác định hạn và trường dữ liệu nguồn |
| Tác vụ hết hạn thực sự được bật trong môi trường triển khai | Cấu hình runtime và kết quả chạy |
| Có kiểm thử biên thời gian, bản ghi thiếu mốc và lỗi tác vụ | Dữ liệu thử và kết quả kiểm thử |
| Xóa được thiết kế an toàn khi chạy lại, có thử lại và phát hiện thất bại | Hành vi khi lỗi giữa chừng và chạy lại |
| Cache, chỉ mục, bảng tổng hợp, tệp và nơi nhận liên quan được xử lý | Bản đồ dọn dữ liệu và kết quả kiểm chứng |
| Dữ liệu cần giữ do ngoại lệ được tách hoặc hạn chế sử dụng phù hợp | Căn cứ quyết định, phạm vi, quyền và ngày xem xét |
| Bản sao lưu có thời hạn, giới hạn truy cập và quy trình khôi phục phù hợp | Chính sách backup và bài thử khôi phục |
| Sau khôi phục có cách áp lại các quyết định sửa/xóa cần thiết trước khi phục vụ | Kết quả diễn tập và bước kiểm tra trước mở hệ thống |
| Dữ liệu dùng để theo dõi việc xóa cũng được giảm thiểu và có thời hạn | Thiết kế bản ghi điều phối hoặc dấu vết thực hiện |

Bản sao lưu thường có đặc điểm khác hệ thống đang phục vụ. Không nên tuyên bố “đã xóa ở mọi nơi ngay lập tức” nếu thực tế backup còn tồn tại theo vòng đời riêng. Cần mô tả đúng cách dữ liệu bị hạn chế sử dụng, khi nào bị loại bỏ và điều gì xảy ra nếu khôi phục.

Xóa mềm có thể phục vụ một giai đoạn vận hành nhưng vẫn giữ dữ liệu. Nếu còn khả năng đọc, tìm kiếm hoặc khôi phục, phải đánh giá thời hạn và quyền truy cập đối với phần dữ liệu đó. Ngược lại, dữ liệu tổng hợp cũng không tự động được giữ vô thời hạn nếu vẫn cho phép nhận diện hoặc suy luận về cá nhân.

## 11. Kiểm tra phát triển, kiểm thử và cấu hình triển khai

| Hạng mục cần kiểm tra | Bằng chứng có thể dùng |
| --- | --- |
| Kiểm thử mặc định dùng dữ liệu giả lập phù hợp thay vì sao chép production | Fixture, công cụ tạo dữ liệu và quy trình cấp dữ liệu |
| Tệp test, snapshot và tài nguyên mẫu không chứa dữ liệu cá nhân thực ngoài dự kiến | Rà soát tài nguyên và quy tắc quản lý dữ liệu thử |
| Pipeline không in payload, biến nhạy cảm hoặc bản ghi production vào kết quả build | Cấu hình CI và mẫu output |
| Cấu hình debug, ghi body và giao diện quản trị được kiểm soát ở production | Cấu hình hiệu lực và kiểm tra triển khai |
| Secret được quản lý phù hợp, không nằm trong mã, test hoặc tệp chia sẻ | Cơ chế nạp cấu hình và kiểm soát truy cập |
| Thư viện, SDK và công cụ theo dõi được xem xét về dữ liệu chúng thu hoặc gửi | Danh mục phụ thuộc, cấu hình và luồng mạng liên quan |
| Nhà cung cấp và dịch vụ ngoài có mục đích, phạm vi, lưu giữ và trách nhiệm rõ | Hồ sơ đánh giá, thỏa thuận và kiểm tra cấu hình |
| Tài liệu vận hành có bước xử lý sự cố, thu hồi truy cập và dọn bản sao | Runbook và kết quả diễn tập phù hợp |

Nếu cần dữ liệu gần thực tế để tái hiện lỗi, phải xác định phạm vi tối thiểu và biện pháp phù hợp cho tình huống đó. Thay tên và email chưa chắc ngăn nhận diện khi lịch sử hành vi hoặc thuộc tính hiếm vẫn còn. Đánh giá phương pháp tạo hoặc biến đổi dữ liệu theo nguy cơ liên kết lại, thay vì gọi mọi dữ liệu đã che là “ẩn danh”.

## 12. Bộ tình huống kiểm chứng tối thiểu

Tùy mức rủi ro, nhóm có thể bổ sung kiểm thử tích hợp, kiểm thử hợp đồng, rà soát thủ công hoặc diễn tập vận hành. Những tình huống sau giúp kiểm tra các điểm mà unit test đơn lẻ thường bỏ sót:

| Tình huống | Kết quả cần xác minh |
| --- | --- |
| Một người đổi `learnerId` hoặc phạm vi tổ chức trong request | Không đọc hoặc sửa được dữ liệu ngoài quyền; phản hồi không lộ thông tin thừa |
| Thêm một trường hồ sơ mới vào entity | Response hiện tại không tự xuất trường mới |
| Request lỗi chứa dữ liệu cá nhân trong nhiều cấp JSON | Log và hệ thống theo dõi lỗi không nhận payload ngoài thiết kế |
| Người dùng tắt một lựa chọn trước khi job đang chờ chạy | Job tuân theo quy tắc xử lý khi điều kiện thay đổi |
| Người quản lý bị thu hồi quyền trước khi tải báo cáo | Quyền được đánh giá theo thiết kế tại thời điểm truy cập phù hợp |
| Một yêu cầu xóa thất bại ở kho tìm kiếm nhưng thành công ở cơ sở dữ liệu | Có thể phát hiện, thử lại và không báo hoàn tất sai |
| Dữ liệu vừa qua mốc hết hạn và tác vụ được chạy lại | Dữ liệu được xử lý đúng, chạy lại không tạo hậu quả ngoài dự kiến |
| Khôi phục bản sao lưu có dữ liệu đã có yêu cầu xóa | Quyết định cần thiết được áp lại trước khi mở dữ liệu để sử dụng |
| Xuất báo cáo với nhóm nhỏ và các bộ lọc gần nhau | Không dễ suy ra cá nhân ngoài phạm vi được phép; có biện pháp bổ sung nếu cần |
| Thu thập bằng chứng kiểm toán cho chính các phép thử | Bằng chứng đủ đánh giá nhưng không tạo thêm kho dữ liệu cá nhân không cần thiết |

Không cần biến mọi dòng checklist thành một unit test mô phỏng lại chính câu lệnh triển khai. Hãy ưu tiên các phép thử có thể phát hiện sai khác giữa chính sách và hành vi thực tế, nhất là ở ranh giới API, phân quyền, hàng đợi và hệ thống phụ.

## 13. Mẫu ghi nhận một phát hiện

Một phát hiện tốt nối được vấn đề kỹ thuật với tổn hại đối với con người và hành động khắc phục.

| Trường | Ví dụ |
| --- | --- |
| Mã | JAVA-PRIV-08 |
| Phạm vi | Chức năng xuất tiến độ học cho đối tác |
| Bằng chứng | Tệp xuất có email và lịch sử từng lần truy cập dù mục đích chỉ cần tiến độ tổng hợp |
| Kịch bản tổn hại | Người học bị nhận diện và bị theo dõi chi tiết ngoài mục đích đã xác định |
| Nguyên nhân | Dùng chung entity và bộ xuất cho báo cáo quản trị với báo cáo đối tác |
| Biện pháp | Tạo đầu ra riêng, bỏ trường không cần, kiểm soát nhóm nhỏ và quyền xuất |
| Người phụ trách | Chủ sở hữu tính năng phối hợp nhóm dữ liệu và kỹ thuật |
| Nghiệm thu | Kiểm tra đầu ra, API xuất, tác vụ gửi tự động và trường hợp gọi ngoài quyền |
| Phần còn lại | Người nhận vẫn có thể lưu thông tin đã nhận; cần quản lý mục đích, lưu giữ và nghĩa vụ bên nhận |
| Quyết định | Người có thẩm quyền quyết định sau kiểm chứng; ghi điều kiện và ngày xem lại |

Tránh ghi “thiếu DTO, mức cao” rồi dừng lại. Thiếu DTO là một dấu hiệu thiết kế; rủi ro nằm ở việc dữ liệu nào có thể bị đưa cho ai và hậu quả gì có thể xảy ra. Cũng không hạ mức rủi ro chỉ vì mã sửa ít dòng: phạm vi tổn hại không tỷ lệ với kích thước bản vá.

## 14. Điều kiện hoàn tất rà soát trước phát hành

Một module không cần đạt một lời hứa chung chung rằng “không còn rủi ro”. Nó cần có một quyết định có căn cứ về phạm vi sẽ triển khai.

Trước khi kết thúc, người rà soát nên xác nhận:

- Mục đích, dữ liệu, người nhận và thời hạn lưu của phạm vi phát hành đã rõ.
- Các đường thu thập, sử dụng, chia sẻ, log và tác vụ nền liên quan đã được xem xét.
- Những thiếu sót ngăn đáp ứng điều kiện xử lý hoặc tạo rủi ro không chấp nhận được đã được giải quyết hoặc khiến phạm vi phát hành bị thu hẹp.
- Các biện pháp chính đã có bằng chứng hiệu lực, không chỉ có ticket đánh dấu hoàn thành.
- Rủi ro còn lại, phần chưa xác minh và giới hạn đánh giá được ghi rõ cho người có thẩm quyền quyết định.
- Người vận hành biết cách theo dõi lỗi, xử lý yêu cầu của cá nhân và đánh giá lại khi module thay đổi.

Nếu thêm trường dữ liệu, mục đích, đối tác, loại báo cáo hoặc cách suy luận mới, hãy mở lại phần checklist tương ứng. Một bản rà soát gắn với phiên bản và phạm vi cụ thể; nó không tự động bao phủ mọi thay đổi sau đó.

## 15. Bài tập thực hành

Chọn một module Java quen thuộc và thực hiện một lượt rà soát giới hạn trong một luồng, chẳng hạn đọc hồ sơ hoặc xuất báo cáo:

1. Mô tả mục đích và vẽ luồng dữ liệu, bao gồm log và bản sao phụ.
2. Chọn năm mục checklist có nguy cơ cao nhất trong luồng đó.
3. Với mỗi mục, ghi bằng chứng và trạng thái; không đánh dấu “đạt” nếu chỉ mới đọc tên phương thức.
4. Viết một phát hiện theo kịch bản tổn hại và đề xuất một thay đổi giảm dữ liệu hoặc thu hẹp xử lý.
5. Thiết kế một phép thử truy cập ngoài quyền và một phép thử sửa/xóa xuyên hệ thống nếu luồng có liên quan.
6. Ghi rõ phần chưa kiểm tra, người cần xử lý và điều kiện để hoàn tất rà soát.

Sản phẩm của bài tập là một bản ghi đủ để người khác kiểm tra lại quyết định. Khi mục đích, mã nguồn, cấu hình và bằng chứng được nối với nhau, checklist trở thành công cụ bảo vệ quyền riêng tư trong công việc phát triển hằng ngày.