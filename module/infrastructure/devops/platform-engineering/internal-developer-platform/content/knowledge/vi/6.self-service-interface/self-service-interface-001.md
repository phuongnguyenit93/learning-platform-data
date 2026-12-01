# Lựa chọn portal, CLI, API và luồng qua Git theo hành trình người dùng

## Vì sao một nền tảng cần nhiều giao diện tự phục vụ?

Internal Developer Platform (IDP) là sản phẩm nội bộ giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai phần mềm theo những lộ trình chuẩn. Mục tiêu của IDP là giảm thời gian chờ đợi, làm cho cách làm đúng trở nên dễ tiếp cận và giữ các yêu cầu về bảo mật, độ tin cậy, chi phí nhất quán trong quá trình phát triển.

Người dùng không thực hiện mọi công việc theo cùng một cách. Một lập trình viên mới cần tìm hiểu những dịch vụ và mẫu có sẵn. Một người đã quen nền tảng có thể muốn tạo môi trường ngay trong terminal. Một hệ thống tự động cần gọi giao diện lập trình. Một thay đổi về cấu hình hạ tầng có thể cần được xem xét, phê duyệt và lưu lịch sử trong Git. Vì vậy, IDP thường cung cấp nhiều cách tương tác:

- **Portal**: giao diện web để khám phá, điền thông tin, khởi chạy quy trình và theo dõi trạng thái.
- **CLI (Command-Line Interface)**: công cụ dòng lệnh để thực hiện thao tác nhanh, lặp lại và kết hợp với công cụ phát triển khác.
- **API**: hợp đồng lập trình để hệ thống, pipeline hoặc công cụ nội bộ tích hợp trực tiếp với nền tảng.
- **Luồng qua Git**: cách khai báo trạng thái mong muốn trong repository, tạo pull request (PR), nhận review và để pipeline hoặc bộ điều khiển áp dụng thay đổi.

Các giao diện này phục vụ những ngữ cảnh khác nhau nhưng cần dẫn tới cùng một kết quả. Nếu tạo dịch vụ qua portal có quy tắc khác với tạo dịch vụ qua CLI, người dùng sẽ không biết đâu là quy trình chuẩn. Nếu API bỏ qua chính sách được áp dụng trong portal, nền tảng tạo ra một lối đi thiếu kiểm soát. Do đó, portal, CLI, API và Git cần là những cách tiếp cận khác nhau tới cùng catalog, mô hình tài nguyên, quy trình và chính sách của IDP.

Để lựa chọn giao diện phù hợp, hãy bắt đầu từ hành trình và công việc người dùng cần hoàn thành. Sau đó mới quyết định giao diện nào nên dẫn dắt, giao diện nào nên hỗ trợ và trạng thái cần được thể hiện ra sao.

## Bốn giao diện và công việc chúng giải quyết tốt

### Portal: khám phá và dẫn dắt người dùng

Portal phù hợp khi người dùng cần hiểu những gì nền tảng cung cấp hoặc cần được hướng dẫn qua một quy trình có nhiều lựa chọn. Ví dụ, một lập trình viên muốn tạo dịch vụ mới có thể mở service catalog, xem các template được hỗ trợ, đọc yêu cầu về quyền sở hữu, chọn môi trường và kiểm tra những tài nguyên sẽ được cấp.

Portal có thể cung cấp:

- **Service catalog**: danh sách dịch vụ, thành phần nền tảng, template, tài liệu và người chịu trách nhiệm.
- **Biểu mẫu có hướng dẫn**: chỉ hiển thị lựa chọn phù hợp với loại dịch vụ hoặc môi trường đã chọn.
- **Kiểm tra trước khi thực hiện**: phát hiện trường bắt buộc còn thiếu, cấu hình không hợp lệ hoặc yêu cầu vượt giới hạn.
- **Tổng quan quy trình**: cho biết bước nào đã hoàn thành, bước nào đang chờ phê duyệt và bước nào gặp lỗi.
- **Liên kết tới ngữ cảnh làm việc**: repository, tài liệu, pipeline, dashboard và hướng dẫn xử lý sự cố.

