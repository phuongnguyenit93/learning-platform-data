# Phân biệt Internal Developer Platform với Internal Developer Portal

## Hai khái niệm thường bị gọi lẫn

Trong Platform Engineering, **Internal Developer Platform** và **Internal Developer Portal** thường xuất hiện cùng nhau. Cả hai đều hướng tới việc giúp lập trình viên làm việc thuận lợi hơn, tự tạo dịch vụ và sử dụng hạ tầng theo những quy trình đã được chuẩn hóa. Vì cùng có chữ *Internal Developer* và thường được viết tắt là IDP, hai khái niệm dễ bị xem như một.

Tuy nhiên, chúng mô tả hai phạm vi khác nhau:

- **Internal Developer Platform (nền tảng dành cho lập trình viên)** là sản phẩm nội bộ gồm các năng lực, dịch vụ, quy trình và cơ chế bảo vệ giúp nhóm phát triển tự thực hiện công việc từ tạo dịch vụ, cấp tài nguyên đến triển khai và vận hành.
- **Internal Developer Portal (cổng thông tin dành cho lập trình viên)** là giao diện mà lập trình viên sử dụng để khám phá năng lực của nền tảng, tìm tài liệu, chọn template, gửi yêu cầu và theo dõi công việc.

Có thể hình dung Platform là tập hợp năng lực và dịch vụ đứng phía sau một trải nghiệm tự phục vụ; Portal là một trong những cửa ngõ để người dùng tiếp cận các năng lực đó. Portal có thể là thành phần quan trọng của Platform, nhưng bản thân một giao diện web không tự động trở thành một nền tảng đầy đủ.

Trong tài liệu này, các từ **Platform** và **Portal** được dùng để phân biệt hai khái niệm trên. Cách viết tắt IDP có thể gây nhầm lẫn vì cả hai cụm từ đều được dùng trong thực tế; khi cần chính xác, hãy viết đầy đủ tên khái niệm. Ngoài ra, trong lĩnh vực danh tính, `IdP` còn thường chỉ *Identity Provider* (nhà cung cấp danh tính), một khái niệm hoàn toàn khác.

## Internal Developer Platform là gì?

Internal Developer Platform là sản phẩm nội bộ do đội nền tảng xây dựng và vận hành để cung cấp cho các nhóm phát triển một cách làm việc nhất quán. Nền tảng kết hợp những công cụ và hạ tầng sẵn có thành các khả năng có thể sử dụng được: tạo một dịch vụ theo mẫu chuẩn, yêu cầu môi trường, cấp tài nguyên, thiết lập pipeline, áp dụng chính sách và kết nối tới công cụ vận hành.

Platform không nhất thiết là một ứng dụng đơn lẻ hoặc một cụm công nghệ cụ thể. Nó có thể bao gồm API, dịch vụ điều phối, template, repository mẫu, hệ thống cấp phát tài nguyên, tích hợp CI/CD, cơ chế phân quyền, catalog và các giao diện người dùng. Điều làm các thành phần này trở thành một Platform là chúng được tổ chức như một sản phẩm nội bộ có người dùng, hành trình, hợp đồng sử dụng, hỗ trợ và cải tiến liên tục.

Một Platform thường cung cấp các nhóm năng lực sau:

### 1. Service catalog và mô hình tài nguyên

Catalog giúp người dùng khám phá những gì nền tảng hỗ trợ: dịch vụ, template, thành phần dùng chung, môi trường, cơ sở dữ liệu, hàng đợi, pipeline, tài liệu và nhóm chịu trách nhiệm. Catalog có thể liên kết các thông tin về quyền sở hữu, mức độ quan trọng, phụ thuộc, trạng thái vận hành và hướng dẫn hỗ trợ.

Catalog của Platform có ý nghĩa vận hành khi dữ liệu được duy trì và kết nối với các hệ thống thực tế. Một danh sách tên dịch vụ tĩnh có thể hữu ích cho việc tra cứu, nhưng chưa đủ để giúp người dùng khởi tạo, cấu hình hoặc quản lý dịch vụ.

### 2. Template và lộ trình chuẩn

Template đóng gói cấu trúc khởi đầu cùng những lựa chọn đã được kiểm chứng. Ví dụ, template cho một dịch vụ web có thể tạo repository, cấu trúc mã nguồn, pipeline kiểm thử, cấu hình triển khai, dashboard cơ bản và hướng dẫn vận hành.