Ưu điểm lớn của portal là khả năng khám phá và giảm gánh nặng ghi nhớ. Người dùng có thể nhìn thấy lựa chọn hợp lệ trước khi phải biết tên lệnh hoặc cấu trúc API. Các bước phức tạp cũng có thể được chia thành từng phần với mô tả và giá trị mặc định hợp lý.

Portal cần tránh biến thành một tập hợp biểu mẫu khó hiểu. Mỗi trường nên giải thích vì sao cần thông tin đó, giá trị nào được chấp nhận và thông tin sẽ ảnh hưởng tới kết quả như thế nào. Khi quy trình kéo dài, portal phải hiển thị trạng thái thực tế và cho phép người dùng quay lại đúng tài nguyên hoặc yêu cầu đang xử lý. Một màn hình chỉ thông báo “đã gửi yêu cầu” mà không cung cấp mã yêu cầu, trạng thái hay bước tiếp theo sẽ tạo thêm công việc cho cả người dùng lẫn đội vận hành.

Portal thường là điểm bắt đầu tốt cho người mới, nhưng không nhất thiết là giao diện hiệu quả nhất cho mọi thao tác lặp lại. Người dùng đã biết mình cần gì có thể muốn thực hiện thao tác từ terminal hoặc tự động hóa qua API.

### CLI: thao tác nhanh trong ngữ cảnh phát triển

CLI phù hợp với người dùng thường xuyên làm việc trong terminal, cần thực hiện thao tác có thể lặp lại hoặc muốn ghép IDP vào script phát triển. CLI có thể cung cấp các lệnh như tạo dịch vụ, kiểm tra cấu hình, cấp môi trường, xem trạng thái triển khai và mở liên kết tới tài nguyên.

Ví dụ minh họa:

```bash
# Tạo dịch vụ từ template được nền tảng hỗ trợ
platformctl service create orders-api --template web-service --owner team-commerce

# Kiểm tra cấu hình trước khi cấp tài nguyên
platformctl service validate orders-api

# Yêu cầu tạo môi trường staging
platformctl env provision orders-api --environment staging

# Xem tiến độ xử lý yêu cầu
platformctl operation status <operation-id>
```

Các lệnh trên là ví dụ về cách tổ chức CLI; tên lệnh và tham số thực tế phụ thuộc vào nền tảng. Một CLI tốt có một cấu trúc lệnh nhất quán, thông báo lỗi có thể hành động, mã thoát phù hợp cho script và cách hiển thị trạng thái dễ đọc. Lệnh kiểm tra nên có thể chạy độc lập trước khi người dùng thực hiện thay đổi. Với những thao tác có tác động lớn, CLI nên hỗ trợ chế độ xem trước hoặc yêu cầu xác nhận theo chính sách.

CLI đem lại tốc độ và khả năng kết hợp. Người dùng có thể gọi lệnh từ script, Makefile hoặc pipeline của nhóm. Tuy nhiên, CLI không nên yêu cầu người dùng tự nhớ những giá trị nội bộ khó hiểu, cũng không nên đưa bí mật vào tham số dòng lệnh vì chúng có thể xuất hiện trong lịch sử shell hoặc danh sách tiến trình. CLI cần dùng cơ chế xác thực được nền tảng hỗ trợ, lấy thông tin nhạy cảm từ kho bí mật và gửi yêu cầu tới cùng dịch vụ điều phối như portal.

### API: tích hợp và tự động hóa có kiểm soát

API phù hợp khi một hệ thống khác cần yêu cầu IDP thực hiện công việc mà không cần người dùng thao tác trực tiếp. Ví dụ, một hệ thống quản lý danh mục sản phẩm có thể tạo yêu cầu khởi tạo dịch vụ khi một nhóm được thành lập; một pipeline có thể yêu cầu cấp môi trường kiểm thử; hoặc một công cụ quản trị có thể đồng bộ thông tin quyền sở hữu dịch vụ.

API cần công bố hợp đồng rõ ràng: tài nguyên nào có thể tạo, trường nào bắt buộc, trạng thái nào có thể xuất hiện, lỗi nào có thể được trả về và cách tương thích giữa các phiên bản. Một API tự phục vụ không nên chỉ là lớp bọc mỏng quanh API hạ tầng thô. Nó cần thể hiện ngôn ngữ và quy trình của nền tảng, chẳng hạn “tạo dịch vụ theo template” hoặc “yêu cầu môi trường staging”, thay vì buộc người gọi phải hiểu chi tiết từng cụm máy chủ hay tài khoản đám mây.