Lộ trình chuẩn (*paved road*) là con đường được nền tảng thiết kế để một công việc phổ biến có thể hoàn thành dễ dàng và an toàn. Lộ trình này có thể bao gồm template, quy ước cấu hình, workflow, công cụ và chính sách mặc định. Mục tiêu là giảm việc mỗi nhóm phải tự ghép lại những quyết định nền tảng giống nhau.

### 3. Self-service API và workflow

Platform cung cấp các giao diện nghiệp vụ để người dùng hoặc hệ thống tự động yêu cầu công việc. Ví dụ: tạo dịch vụ, cấp môi trường staging, tạo cơ sở dữ liệu, đăng ký một thành phần hoặc yêu cầu triển khai.

Các thao tác có thể mất thời gian thường được xử lý qua workflow chạy nền. Nền tảng tiếp nhận yêu cầu, kiểm tra đầu vào và quyền, điều phối các bước cần thiết, ghi nhận trạng thái và trả về mã để người dùng theo dõi. API tạo ra hợp đồng ổn định để Portal, CLI, pipeline hoặc hệ thống khác có thể sử dụng cùng một năng lực.

### 4. Chính sách và cơ chế bảo vệ

Platform đưa các yêu cầu bảo mật, tuân thủ, độ tin cậy và chi phí vào quy trình sử dụng. Ví dụ, nền tảng có thể kiểm tra quyền sở hữu dịch vụ, giới hạn tài nguyên, vùng triển khai được phép, cấu hình mạng, yêu cầu mã hóa hoặc phê duyệt khi thay đổi môi trường production.

Chính sách cần được thực thi ở lớp có thẩm quyền của nền tảng. Việc chỉ ẩn một lựa chọn trong giao diện không đủ để bảo vệ tài nguyên nếu người dùng vẫn có thể gọi API trực tiếp. Mọi lối vào cần tuân theo cùng cơ chế xác thực, phân quyền, kiểm tra và ghi nhận kiểm toán.

### 5. Tích hợp và vận hành

Platform kết nối các năng lực phát triển với hệ thống hạ tầng và vận hành như kho mã nguồn, CI/CD, cloud, Kubernetes, hệ thống bí mật, giám sát, log và cảnh báo. Nó giúp người dùng đi từ lúc tạo dịch vụ tới lúc triển khai, theo dõi và xử lý sự cố.

Đội nền tảng cũng cần vận hành chính sản phẩm của mình: quản lý phiên bản template, theo dõi độ tin cậy của API, xử lý lỗi workflow, quản lý thay đổi chính sách, cung cấp tài liệu và hỗ trợ người dùng.

## Internal Developer Portal là gì?

Internal Developer Portal là giao diện tập trung để lập trình viên tương tác với những khả năng mà Platform cung cấp. Portal giúp người dùng biết có gì sẵn có, cách sử dụng, cần cung cấp thông tin nào và công việc của họ đang ở trạng thái nào.

Một Portal thường có những chức năng sau:

- **Khám phá catalog**: tìm dịch vụ, template, tài nguyên dùng chung, tài liệu và người sở hữu.
- **Bắt đầu từ template**: chọn loại dịch vụ, nhập thông tin cần thiết và tạo yêu cầu khởi tạo.
- **Gửi yêu cầu tự phục vụ**: yêu cầu môi trường, tài nguyên hoặc một thao tác được nền tảng hỗ trợ.
- **Theo dõi workflow**: xem yêu cầu đã được nhận, đang xử lý, đang chờ phê duyệt, hoàn tất hay thất bại.
- **Đi tới công cụ liên quan**: mở repository, pipeline, dashboard, log, tài liệu và hướng dẫn xử lý sự cố.
- **Hiểu quy tắc sử dụng**: xem các điều kiện, giới hạn, quyền cần có và trách nhiệm của nhóm.

Portal làm giảm công sức tìm kiếm và ghi nhớ. Thay vì phải biết tên API, tham số CLI hay vị trí của một tài liệu, người dùng có thể bắt đầu từ một điểm truy cập quen thuộc. Portal cũng giúp đội nền tảng trình bày các lựa chọn theo ngôn ngữ của người dùng thay vì phơi bày toàn bộ chi tiết kỹ thuật của hạ tầng.