Ví dụ yêu cầu tạo dịch vụ qua API:

```http
POST /v1/services
Authorization: Bearer <access-token>
Idempotency-Key: 7c21f8a0-...
Content-Type: application/json

{
  "name": "orders-api",
  "template": "web-service",
  "owner": "team-commerce"
}
```

Với một thao tác có thể mất nhiều thời gian, API nên trả về mã yêu cầu hoặc mã operation cùng trạng thái ban đầu. Hệ thống gọi API có thể truy vấn trạng thái sau đó hoặc nhận thông báo theo cơ chế nền tảng hỗ trợ. Cách làm này tránh giữ một kết nối HTTP mở trong toàn bộ thời gian tạo tài nguyên.

API cần xử lý **tính lặp an toàn (idempotency)**. Nếu hệ thống gọi gửi lại cùng yêu cầu do timeout, nền tảng cần có cách nhận biết lần gửi lại để tránh tạo trùng dịch vụ hoặc tài nguyên. API cũng cần giới hạn tốc độ, xác thực danh tính máy, phân quyền theo hành động và ghi nhận dấu vết kiểm toán. Những yêu cầu này đặc biệt quan trọng vì API thường được gọi tự động và có thể thực hiện với tần suất lớn.

### Luồng qua Git: thay đổi có thể xem xét và truy vết

Luồng qua Git phù hợp với cấu hình có ý nghĩa lâu dài, cần review, cần lịch sử thay đổi hoặc cần tái tạo được trạng thái mong muốn. Người dùng mô tả cấu hình dịch vụ hay môi trường trong file được quản lý phiên bản, mở PR để đồng đội và các bước kiểm tra tự động đánh giá, rồi hợp nhất thay đổi khi đáp ứng chính sách.

Ví dụ một khai báo dịch vụ mang tính minh họa:

```yaml
apiVersion: platform.example.io/v1
kind: Service
metadata:
  name: orders-api
  owner: team-commerce
spec:
  template: web-service
  runtime: container
  environments:
    - name: staging
      resources:
        cpu: "1"
        memory: 1Gi
    - name: production
      resources:
        cpu: "2"
        memory: 2Gi
```

Khi PR được mở, pipeline có thể kiểm tra schema, chính sách, quyền sở hữu, giới hạn tài nguyên và những quy tắc bảo vệ khác. Sau khi PR được phê duyệt và hợp nhất, một pipeline hoặc bộ điều khiển có thể áp dụng cấu hình. Người dùng có thể xem ai thay đổi nội dung gì, vì sao thay đổi được chấp nhận và commit nào tạo ra trạng thái hiện tại.

Git đem lại lịch sử, review và khả năng khôi phục thông qua quy trình thay đổi đã biết. Tuy nhiên, luồng này có thể chậm hơn thao tác tức thời và yêu cầu người dùng hiểu repository, nhánh, PR cùng cấu trúc khai báo. Không phải mọi thao tác đều phù hợp để đưa vào Git: một truy vấn trạng thái, một lần xem log hoặc một môi trường tạm thời có vòng đời rất ngắn có thể được xử lý thuận tiện hơn qua portal hoặc CLI.

Luồng Git cần chỉ rõ trạng thái nào được quản lý khai báo và trạng thái nào là dữ liệu vận hành được sinh ra. Không nên ghi token, mật khẩu hoặc khóa riêng vào repository. Nếu có khác biệt giữa cấu hình mong muốn và cấu hình thực tế, nền tảng cần cho biết nguồn sự thật, cách phát hiện sai lệch và quy trình xử lý drift.

## Chọn giao diện theo hành trình người dùng

Không có một giao diện tốt nhất cho mọi công việc. Có thể dùng các câu hỏi sau để chọn điểm tương tác chính:

1. Người dùng đang khám phá lựa chọn hay đã biết chính xác việc cần làm?
2. Công việc diễn ra một lần, lặp lại thường xuyên hay được một hệ thống tự động gọi?
3. Thay đổi có cần review, phê duyệt và lưu lịch sử trong repository không?
4. Người thực hiện là lập trình viên, quản trị viên nền tảng hay một workload tự động?
5. Người dùng cần phản hồi ngay hay cần theo dõi một quy trình chạy nền?

Bảng sau gợi ý cách chọn giao diện dẫn dắt:

| Tình huống | Giao diện phù hợp | Lý do và cách hỗ trợ |
|---|---|---|
| Tìm dịch vụ, template hoặc hướng dẫn | Portal | Dễ khám phá, so sánh lựa chọn và xem ngữ cảnh trước khi bắt đầu. |
| Tạo dịch vụ lần đầu theo quy trình có hướng dẫn | Portal | Biểu mẫu giải thích đầu vào, giá trị mặc định và các bước tiếp theo. |
| Lặp lại thao tác phát triển từ terminal | CLI | Lệnh ngắn, có thể kết hợp với công cụ và script quen thuộc. |
| Tích hợp quy trình tạo tài nguyên với hệ thống khác | API | Hợp đồng ổn định, xác thực máy và khả năng theo dõi yêu cầu. |
| Thay đổi cấu hình lâu dài cần review | Git | PR, kiểm tra tự động, lịch sử và khả năng truy vết. |
| Xem tiến độ cấp tài nguyên hoặc triển khai | Portal hoặc CLI | Portal phù hợp với tổng quan; CLI thuận tiện khi đang làm việc trong terminal. API có thể cung cấp trạng thái cho hệ thống tích hợp. |
| Thực hiện thay đổi hàng loạt | API hoặc CLI | Có thể tự động hóa và xử lý nhiều tài nguyên; dùng Git khi cần review từng thay đổi khai báo. |
| Điều chỉnh cấu hình production có kiểm soát | Git hoặc quy trình được phê duyệt | Lịch sử và review giúp làm rõ người đề xuất, người duyệt và nội dung thay đổi. |

Giao diện dẫn dắt có thể thay đổi giữa các bước. Một người dùng có thể tìm template trên portal, mở repository được tạo, chỉnh sửa cấu hình qua Git, chạy CLI để kiểm tra và quay lại portal để theo dõi việc cấp tài nguyên. Đây là một hành trình liền mạch nếu mọi giao diện cùng nhận biết một dịch vụ, một yêu cầu và cùng trạng thái xử lý.

## Ví dụ: từ ý tưởng tới dịch vụ `orders-api`

Hãy xem hành trình một nhóm thương mại điện tử muốn tạo dịch vụ `orders-api`. Nhóm cần một repository ban đầu, môi trường staging, pipeline triển khai và cách theo dõi dịch vụ sau khi đưa vào vận hành.

### 1. Khám phá và chọn template

Lập trình viên mở portal và tìm trong service catalog. Catalog mô tả template `web-service`, ngôn ngữ hoặc runtime được hỗ trợ, thành phần đi kèm, người chịu trách nhiệm và các yêu cầu tối thiểu. Người dùng chọn template, đặt tên `orders-api` và khai báo nhóm sở hữu là `team-commerce`.

Portal phù hợp ở bước này vì người dùng cần hiểu các lựa chọn và có thể chưa biết đầy đủ những đầu vào mà nền tảng yêu cầu. Nếu đã biết template và quy ước đặt tên, người dùng có thể thực hiện cùng thao tác qua CLI. Hai cách gọi cần tạo cùng một loại yêu cầu và áp dụng cùng quy tắc kiểm tra.

### 2. Kiểm tra và khởi tạo dịch vụ

Nền tảng kiểm tra tên có hợp lệ và chưa được sử dụng hay không, nhóm sở hữu có quyền tạo dịch vụ không, template còn được hỗ trợ không và các lựa chọn có đáp ứng chính sách không. Sau khi kiểm tra, nền tảng tạo repository, cấu hình cơ bản, tài liệu khởi đầu và bản ghi catalog theo quy trình đã định.

Nếu người dùng gọi qua API, hệ thống tích hợp gửi cùng dữ liệu nghiệp vụ. API xác thực workload, kiểm tra quyền và trả về mã operation. Nếu người dùng gọi qua CLI, CLI hiển thị mã đó để người dùng tra cứu. Portal có thể hiển thị tiến độ ngay trên trang dịch vụ.

### 3. Khai báo cấu hình môi trường

Nhóm quyết định cấu hình staging và production. Vì đây là cấu hình có vòng đời lâu dài và cần được đồng đội xem xét, nhóm cập nhật file khai báo trong repository và mở PR. Các bước kiểm tra xác minh schema, giới hạn tài nguyên, chính sách mạng, quyền sở hữu và những yêu cầu bắt buộc khác.

Trong lúc phát triển, người dùng có thể chạy CLI để xác thực cấu hình trước khi mở PR. Portal có thể liên kết trực tiếp tới PR và hiển thị kết quả kiểm tra. Nhờ đó, mỗi giao diện đóng góp vào một bước mà nó làm tốt: CLI cho phản hồi nhanh, Git cho review và portal cho khả năng quan sát tổng thể.

### 4. Cấp tài nguyên và triển khai

Sau khi thay đổi được phê duyệt, pipeline hoặc bộ điều khiển của nền tảng áp dụng cấu hình. Một số thao tác hoàn thành nhanh; một số thao tác cần chờ tạo tài nguyên, cấu hình mạng hoặc cấp quyền. Hệ thống cần biểu diễn rõ trạng thái như `Pending`, `Running`, `Succeeded` hoặc `Failed`, cùng thông tin bước hiện tại và lỗi có thể xử lý.

Nếu nhóm cần yêu cầu một môi trường tạm thời cho kiểm thử, họ có thể dùng CLI hoặc API. Nếu môi trường cần tồn tại lâu dài và được quản lý cùng mã nguồn, luồng Git thường phù hợp hơn. Dù khởi chạy từ đâu, yêu cầu vẫn phải đi qua cùng kiểm tra chính sách và cơ chế điều phối.

### 5. Theo dõi và thay đổi dịch vụ

Khi dịch vụ đã sẵn sàng, portal hiển thị liên kết tới pipeline, dashboard, log, tài liệu vận hành và thông tin người sở hữu. CLI giúp người dùng tra cứu nhanh trạng thái triển khai khi đang sửa mã. API cung cấp trạng thái cho hệ thống tổng hợp hoặc công cụ tự động. Thay đổi cấu hình production tiếp tục đi qua PR nếu quy trình yêu cầu review.

Nếu một thao tác thất bại, thông báo cần nêu tài nguyên liên quan, bước thất bại, nguyên nhân đã biết, mã tương quan để tra log và hành động tiếp theo. Người dùng không nên phải đoán xem cần gửi lại yêu cầu, sửa cấu hình hay liên hệ đội nền tảng. Với yêu cầu có thể thử lại, nền tảng phải bảo đảm thao tác thử lại an toàn và không tạo tài nguyên trùng lặp.

Sơ đồ sau minh họa các giao diện cùng tham gia một hành trình:

```mermaid
flowchart TD
    A[Khám phá service catalog] --> B[Chọn template và tạo yêu cầu]
    B --> C{Cách tương tác}
    C --> D[Portal]
    C --> E[CLI]
    C --> F[API]
    D --> G[Backend IDP dùng chung]
    E --> G
    F --> G
    G --> H[Kiểm tra quyền và chính sách]
    H --> I[Tạo repository và bản ghi dịch vụ]
    I --> J[Git: khai báo cấu hình và mở PR]
    J --> K[Review và kiểm tra tự động]
    K --> L[Điều phối cấp tài nguyên và triển khai]
    L --> M[Trạng thái, dashboard và vận hành]
    M --> D
    M --> E
    M --> F
```

Sơ đồ không yêu cầu mọi hành trình phải đi qua đủ bốn giao diện. Nó thể hiện rằng mỗi giao diện có thể khởi chạy hoặc hỗ trợ một bước, trong khi backend và chính sách vẫn thống nhất.

## Thiết kế trải nghiệm nhất quán giữa các giao diện

### Dùng chung mô hình tài nguyên và quy trình