Một Portal tốt cần cung cấp thông tin có ích cho hành động. Trang catalog nên cho biết template dùng cho trường hợp nào, ai sở hữu, có những phụ thuộc gì và bắt đầu ra sao. Biểu mẫu nên giải thích trường bắt buộc, giá trị hợp lệ và tác động của lựa chọn. Trang trạng thái nên cung cấp mã yêu cầu, bước đang chạy, lỗi có thể xử lý và đường dẫn tới nơi cần tiếp tục.

Portal không nhất thiết phải là một ứng dụng lớn. Nó có thể bắt đầu bằng catalog và tài liệu, rồi phát triển thêm chức năng khởi tạo, theo dõi và quản lý. Dù phạm vi rộng hay hẹp, Portal vẫn là bề mặt tương tác; các thao tác thực tế cần được thực hiện bởi dịch vụ hoặc hệ thống có thẩm quyền ở phía sau.

## So sánh Platform và Portal

| Khía cạnh | Internal Developer Platform | Internal Developer Portal |
|---|---|---|
| Bản chất | Sản phẩm nội bộ gồm năng lực, dịch vụ, quy trình và cơ chế bảo vệ | Giao diện để khám phá và sử dụng các năng lực đó |
| Câu hỏi chính | Lập trình viên có thể hoàn thành công việc nào và nền tảng thực hiện ra sao? | Người dùng tìm thấy, hiểu và bắt đầu công việc bằng cách nào? |
| Phạm vi | API, workflow, template, tích hợp hạ tầng, chính sách, vận hành và các giao diện | Catalog, tài liệu, biểu mẫu, trang dịch vụ, trạng thái và liên kết công cụ |
| Người dùng trực tiếp | Lập trình viên, hệ thống tự động và các nhóm sử dụng năng lực nền tảng | Chủ yếu là lập trình viên và các vai trò cần khám phá hoặc theo dõi dịch vụ |
| Trách nhiệm chính | Cung cấp khả năng tự phục vụ đáng tin cậy, an toàn và có thể mở rộng | Làm cho khả năng của nền tảng dễ tìm, dễ hiểu và dễ tiếp cận |
| Cách tương tác | API, workflow, CLI, Git và các giao diện khác | Chủ yếu qua trình duyệt web |
| Kết quả mong muốn | Công việc được thực hiện theo lộ trình chuẩn, có kiểm soát và có thể vận hành | Người dùng biết lựa chọn, gửi yêu cầu và theo dõi kết quả thuận tiện |
| Cách đánh giá | Tỷ lệ hoàn tất, thời gian cấp tài nguyên, độ tin cậy, mức tuân thủ và chi phí vận hành | Khả năng tìm thấy thông tin, tỷ lệ hoàn thành hành trình, mức dễ sử dụng và hài lòng |

Ranh giới giữa hai khái niệm nằm ở trách nhiệm, không nhất thiết ở ranh giới triển khai phần mềm. Một nhóm có thể phát triển Portal và API trong cùng một repository hoặc triển khai chúng như các dịch vụ riêng. Điều quan trọng là phân biệt giao diện trình bày với năng lực thực hiện và điều phối công việc.

## Platform và Portal phối hợp như thế nào?

Trong một kiến trúc phổ biến, Portal gọi API của Platform để thực hiện các yêu cầu. API xác thực người gọi, kiểm tra dữ liệu và quyền, sau đó tạo workflow. Workflow kết nối tới repository, pipeline, cloud hoặc hệ thống hạ tầng để thực hiện công việc. Trạng thái được lưu lại và cung cấp cho Portal hiển thị.

Ví dụ, một lập trình viên cần tạo dịch vụ `orders-api`:

1. Người dùng mở Portal và tìm template `web-service` trong catalog.
2. Portal giải thích template, yêu cầu thông tin tên dịch vụ và nhóm sở hữu.
3. Khi người dùng gửi biểu mẫu, Portal gọi self-service API của Platform.
4. Platform kiểm tra tên, quyền của nhóm, template và chính sách áp dụng.
5. Workflow tạo repository, cấu hình pipeline, đăng ký dịch vụ vào catalog và chuẩn bị môi trường theo yêu cầu.
6. Platform trả về mã operation; Portal hiển thị tiến độ và liên kết tới repository hoặc pipeline.
7. Khi thao tác hoàn tất, Portal hiển thị kết quả và những bước tiếp theo để nhóm phát triển tiếp tục.

Sơ đồ dưới đây mô tả mối quan hệ giữa giao diện và các năng lực thực hiện công việc:

```mermaid
flowchart TD
    U[Người phát triển] --> P[Internal Developer Portal]
    U --> C[CLI hoặc Git]
    P --> A[Self-service API của Platform]
    C --> A
    A --> V[Kiểm tra danh tính và chính sách]
    V --> W[Workflow điều phối]
    W --> T[Template và repository]
    W --> I[Cloud và hạ tầng]
    W --> D[CI/CD và triển khai]
    W --> O[Trạng thái operation và audit]
    O --> P
    O --> C
```

Portal là một lối vào. Người dùng có thể thực hiện một số công việc qua CLI, API hoặc Git mà không cần mở Portal. Chẳng hạn, lập trình viên có thể dùng CLI để kiểm tra cấu hình; pipeline có thể gọi API để yêu cầu môi trường kiểm thử; cấu hình dài hạn có thể được quản lý qua PR. Các lối vào này vẫn sử dụng năng lực và chính sách chung của Platform.

Điểm cốt yếu là Portal không nên tự triển khai một logic cấp phát riêng biệt chỉ tồn tại trong giao diện. Nếu Portal và CLI có quy tắc khác nhau, người dùng sẽ nhận được kết quả không nhất quán. API và workflow dùng chung giúp các giao diện cung cấp cùng một khả năng, trong khi mỗi giao diện tối ưu cách người dùng tương tác.

## Vì sao có Portal chưa chắc đã có Platform?

Một tổ chức có thể xây dựng Portal với trang chủ, danh sách dịch vụ, liên kết tài liệu và biểu mẫu gửi ticket. Portal như vậy vẫn có giá trị: nó gom thông tin về một nơi và giúp người dùng tìm đúng đầu mối. Nhưng nếu mọi yêu cầu sau đó đều được xử lý thủ công qua ticket, người dùng vẫn phải chờ đội khác thực hiện công việc và nền tảng chưa cung cấp đầy đủ khả năng tự phục vụ.

Hãy xem hai tình huống:

**Tình huống A: Portal chủ yếu để tra cứu.** Người dùng tìm thấy hướng dẫn tạo môi trường, điền biểu mẫu rồi gửi ticket. Đội vận hành đọc ticket, đăng nhập vào hệ thống hạ tầng và thực hiện các bước thủ công. Portal cải thiện khả năng tìm thông tin, nhưng năng lực cấp phát vẫn phụ thuộc nhiều vào thao tác của con người.

**Tình huống B: Portal kết nối với Platform.** Người dùng chọn môi trường trong Portal. Portal gọi API; Platform xác thực, kiểm tra quota và chính sách, tạo workflow, cấp tài nguyên và trả về trạng thái. Người dùng có thể theo dõi tiến độ và sử dụng môi trường khi hoàn tất. Đội nền tảng quản lý quy trình và chính sách một lần để nhiều nhóm có thể sử dụng.

Sự khác biệt không nằm ở vẻ ngoài của giao diện. Nó nằm ở việc yêu cầu có thể được xử lý qua một năng lực tự phục vụ đã được sản phẩm hóa, có quy tắc, trạng thái và khả năng vận hành hay không.

Điều này cũng không có nghĩa Portal phải tự động hóa mọi công việc ngay từ đầu. Một Portal có thể là bước đầu trong lộ trình phát triển Platform. Tổ chức có thể bắt đầu bằng catalog và tài liệu, chọn một hành trình có nhu cầu cao để tự động hóa, sau đó mở rộng API, workflow, template và chính sách. Cần mô tả rõ phần nào đã tự phục vụ và phần nào vẫn cần hỗ trợ thủ công để người dùng có kỳ vọng chính xác.

## Có Platform mà không có Portal được không?

Có. Một Platform vẫn có thể cung cấp API, CLI, template, workflow và quy trình qua Git mà không có một Portal riêng. Các nhóm phát triển có thể tương tác qua công cụ dòng lệnh, repository và pipeline. Điều này có thể phù hợp với tổ chức nhỏ, nhóm đã quen công cụ hoặc giai đoạn đầu khi số hành trình tự phục vụ còn ít.

Tuy nhiên, khi số dịch vụ, template, chính sách và nhóm người dùng tăng lên, thiếu một điểm khám phá tập trung có thể khiến người dùng khó biết năng lực nào đang được hỗ trợ. Họ phải nhớ tài liệu nằm ở đâu, gọi API nào, template nào còn được duy trì và ai chịu trách nhiệm. Portal có thể giảm chi phí tìm kiếm và giúp Platform dễ tiếp cận hơn.