IDP nên định nghĩa rõ các khái niệm như dịch vụ, nhóm sở hữu, template, môi trường, yêu cầu cấp tài nguyên, lần triển khai và operation. Portal có thể biểu diễn chúng bằng trang và biểu mẫu; CLI bằng lệnh và đầu ra; API bằng resource và endpoint; Git bằng file khai báo. Tên gọi, trạng thái và quy tắc chuyển đổi cần nhất quán.

Ví dụ, nếu một yêu cầu tạo môi trường được gọi là “environment request” trong API, người dùng không nên thấy nó mang một tên hoàn toàn khác trong portal mà không có lý do. Tương tự, trạng thái `Failed` cần có cùng ý nghĩa và cùng mã lỗi nền tảng trên mọi giao diện.

Một cấu trúc hợp lý thường có các lớp sau:

- **Giao diện người dùng**: portal và CLI xử lý cách nhập, hiển thị và hướng dẫn.
- **Lớp API của nền tảng**: cung cấp hợp đồng nghiệp vụ dùng chung cho người dùng và hệ thống tích hợp.
- **Điều phối workflow**: quản lý các bước chạy nền, retry, timeout và trạng thái operation.
- **Lớp chính sách**: kiểm tra danh tính, quyền, giới hạn và điều kiện bảo vệ.
- **Bộ điều hợp hệ thống**: làm việc với repository, pipeline, cloud, Kubernetes hoặc dịch vụ hạ tầng khác.

Luồng qua Git có thể đi vào lớp API khi nhận webhook hoặc được xử lý bởi bộ điều khiển chuyên biệt. Dù triển khai theo cách nào, cùng một chính sách và mô hình tài nguyên phải được áp dụng.

### Phản hồi rõ ràng ở từng bước

Một quy trình tự phục vụ có thể chạy lâu hơn thời gian một request web. Vì vậy, giao diện cần phân biệt rõ:

- **Đã nhận yêu cầu**: nền tảng đã ghi nhận và trả về mã theo dõi.
- **Đang xử lý**: workflow đang thực hiện một hoặc nhiều bước.
- **Đang chờ người dùng hoặc phê duyệt**: cần một hành động cụ thể trước khi tiếp tục.
- **Hoàn tất**: kết quả đã được tạo và có thể sử dụng.
- **Thất bại**: workflow dừng, kèm nguyên nhân và hướng xử lý.

Không nên dùng một thông báo “thành công” ngay khi chỉ mới nhận request. Thành công của thao tác gửi yêu cầu và thành công của việc cấp tài nguyên là hai sự kiện khác nhau. Portal cần hiển thị tiến độ; CLI cần hỗ trợ tra cứu theo mã operation; API cần cung cấp endpoint hoặc cơ chế thông báo trạng thái; Git cần hiển thị kết quả kiểm tra và trạng thái áp dụng commit.

### Giữ thao tác có thể dự đoán và thử lại an toàn

Trước khi thay đổi, người dùng cần biết nền tảng sẽ làm gì, tài nguyên nào bị ảnh hưởng và có cần phê duyệt không. Với thao tác quan trọng, cung cấp chế độ xem trước (preview hoặc dry run) để người dùng kiểm tra kế hoạch trước khi áp dụng.

Các thao tác tạo hoặc cập nhật tài nguyên nên có tính idempotent hoặc có khóa idempotency phù hợp. Điều này đặc biệt quan trọng với CLI và API, nơi timeout có thể khiến người gọi không biết thao tác đã được thực hiện hay chưa. Nền tảng cần cho phép tra cứu yêu cầu cũ thay vì khuyến khích gửi lại một thao tác tạo mới.

Thông báo lỗi nên chỉ rõ:

1. Điều kiện nào không được đáp ứng.
2. Tài nguyên hoặc trường cấu hình liên quan.
3. Người dùng có thể tự sửa gì.
4. Trường hợp nào cần người sở hữu nền tảng hỗ trợ.
5. Mã request hoặc correlation ID để đội vận hành tra cứu.

## Bảo vệ chính sách trên mọi lối vào

Nhiều giao diện không có nghĩa là nhiều bộ quy tắc. Mọi yêu cầu có tác động tới tài nguyên phải được xác thực và kiểm tra quyền ở phía dịch vụ nền tảng. Việc ẩn một nút trên portal hoặc không đưa một lệnh vào CLI không đủ để bảo vệ thao tác nếu API vẫn cho phép gọi trực tiếp.

Một thiết kế an toàn cần có các nguyên tắc sau:

- **Danh tính rõ ràng**: phân biệt người dùng và workload tự động; dùng cơ chế xác thực phù hợp với từng loại danh tính.
- **Phân quyền theo hành động và tài nguyên**: quyền tạo dịch vụ không mặc nhiên đồng nghĩa với quyền thay đổi mọi môi trường production.
- **Chính sách được thực thi tập trung**: giới hạn tài nguyên, vùng triển khai, mạng, dữ liệu và các điều kiện bảo vệ được kiểm tra ở backend hoặc lớp điều phối có thẩm quyền.
- **Bí mật được quản lý riêng**: không lưu token, mật khẩu hoặc khóa riêng trong Git, file cấu hình công khai hay tham số CLI dễ bị ghi lại.
- **Audit có ngữ cảnh**: ghi nhận ai hoặc workload nào yêu cầu, hành động gì, trên tài nguyên nào, thời điểm nào, kết quả chính sách và mã operation.
- **Kiểm soát tác động**: áp dụng quota, giới hạn tốc độ, phê duyệt và cơ chế bảo vệ phù hợp với môi trường.

Với Git, quyền hợp nhất PR và quyền áp dụng cấu hình cần được xác định rõ. Với API, token phải đại diện cho workload có phạm vi quyền phù hợp. Với CLI và portal, danh tính người dùng cần được truyền tới backend để ghi nhận và đánh giá quyền. Cả bốn giao diện phải tuân theo cùng ranh giới bảo vệ.

## Đo lường chất lượng của hành trình tự phục vụ

Không nên đánh giá IDP chỉ bằng số lượt truy cập portal, số lệnh CLI hoặc số request API. Những con số đó cho biết mức sử dụng nhưng chưa cho biết người dùng có hoàn thành công việc thuận lợi hay không.

Các chỉ số hữu ích gồm:

| Chỉ số | Điều cần hiểu | Cách diễn giải |
|---|---|---|
| Time to first service | Thời gian từ lúc người dùng bắt đầu tới khi có dịch vụ dùng được | Giảm thời gian chờ và số bước thủ công là dấu hiệu hành trình tốt hơn. |
| Tỷ lệ hoàn tất tự phục vụ | Tỷ lệ yêu cầu kết thúc thành công mà không cần can thiệp thủ công | Tỷ lệ thấp có thể cho thấy biểu mẫu, quyền hoặc workflow còn khó hiểu. |
| Tỷ lệ lỗi và thử lại | Số yêu cầu lỗi, timeout hoặc phải gửi lại | Cần phân loại lỗi do đầu vào, chính sách, phụ thuộc hay nền tảng. |
| Thời gian chờ phê duyệt | Thời gian yêu cầu nằm ở bước cần người duyệt | Cho biết điểm nghẽn trong quy trình quản trị. |
| Số ticket hỗ trợ cho mỗi hành trình | Mức độ người dùng phải nhờ đội nền tảng xử lý | Giảm ticket lặp lại có thể phản ánh self-service rõ ràng hơn. |
| Mức hài lòng của nhà phát triển | Cảm nhận về khả năng tìm hiểu và hoàn thành công việc | Nên thu thập phản hồi theo từng hành trình và nhóm người dùng. |
| Tỷ lệ vi phạm chính sách | Số yêu cầu bị từ chối hoặc phát hiện cấu hình không đạt chuẩn | Giúp đánh giá chất lượng hướng dẫn và khả năng ngăn sai sót sớm. |

Nên phân tích các chỉ số theo loại hành trình, nhóm người dùng và giao diện được sử dụng. Ví dụ, nếu người mới thường bỏ dở ở bước chọn template, portal hoặc catalog có thể thiếu mô tả. Nếu CLI được dùng nhiều nhưng tỷ lệ lỗi cao, tên lệnh hoặc thông báo lỗi có thể chưa rõ. Nếu API thường timeout, cần xem lại cách xử lý tác vụ dài và cơ chế truy vấn operation. Nếu PR thường bị từ chối vì cùng một quy tắc, nên đưa kiểm tra đó về sớm hơn trong portal hoặc CLI.