Vì vậy, Portal là một lựa chọn sản phẩm quan trọng trong nhiều tổ chức, nhưng không phải định nghĩa của Platform. Một Platform trưởng thành có thể hỗ trợ nhiều giao diện, còn Portal là giao diện web thường được ưu tiên cho khám phá và hành trình có hướng dẫn.

## Ví dụ về công cụ và cách hiểu đúng vai trò

Các công cụ trên thị trường có thể hỗ trợ một hoặc nhiều phần của kiến trúc. Ví dụ, Backstage thường được dùng để xây dựng Developer Portal với catalog, plugin và template. Việc triển khai Backstage có thể giúp tổ chức có một giao diện tập trung, nhưng để hình thành Platform, tổ chức vẫn cần các API, workflow, tích hợp hạ tầng, chính sách và cơ chế vận hành đáp ứng nhu cầu thực tế.

Tương tự, một hệ thống CI/CD hoặc một cụm Kubernetes có thể là thành phần mà Platform sử dụng. Riêng từng công cụ đó chưa tự động trở thành Internal Developer Platform. Platform được tạo nên từ cách tổ chức và cung cấp các năng lực thành một sản phẩm nội bộ hoàn chỉnh, có lộ trình chuẩn và trải nghiệm nhất quán.

Khi đánh giá một công cụ, hãy hỏi nó đang cung cấp lớp nào: giao diện khám phá, catalog, template, API, điều phối workflow, chính sách hay tích hợp hạ tầng. Một công cụ có thể đảm nhiệm nhiều lớp, nhưng tên sản phẩm hoặc số lượng tính năng không thay thế việc xác định rõ năng lực mà người dùng cần.

## Phân chia trách nhiệm giữa đội Platform và đội phát triển Portal

Tùy quy mô tổ chức, cùng một đội có thể phụ trách cả Platform và Portal. Dù tổ chức theo mô hình nào, nên làm rõ các trách nhiệm sau:

| Trách nhiệm | Phần việc của Platform | Phần việc của Portal |
|---|---|---|
| Mô hình dịch vụ | Định nghĩa loại tài nguyên, vòng đời và hợp đồng nghiệp vụ | Trình bày mô hình theo cách người dùng dễ hiểu |
| Template | Duy trì nguồn template, phiên bản, kiểm tra và quy tắc sử dụng | Giúp tìm, so sánh và khởi chạy template |
| Self-service | Thực hiện API, xác thực, phân quyền và workflow | Thu thập đầu vào và gửi yêu cầu qua API |
| Chính sách | Thực thi quota, guardrail, phê duyệt và audit | Giải thích điều kiện, hiển thị kết quả kiểm tra |
| Trạng thái | Ghi nhận trạng thái có thẩm quyền và lỗi workflow | Hiển thị tiến độ, lỗi và bước tiếp theo |
| Tài liệu | Cung cấp nội dung chuẩn và hướng dẫn kỹ thuật | Tổ chức nội dung để người dùng tìm được đúng lúc |
| Phản hồi | Theo dõi độ tin cậy, hiệu quả cấp phát và chất lượng dịch vụ | Thu thập phản hồi về khả năng khám phá và sử dụng |

Sự phân chia này giúp tránh tình trạng Portal tự định nghĩa lại quy tắc nghiệp vụ hoặc Platform chỉ cung cấp API mà không quan tâm người dùng có tìm và hiểu được chúng hay không. Hai phần cần cùng thiết kế hành trình, nhưng mỗi phần có trách nhiệm rõ ràng.

## Đo lường Platform và Portal

Do mục tiêu khác nhau, chỉ số đánh giá cũng cần phản ánh đúng phạm vi.

Đối với **Platform**, nên theo dõi:

- Thời gian từ lúc gửi yêu cầu tới khi dịch vụ hoặc tài nguyên sẵn sàng.
- Tỷ lệ workflow hoàn tất thành công và số lần cần can thiệp thủ công.
- Độ tin cậy, thời gian gián đoạn và tỷ lệ lỗi của API hoặc các thành phần điều phối.
- Tỷ lệ yêu cầu đáp ứng chính sách, số trường hợp vi phạm và chất lượng audit.
- Chi phí vận hành trên mỗi dịch vụ hoặc mỗi lần cấp phát, khi có dữ liệu phù hợp.

Đối với **Portal**, nên theo dõi:

- Thời gian người dùng tìm thấy template hoặc hướng dẫn phù hợp.
- Tỷ lệ người dùng bắt đầu và hoàn thành một hành trình trên Portal.
- Tỷ lệ bỏ dở ở từng bước của biểu mẫu hoặc workflow.
- Số lượt tìm kiếm không có kết quả và nội dung thường bị người dùng hỏi lại.
- Mức hài lòng và phản hồi về khả năng khám phá, tính rõ ràng của trạng thái.

Một hành trình hoàn chỉnh cần được đo xuyên suốt. Nếu Portal có tỷ lệ gửi yêu cầu cao nhưng Platform thường xuyên thất bại khi cấp tài nguyên, trải nghiệm tổng thể vẫn kém. Ngược lại, Platform có API đáng tin cậy nhưng người dùng không tìm thấy cách sử dụng thì năng lực đó chưa tạo ra nhiều giá trị. Nên kết hợp chỉ số của cả hai lớp để tìm đúng điểm nghẽn.

## Những nhầm lẫn cần tránh

- **Coi Portal là toàn bộ Platform**: một giao diện đẹp chưa chứng minh đã có năng lực tự phục vụ. Hãy kiểm tra API, workflow, tích hợp, chính sách và vận hành phía sau.
- **Coi Platform chỉ là hạ tầng**: một cụm Kubernetes, tài khoản cloud hoặc pipeline riêng lẻ chưa tạo thành sản phẩm nội bộ. Cần có năng lực được tổ chức theo nhu cầu và hành trình của lập trình viên.
- **Đưa mọi logic vào Portal**: biểu mẫu có thể kiểm tra dữ liệu đầu vào, nhưng quyền và chính sách phải được thực thi tại backend có thẩm quyền.
- **Đo Portal và Platform bằng cùng một chỉ số**: số lượt truy cập không thể hiện độ tin cậy cấp phát; tỷ lệ workflow thành công cũng không cho biết người dùng có tìm được template hay không.
- **Cho rằng Platform bắt buộc phải có một Portal duy nhất**: người dùng có thể tiếp cận qua CLI, API hoặc Git. Portal cần phối hợp với các lối vào khác thay vì trở thành điểm nghẽn.
- **Đồng nhất mọi thứ mang tên IDP**: hãy viết rõ Internal Developer Platform, Internal Developer Portal hoặc Identity Provider theo đúng ngữ cảnh.

## Cách xác định tổ chức đang cần gì

Khi đánh giá nhu cầu, hãy bắt đầu từ trở ngại của lập trình viên thay vì bắt đầu bằng việc chọn một sản phẩm giao diện. Nếu người dùng không biết dịch vụ nào được hỗ trợ, tài liệu nằm ở đâu hoặc ai sở hữu thành phần, tổ chức có thể cần cải thiện catalog và Portal. Nếu họ tìm được hướng dẫn nhưng vẫn phải gửi ticket để tạo môi trường, vấn đề nằm ở năng lực tự phục vụ và workflow của Platform. Nếu API đã có nhưng các nhóm không biết cách dùng, cần cải thiện tài liệu, template, CLI hoặc Portal.

Có thể dùng các câu hỏi sau để xác định phạm vi:

1. Người dùng đang gặp khó khăn khi tìm thông tin, bắt đầu yêu cầu hay chờ công việc được thực hiện?
2. Công việc có thể được chuẩn hóa thành template hoặc workflow dùng lại không?
3. Có API hoặc cơ chế tự động nào thực hiện công việc với trạng thái rõ ràng chưa?
4. Quyền, quota và yêu cầu bảo vệ được thực thi ở đâu?
5. Người dùng có thể theo dõi kết quả qua Portal, CLI hoặc công cụ họ đang sử dụng không?
6. Có chỉ số nào cho biết hành trình đã nhanh hơn, tin cậy hơn và cần ít hỗ trợ thủ công hơn không?

Nếu trở ngại nằm ở khả năng thực hiện công việc, hãy ưu tiên phát triển năng lực Platform. Nếu năng lực đã có nhưng khó tìm hoặc khó sử dụng, hãy cải thiện Portal và các giao diện tương tác. Phần lớn tổ chức cần phát triển cả hai theo từng hành trình cụ thể: Platform cung cấp khả năng thực hiện có kiểm soát, còn Portal giúp lập trình viên tiếp cận và sử dụng khả năng đó một cách rõ ràng.