Việc đo lường cần tôn trọng quyền riêng tư và chỉ thu thập dữ liệu cần thiết. Mục tiêu là tìm điểm cản trở hành trình và cải thiện sản phẩm nền tảng, không phải theo dõi từng thao tác cá nhân ngoài mục đích vận hành hợp lý.

## Những cách thiết kế dễ gây khó khăn

- **Mỗi giao diện có một quy trình riêng**: người dùng phải học nhiều bộ quy tắc và kết quả có thể khác nhau. Hãy dùng chung mô hình nghiệp vụ, workflow và chính sách.
- **Portal chỉ là nơi chứa biểu mẫu**: người dùng gửi xong không biết chuyện gì xảy ra. Hãy hiển thị trạng thái, mã theo dõi, kết quả và bước tiếp theo.
- **CLI chỉ gọi một tập lệnh không ổn định**: thay đổi nhỏ trong nội bộ có thể làm hỏng script của nhóm. Hãy quản lý phiên bản, hợp đồng lệnh và thông báo tương thích.
- **API phơi bày chi tiết hạ tầng**: người gọi phải tự ghép nhiều thao tác cấp thấp và dễ bỏ sót chính sách. Hãy cung cấp API theo khái niệm dịch vụ và workflow của IDP.
- **Git được dùng cho mọi thao tác**: các tác vụ truy vấn hoặc tạm thời trở nên rườm rà. Hãy dùng Git cho thay đổi cần khai báo, review và lịch sử; chọn giao diện khác cho tác vụ phù hợp hơn.
- **Chỉ kiểm tra chính sách ở giao diện**: một lời gọi API trực tiếp có thể vượt qua kiểm tra. Hãy thực thi quyền và chính sách tại backend.
- **Không có cách theo dõi tác vụ chạy nền**: người dùng gửi lại yêu cầu và có thể tạo trùng tài nguyên. Hãy cung cấp operation ID, trạng thái và cơ chế thử lại an toàn.
- **Đo số lượt dùng thay cho kết quả**: giao diện có thể được dùng nhiều nhưng hành trình vẫn thất bại. Hãy đo thời gian hoàn tất, tỷ lệ thành công, điểm nghẽn và phản hồi người dùng.

## Cách đưa ra quyết định triển khai

Khi thiết kế một khả năng tự phục vụ mới, hãy mô tả hành trình từ lúc người dùng nhận ra nhu cầu tới khi công việc hoàn tất và có thể vận hành. Xác định người dùng, đầu vào, kết quả, chính sách, thời gian xử lý và những điểm cần review. Từ đó chọn giao diện chính:

- Dùng **portal** khi khám phá, giải thích lựa chọn và dẫn dắt quy trình là phần quan trọng.
- Dùng **CLI** khi người dùng cần thao tác thường xuyên trong terminal hoặc ghép bước đó vào quy trình phát triển.
- Dùng **API** khi một hệ thống cần tích hợp hoặc tự động hóa thao tác với hợp đồng rõ ràng.
- Dùng **Git** khi trạng thái mong muốn cần review, lưu lịch sử và được quản lý như cấu hình có phiên bản.

Sau khi chọn, xác định cách các giao diện còn lại hỗ trợ cùng hành trình. Chẳng hạn, portal có thể tạo repository và hướng dẫn người dùng tiếp tục qua PR; CLI có thể kiểm tra file khai báo; API có thể nhận sự kiện từ pipeline; portal và CLI đều có thể tra cứu cùng operation. Cuối cùng, kiểm tra rằng mọi lối vào đều dùng cùng danh tính, phân quyền, chính sách, workflow và trạng thái.

Một IDP có trải nghiệm tự phục vụ tốt cho phép người dùng chọn cách làm phù hợp với công việc của họ, hiểu điều gì sẽ xảy ra và biết cách tiếp tục khi có lỗi. Portal, CLI, API và Git khi đó trở thành những điểm tiếp cận nhất quán tới một nền tảng nội bộ, giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai theo lộ trình chuẩn.
