# Tránh phụ thuộc vào portal duy nhất để thực hiện mọi thao tác

Trong module `DEVOPS_INTERNAL_DEVELOPER_PLATFORM`, Internal Developer Platform (IDP) giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Portal thường là nơi người dùng khám phá service catalog, chọn template, xem tài liệu và theo dõi trạng thái công việc. Tuy nhiên, nếu mọi thao tác đều bắt buộc đi qua portal, giao diện này có thể trở thành điểm nghẽn về trải nghiệm, khả năng mở rộng và độ sẵn sàng của toàn bộ nền tảng.

Một IDP bền vững cần cung cấp năng lực nền tảng qua những hợp đồng ổn định, đặc biệt là API và các cơ chế tự động hóa. Portal là một trong nhiều cách tiếp cận các năng lực đó. Lập trình viên cũng có thể làm việc từ CLI, IDE, pipeline CI/CD, GitOps hoặc tích hợp trực tiếp với API theo quyền được cấp. Các lối vào khác nhau phải dùng chung quy tắc bảo mật, chính sách, trạng thái và cơ chế kiểm toán.

Mục tiêu kiến trúc là giúp người dùng chọn cách làm việc phù hợp mà vẫn nhận được hành vi nhất quán. Đội nền tảng có thể thay đổi giao diện, bổ sung công cụ hoặc tích hợp quy trình mới mà không phải viết lại logic cấp phát tài nguyên, kiểm soát chính sách và triển khai ở từng nơi.

## 1. Vì sao không nên biến portal thành lối vào duy nhất?

Portal giải quyết một vấn đề quan trọng: tập hợp năng lực nền tảng vào một nơi dễ khám phá và có hướng dẫn. Người dùng mới có thể tìm dịch vụ, hiểu quy trình, chọn template và xem trạng thái mà không cần biết trước tên API hoặc câu lệnh. Đây là một lợi thế lớn, đặc biệt với các tác vụ ít được thực hiện hoặc cần giải thích nhiều.

Nhưng các nhóm phát triển không làm việc trong cùng một ngữ cảnh. Một lập trình viên có thể muốn khởi tạo dịch vụ ngay từ IDE. Một nhóm vận hành muốn khai báo môi trường bằng Git để thay đổi được review và lưu lịch sử. Một pipeline cần tự động yêu cầu artifact hoặc triển khai sau khi kiểm thử đạt. Một kỹ sư giàu kinh nghiệm có thể cần CLI để lặp lại thao tác trong script.

Nếu các trường hợp này đều phải mở portal và thao tác bằng tay, một số vấn đề sẽ xuất hiện:

- **Tăng ma sát trong quy trình:** người dùng phải rời IDE, terminal hoặc pipeline để thực hiện thao tác vốn có thể tự động hóa.
- **Khó tái sử dụng:** thao tác chỉ tồn tại dưới dạng tương tác giao diện khó đưa vào script, pipeline và quy trình lặp lại.
- **Tạo điểm nghẽn vận hành:** portal hoặc backend gắn chặt với portal trở thành điều kiện bắt buộc để thực hiện nhiều công việc.
- **Khó tích hợp:** hệ thống bên ngoài phải điều khiển giao diện hoặc xây dựng tích hợp riêng thay vì gọi một hợp đồng API rõ ràng.
- **Khó kiểm soát tính nhất quán:** nếu logic nghiệp vụ nằm rải rác trong frontend, CLI và pipeline, mỗi lối vào có thể áp dụng chính sách hoặc quy tắc khác nhau.
- **Giới hạn khả năng phát triển sản phẩm:** đội nền tảng phải sửa nhiều thành phần mỗi khi thêm một cách tương tác mới.

Portal cũng có thể gặp sự cố, cần bảo trì hoặc thay đổi giao diện. Nếu đây là con đường duy nhất, sự cố của portal có thể khiến người dùng không thể thực hiện cả những tác vụ nền tảng vẫn hoạt động bình thường. Kiến trúc cần giảm sự phụ thuộc này bằng cách tách năng lực nền tảng khỏi cách người dùng tương tác với nó.

## 2. Nguyên tắc: năng lực dùng chung, nhiều điểm truy cập

Một IDP có thể được tổ chức quanh các năng lực nền tảng có hợp đồng rõ ràng. Ví dụ: đăng ký dịch vụ, tạo dự án, yêu cầu môi trường, cấp tài nguyên, quản lý cấu hình, triển khai và truy xuất trạng thái. Mỗi năng lực được cung cấp bởi API hoặc dịch vụ phía sau; các giao diện gọi cùng năng lực đó.

Các điểm truy cập có thể gồm:

| Điểm truy cập | Trường hợp sử dụng phù hợp | Ví dụ |
|---|---|---|
| Portal | Khám phá, hướng dẫn, tác vụ cần biểu mẫu và theo dõi trực quan | Tìm template, xem chủ sở hữu dịch vụ, theo dõi yêu cầu |
| CLI | Tác vụ nhanh, lặp lại, có thể ghép lệnh | Tạo service từ template, xem trạng thái cấp phát |
| IDE extension | Thao tác ngay trong ngữ cảnh viết mã | Khởi tạo project, xem tài liệu và kiểm tra cấu hình |
| API | Tích hợp với công cụ hoặc hệ thống khác | Tạo yêu cầu cấp môi trường từ một hệ thống nội bộ |
| CI/CD pipeline | Tác vụ tự động gắn với vòng đời build và release | Đăng ký artifact, yêu cầu triển khai sau khi test thành công |
| GitOps | Quản lý trạng thái mong muốn qua thay đổi được lưu trong Git | Khai báo cấu hình môi trường, quyền hoặc tài nguyên theo repository |

Các giao diện này không nên tự triển khai lại quy tắc nghiệp vụ. Chúng chuyển yêu cầu đến cùng dịch vụ nền tảng, nơi xác thực danh tính, kiểm tra quyền, áp dụng chính sách, điều phối công việc và ghi nhận kết quả.

Có thể hình dung nguyên tắc này như sau:

~~~mermaid
flowchart TB
    U1[Portal] --> API[Platform API]
    U2[CLI] --> API
    U3[IDE Extension] --> API
    U4[CI/CD Pipeline] --> API
    U5[GitOps Controller] --> API
    API --> AUTH[Identity and Access Control]
    AUTH --> POLICY[Policy Evaluation]
    POLICY --> ORCH[Workflow and Orchestration]
    ORCH --> SVC[Platform Services]
    SVC --> INFRA[Cloud, Cluster, Registry and Runtime]
    API --> AUDIT[Audit and Operation Records]
    ORCH --> EVENTS[Events and Status]
    EVENTS --> PORTAL[Portal Status View]
~~~

Trong mô hình này, portal vẫn có thể là giao diện quan trọng nhất với người dùng mới. Nhưng các năng lực cốt lõi không phụ thuộc vào việc portal có đang mở hay không. CLI, pipeline và GitOps có thể thực hiện những hành động được phép thông qua cùng hợp đồng.

## 3. Tách giao diện khỏi logic nghiệp vụ

Một ranh giới kiến trúc quan trọng là không đặt logic cấp phát, kiểm tra quyền hoặc quy tắc triển khai chỉ trong frontend. Portal nên chịu trách nhiệm trình bày, hướng dẫn và thu thập thông tin. Backend mới là nơi thực thi các quy tắc dùng chung.

Ví dụ, khi người dùng tạo một dịch vụ, portal có thể hiển thị biểu mẫu chọn tên, loại dịch vụ, nhóm sở hữu và môi trường. CLI có thể nhận cùng thông tin qua tham số. Pipeline có thể gửi payload được tạo từ metadata của repository. Cả ba đều gọi API tạo dịch vụ, và backend thực hiện cùng các bước:

1. Xác thực danh tính của người gọi.
2. Kiểm tra người gọi có quyền tạo dịch vụ trong nhóm hoặc namespace đó không.
3. Xác thực dữ liệu đầu vào và các giá trị bắt buộc.
4. Đánh giá chính sách về loại dịch vụ, tài nguyên, dữ liệu và môi trường.
5. Tạo workflow hoặc yêu cầu cấp phát.
6. Ghi lại người yêu cầu, chính sách đã áp dụng và các bước thực hiện.
7. Trả về mã yêu cầu cùng trạng thái hoặc thông tin kết quả.

Nếu logic chỉ nằm trong portal, CLI có thể bỏ sót bước kiểm tra hoặc pipeline phải sao chép quy tắc bằng một đoạn script riêng. Khi chính sách thay đổi, các bản sao này dễ lệch nhau. Đưa logic vào backend giúp mọi lối vào tuân theo cùng một nguồn thực thi.

### Portal là lớp trải nghiệm và điều phối giao diện

Portal có thể kết hợp dữ liệu từ service catalog, tài liệu, API cấp phát, hệ thống CI/CD và công cụ quan sát để tạo một trải nghiệm thống nhất. Nó có thể hiển thị biểu mẫu, gợi ý giá trị hợp lệ, giải thích chính sách và theo dõi workflow dài.

Tuy vậy, frontend không nên là nơi duy nhất chứa quy trình nghiệp vụ. Một thao tác bắt đầu từ CLI hoặc GitOps vẫn phải có thể truy xuất trạng thái và kết quả qua API. Portal có thể đọc cùng trạng thái đó để hiển thị cho người dùng, nhưng không cần là thành phần bắt buộc để workflow chạy.

## 4. Thiết kế Platform API như hợp đồng sản phẩm

API là ranh giới quan trọng giữa năng lực nền tảng và các điểm truy cập. API tốt cần có cách sử dụng rõ ràng, hành vi ổn định và tài liệu đủ để nhóm khác tích hợp mà không phải hiểu cấu trúc nội bộ của đội nền tảng.

### Mô hình tài nguyên và thao tác

Nên mô hình hóa các đối tượng mà người dùng cần quản lý, chẳng hạn service, environment, deployment, resource request và template. API có thể cung cấp thao tác tạo, đọc, cập nhật hoặc yêu cầu hành động theo trạng thái của các đối tượng này.

Ví dụ, một API tạo yêu cầu môi trường có thể nhận dữ liệu tương tự:

~~~http
POST /platform/v1/environment-requests
Authorization: Bearer <token>
Idempotency-Key: 9b7a4c...
Content-Type: application/json

{
  "serviceId": "payments-api",
  "environment": "development",
  "region": "region-a",
  "profile": "standard"
}
~~~

Phản hồi có thể xác nhận yêu cầu đã được tiếp nhận:

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json

{
  "requestId": "req-4821",
  "status": "PENDING",
  "statusUrl": "/platform/v1/requests/req-4821"
}
~~~

Đây là ví dụ minh họa hợp đồng; tên endpoint, trường dữ liệu và trạng thái thực tế cần được chuẩn hóa theo sản phẩm. Điểm quan trọng là người gọi nhận được định danh ổn định để tiếp tục theo dõi, thay vì phải duy trì một phiên giao diện.

### Hành vi API cần dự đoán được

Các thao tác cấp phát hoặc triển khai thường kéo dài hơn thời gian một HTTP request. API nên phân biệt việc tiếp nhận yêu cầu với việc hoàn thành workflow. Mẫu bất đồng bộ thường phù hợp:

- Trả về mã yêu cầu khi hệ thống đã chấp nhận xử lý.
- Cung cấp endpoint hoặc sự kiện để theo dõi trạng thái.
- Xác định trạng thái rõ ràng như pending, running, succeeded, failed hoặc cancelled.
- Trả về lỗi có mã, nguyên nhân và hướng xử lý.
- Có cơ chế hủy hoặc thử lại khi phù hợp với loại tác vụ.

Với thao tác có thể được gửi lại do timeout hoặc lỗi mạng, cần xem xét idempotency. Khóa idempotency giúp hệ thống nhận biết những lần gửi lại của cùng một yêu cầu, tránh tạo trùng tài nguyên hoặc triển khai lặp ngoài ý muốn. Cần xác định phạm vi và thời gian lưu khóa, cũng như cách xử lý khi cùng khóa được gửi với nội dung khác.

### Quản lý phiên bản và tương thích

CLI, portal, IDE và pipeline có thể được phát hành theo chu kỳ khác nhau. Nếu API thay đổi đột ngột, một số điểm truy cập sẽ ngừng hoạt động. Vì vậy, API cần quy tắc versioning, thời gian hỗ trợ phiên bản cũ, thông báo thay đổi và hướng dẫn nâng cấp.

Thay đổi bổ sung trường tùy chọn thường dễ tương thích hơn việc đổi ý nghĩa trường hiện có hoặc xóa endpoint. Đội nền tảng nên định nghĩa hợp đồng bằng OpenAPI hoặc một định dạng tương đương, công bố ví dụ request/response, lỗi có thể gặp và quyền cần có. Client có thể được sinh tự động từ hợp đồng để giảm khác biệt giữa các cách tích hợp.

## 5. Chọn đúng cơ chế cho từng loại công việc

Không phải mọi tác vụ đều cần được thực hiện theo cùng một kiểu tương tác. Portal, API, CLI và GitOps có điểm mạnh khác nhau.

### Tác vụ tương tác và khám phá

Portal phù hợp khi người dùng cần tìm hiểu lựa chọn, so sánh template, đọc hướng dẫn hoặc thực hiện tác vụ ít thường xuyên. Biểu mẫu có thể kiểm tra dữ liệu và giải thích hậu quả trước khi gửi yêu cầu. Với tác vụ cần nhiều ngữ cảnh, portal có thể kết hợp tài liệu, thông tin chủ sở hữu và trạng thái liên quan.

### Tác vụ lặp lại và có thể tự động hóa

CLI phù hợp với thao tác thường xuyên, có tham số rõ ràng và cần ghép vào script. Ví dụ:

~~~bash
idp service create \
  --name payments-api \
  --template web-service \
  --owner team-payments

idp request status req-4821
~~~

CLI nên là client của Platform API, có xác thực rõ ràng, thông báo lỗi dễ hiểu và cách xử lý đầu ra ổn định cho script. Không nên nhúng token dài hạn vào script hoặc ghi secret ra log.

### Tác vụ gắn với vòng đời mã nguồn

IDE extension có thể giúp lập trình viên tìm template, kiểm tra metadata và mở tài liệu trong ngữ cảnh đang làm việc. Extension cần gọi API theo danh tính người dùng hoặc cơ chế ủy quyền được tổ chức phê duyệt. Khi IDE không kết nối được, người dùng cần biết thao tác nào chưa được gửi và cách tiếp tục.

Pipeline CI/CD phù hợp với các bước tự động như đăng ký artifact, yêu cầu môi trường kiểm thử hoặc triển khai khi điều kiện đạt. Danh tính của pipeline cần tách biệt với tài khoản cá nhân, có phạm vi quyền tối thiểu và được truy vết theo repository, workflow và phiên bản.

### Tác vụ quản lý trạng thái mong muốn

GitOps phù hợp khi cấu hình hoặc trạng thái mong muốn cần được review, lưu lịch sử và đối chiếu. Người dùng khai báo thay đổi trong repository; controller đọc trạng thái mong muốn, kiểm tra chính sách và hội tụ hệ thống về trạng thái đó.

GitOps không có nghĩa là mọi hành động đều phải đi qua một pull request. Những thao tác khẩn cấp hoặc tác vụ có tính tương tác có thể cần cơ chế khác, nhưng phải được ghi nhận và đồng bộ lại để tránh sai lệch giữa trạng thái thực tế và khai báo trong Git.

## 6. Giữ chính sách và bảo mật nhất quán trên mọi lối vào

Nhiều điểm truy cập chỉ hữu ích khi không tạo ra nhiều con đường vượt qua kiểm soát. Nếu portal kiểm tra quyền nhưng API không làm điều đó, việc cung cấp API trực tiếp sẽ tạo ra rủi ro. Ngược lại, nếu CLI, IDE và pipeline phải tự xây dựng cơ chế bảo mật riêng, chi phí vận hành và nguy cơ sai lệch sẽ tăng.

Nên đặt các kiểm soát dùng chung tại backend và các thành phần hạ tầng tin cậy:

- **Xác thực:** xác định người dùng hoặc workload đang gọi API. Có thể sử dụng cơ chế liên kết danh tính được tổ chức hỗ trợ, token ngắn hạn và xác thực workload.
- **Ủy quyền:** kiểm tra quyền theo người dùng, nhóm, service, môi trường và hành động. Không dựa vào việc giao diện đã ẩn nút hay chưa.
- **Policy as code:** áp dụng chính sách tài nguyên, vùng triển khai, loại dịch vụ, phân loại dữ liệu và điều kiện phê duyệt tại điểm thực thi.
- **Quản lý secret:** không đưa secret vào template công khai, tham số dòng lệnh hoặc log; sử dụng kho secret và cơ chế cấp quyền phù hợp.
- **Audit:** ghi lại danh tính, hành động, đối tượng, thời điểm, kết quả và quyết định chính sách.
- **Rate limiting và quota:** giới hạn tốc độ hoặc mức tiêu thụ để bảo vệ API và tài nguyên dùng chung.
- **Phân tách môi trường:** áp dụng quyền và điều kiện khác nhau cho development, staging và production.

Một yêu cầu bị từ chối cần trả về thông tin đủ hữu ích để người dùng hiểu điều kiện chưa đạt và cách khắc phục. Không nên trả về dữ liệu nội bộ nhạy cảm hoặc chi tiết có thể làm lộ cấu hình bảo mật. Cùng một yêu cầu gửi từ portal hay CLI phải nhận cùng quyết định chính sách, cùng mã lỗi và cùng khả năng truy vết.

## 7. Trạng thái workflow không thuộc sở hữu của portal

Một thao tác tạo dịch vụ hoặc cấp môi trường có thể chạy qua nhiều bước và phụ thuộc vào hệ thống bên ngoài. Nếu trạng thái chỉ được lưu trong phiên portal, người dùng mất khả năng theo dõi khi đóng trình duyệt hoặc chuyển sang CLI.

Nên lưu trạng thái workflow ở backend và cung cấp một định danh yêu cầu có thể truy cập từ mọi điểm vào. Các thành phần có thể theo dõi bằng polling API, webhook hoặc sự kiện tùy theo nhu cầu.

Ví dụ, quy trình cấp môi trường có thể gồm các bước:

1. Tiếp nhận và xác thực yêu cầu.
2. Kiểm tra quyền và chính sách.
3. Xác định quota và profile tài nguyên.
4. Gọi hệ thống cloud hoặc cluster để cấp phát.
5. Chờ tài nguyên sẵn sàng và chạy kiểm tra sau cấp phát.
6. Ghi nhận kết quả, thông tin truy cập và audit event.

Portal có thể hiển thị thanh tiến trình. CLI có thể in trạng thái hiện tại. Pipeline có thể chờ đến khi request thành công hoặc thất bại. Tất cả đều đọc cùng trạng thái workflow.

Webhook giúp hệ thống bên ngoài nhận thông báo khi trạng thái thay đổi, nhưng cần xác thực chữ ký hoặc cơ chế tin cậy, xử lý retry và tránh xử lý trùng. Event stream có thể phù hợp khi có nhiều consumer. Dù dùng cơ chế nào, trạng thái cuối cùng vẫn cần truy vấn được từ API để xử lý trường hợp thông báo bị mất.

## 8. Tránh tạo điểm lỗi tập trung mới ở backend

Tách portal khỏi logic nghiệp vụ giảm phụ thuộc vào giao diện, nhưng không tự động bảo đảm toàn bộ IDP có độ sẵn sàng cao. Nếu Platform API, identity provider hoặc workflow engine là điểm lỗi tập trung, nhiều lối truy cập vẫn có thể bị ảnh hưởng cùng lúc.

Đội nền tảng cần xác định các thành phần trên đường đi của tác vụ và mức ảnh hưởng khi từng thành phần gặp sự cố:

- Portal ngừng hoạt động nhưng API vẫn sẵn sàng: CLI và pipeline có thể tiếp tục những thao tác được phép.
- API gateway hoặc Platform API gặp sự cố: nhiều client có thể bị ảnh hưởng; cần khả năng mở rộng, health check, timeout và triển khai an toàn.
- Workflow engine bị gián đoạn: yêu cầu mới có thể được từ chối hoặc xếp hàng; trạng thái của workflow đang chạy cần được bảo toàn.
- Hệ thống cloud hoặc cluster không sẵn sàng: nền tảng cần trả trạng thái chờ hoặc lỗi rõ ràng, tránh báo thành công khi tài nguyên chưa sẵn sàng.
- Identity provider gặp sự cố: cần xác định chính sách fail-closed cho hành động nhạy cảm và cách xử lý an toàn cho các tác vụ đọc thông tin ít rủi ro.

Không nên thêm cơ chế cache hoặc cho phép tiếp tục thao tác khi chưa xác thực chỉ để tăng tính sẵn sàng. Mỗi hành vi suy giảm cần được thiết kế theo loại dữ liệu và mức độ rủi ro. Chẳng hạn, có thể cho phép xem tài liệu tĩnh khi portal mất kết nối, nhưng không tiếp tục cấp quyền hoặc tạo tài nguyên nếu không thể xác minh chính sách.

Các API cần timeout, retry có giới hạn và backoff để tránh tạo tải dây chuyền. Những thao tác ghi phải được thiết kế để chịu được retry. Hệ thống cần theo dõi độ trễ, tỷ lệ lỗi, số workflow tồn đọng và mức sử dụng quota. SLO nên gắn với hành trình thực tế, ví dụ khả năng tiếp nhận yêu cầu hoặc khả năng đọc trạng thái, thay vì chỉ đo thời gian phản hồi của trang chủ portal.

## 9. Quản lý catalog, tài liệu và khả năng khám phá xuyên suốt

Khi có nhiều điểm truy cập, người dùng vẫn cần biết nên dùng công cụ nào, API nào và lộ trình nào được hỗ trợ. Nhiều lối vào không nên đồng nghĩa với nhiều nguồn thông tin mâu thuẫn.

Service catalog có thể là nguồn thông tin chung về dịch vụ, chủ sở hữu, vòng đời, tài liệu, phụ thuộc và năng lực nền tảng đã tích hợp. Portal thường là nơi trình bày catalog thuận tiện nhất, nhưng dữ liệu catalog nên được cung cấp qua API hoặc nguồn dữ liệu có thể tích hợp.

Tài liệu nên giải thích:

- Tác vụ nào phù hợp với portal, CLI, IDE, API hoặc GitOps.
- Cách xác thực và quyền tối thiểu cần có.
- Ví dụ lệnh, request, phản hồi và trạng thái.
- Cách xử lý lỗi phổ biến và tìm mã yêu cầu.
- Hạn mức, điều kiện sử dụng và chính sách áp dụng.
- Phiên bản được hỗ trợ và thời điểm ngừng hỗ trợ.

Một client có thể cung cấp liên kết tới cùng tài liệu hoặc tham chiếu mã lỗi chung. Khi một API thay đổi, portal, CLI và tài liệu cần cập nhật theo kế hoạch phát hành có phối hợp. Tài liệu API có thể được sinh từ schema, nhưng hướng dẫn tác vụ vẫn cần giải thích mục tiêu và bối cảnh sử dụng.

## 10. Ví dụ: tạo và triển khai dịch vụ qua nhiều điểm truy cập

Giả sử một nhóm cần tạo dịch vụ `orders-api` từ template chuẩn và triển khai lên môi trường development.

**Cách 1: từ portal.** Lập trình viên tìm template web service, điền tên dịch vụ và nhóm sở hữu, xem trước tài nguyên sẽ tạo rồi gửi yêu cầu. Portal gọi Platform API và hiển thị mã request để theo dõi.

**Cách 2: từ CLI.** Lập trình viên đang làm việc trong terminal chạy lệnh tạo service. CLI gửi cùng dữ liệu đến API, nhận mã request và hiển thị trạng thái. Người dùng có thể đưa lệnh vào script khởi tạo repository của nhóm.

**Cách 3: từ GitOps.** Nhóm tạo một thay đổi trong repository cấu hình, khai báo dịch vụ và profile môi trường. Pull request được review; sau khi merge, controller đọc cấu hình, kiểm tra chính sách và tạo yêu cầu thông qua API.

Dù bắt đầu từ đâu, backend đều kiểm tra danh tính, quyền, dữ liệu đầu vào và chính sách. Workflow tạo repository, cấu hình pipeline, đăng ký catalog và cấp tài nguyên theo cùng quy tắc. Trạng thái được lưu tập trung và có thể xem qua portal, CLI hoặc API.

Nếu portal đang bảo trì, nhóm vẫn có thể tạo yêu cầu qua CLI hoặc GitOps nếu những thành phần tương ứng còn sẵn sàng. Nếu Platform API đang gặp sự cố, các client cần thông báo lỗi rõ ràng và không tự tuyên bố thao tác đã hoàn tất. Cơ chế retry phải tránh tạo trùng yêu cầu.

## 11. Lộ trình xây dựng kiến trúc đa điểm truy cập

Không cần triển khai tất cả client ngay từ đầu. Đội nền tảng có thể tiến hành theo từng bước:

1. **Xác định năng lực cốt lõi:** chọn các hành trình thường gặp như tạo service, cấp môi trường, triển khai và truy vấn trạng thái.
2. **Tách logic khỏi portal:** chuyển quy tắc nghiệp vụ và thao tác hệ thống sang backend có thể gọi độc lập.
3. **Thiết kế API đầu tiên:** mô hình hóa tài nguyên, trạng thái, lỗi, quyền, versioning và tính idempotent.
4. **Chuẩn hóa bảo mật:** dùng chung xác thực, ủy quyền, policy và audit cho mọi client.
5. **Xây dựng một client bổ sung:** thường bắt đầu bằng CLI hoặc tích hợp pipeline cho một hành trình có giá trị rõ.
6. **Bổ sung GitOps hoặc IDE:** lựa chọn dựa trên thói quen làm việc và loại tác vụ của nhóm phát triển.
7. **Đo và cải tiến:** theo dõi mức sử dụng, tỷ lệ hoàn tất, lỗi, độ trễ và nỗ lực của người dùng theo từng điểm truy cập.

Mỗi giai đoạn nên có nhóm thử nghiệm và tiêu chí chấp nhận. Ví dụ, khi bổ sung CLI cho tác vụ tạo service, cần xác minh rằng quyền và chính sách giống portal, lỗi có thể hiểu được, thao tác gửi lại không tạo trùng và trạng thái có thể tra cứu sau khi terminal đóng.

## 12. Đo hiệu quả của kiến trúc nhiều điểm truy cập

Đếm số client hoặc số endpoint chưa đủ để đánh giá kiến trúc. Cần đo xem người dùng có hoàn thành công việc dễ hơn, quy trình có nhất quán và đội nền tảng có giảm chi phí duy trì tích hợp hay không.

| Nhóm đo lường | Ví dụ chỉ số | Ý nghĩa |
|---|---|---|
| Tiếp cận năng lực | Tỷ lệ hành trình quan trọng có API được hỗ trợ; số client đang sử dụng API | Năng lực có thể tiếp cận qua các ngữ cảnh phù hợp không? |
| Hiệu quả công việc | Thời gian hoàn tất tác vụ; số bước thủ công; tỷ lệ yêu cầu thành công | Người dùng có hoàn thành nhanh và ổn định hơn không? |
| Tính nhất quán | Tỷ lệ yêu cầu có cùng kết quả chính sách giữa các client; số lỗi do khác biệt client | Các lối vào có thực thi cùng hợp đồng không? |
| Độ tin cậy | Availability và latency của API; tỷ lệ workflow thất bại; số request tồn đọng | Backend có đáp ứng được các hành trình không? |
| Trải nghiệm | Tỷ lệ tác vụ phải chuyển sang portal; điểm nỗ lực; yêu cầu hỗ trợ theo client | Người dùng có gặp ma sát khi chọn điểm truy cập không? |
| Chi phí duy trì | Thời gian phát hành client; số tích hợp riêng phải bảo trì; lỗi do API không tương thích | Kiến trúc có giúp mở rộng cách sử dụng với chi phí hợp lý không? |

Cần diễn giải số liệu theo bối cảnh. Tỷ lệ sử dụng portal cao không tự động là vấn đề; người dùng mới hoặc tác vụ cần khám phá có thể thích giao diện trực quan. Điều cần theo dõi là liệu những tác vụ tự động hóa và lặp lại có bị buộc phải thao tác bằng tay hay không, và các client khác có gặp khác biệt về chính sách hoặc độ tin cậy không.

## 13. Những sai lầm cần tránh

- **Chỉ tạo thêm client nhưng không có API dùng chung:** CLI hoặc IDE sẽ phải gọi endpoint nội bộ của portal hay sao chép logic, làm tăng phụ thuộc.
- **Đưa toàn bộ logic vào API gateway:** gateway nên xử lý định tuyến và các chính sách xuyên suốt phù hợp; workflow và quy tắc miền cần có ranh giới dịch vụ rõ ràng.
- **Cho phép API bỏ qua kiểm soát của portal:** mọi hành động phải được xác thực, ủy quyền và đánh giá chính sách tại backend.
- **Dùng API nội bộ không có hợp đồng ổn định:** thay đổi không báo trước khiến client và tích hợp dễ hỏng.
- **Chỉ hỗ trợ thao tác đồng bộ:** tác vụ dài có thể timeout; cần request ID và trạng thái workflow có thể truy vấn.
- **Không thiết kế idempotency và retry:** lỗi mạng có thể khiến người dùng gửi lại và tạo trùng tài nguyên.
- **Đồng nhất nhiều điểm truy cập với phân tán logic:** nhiều client nên dùng chung năng lực và quy tắc; phân tán phần thực thi sẽ làm hệ thống khó kiểm soát.
- **Bỏ qua trải nghiệm tài liệu:** API có thể đúng về kỹ thuật nhưng khó sử dụng nếu thiếu ví dụ, hướng dẫn quyền và cách xử lý lỗi.

## 14. Tiêu chí của một kiến trúc IDP không phụ thuộc portal

Một kiến trúc đáp ứng mục tiêu này thường có những đặc điểm sau:

- Các năng lực nền tảng được mô hình hóa thành API hoặc hợp đồng có thể tích hợp.
- Portal, CLI, IDE, pipeline và GitOps dùng chung backend cho các thao tác tương đương.
- Logic nghiệp vụ, xác thực, ủy quyền, chính sách và audit được thực thi ở nơi tin cậy.
- Tác vụ dài có mã yêu cầu và trạng thái độc lập với phiên giao diện.
- API có versioning, tài liệu, mã lỗi và quy tắc tương thích rõ ràng.
- Người dùng có thể chọn điểm truy cập phù hợp với công việc và quyền được cấp.
- Sự cố portal không làm ngừng những năng lực backend vẫn hoạt động và được phép sử dụng.
- Các thành phần backend quan trọng có mục tiêu độ tin cậy, giám sát và phương án xử lý lỗi.

Khi thiết kế theo những nguyên tắc này, portal trở thành một trải nghiệm có giá trị trong hệ sinh thái IDP thay vì là cổng bắt buộc của mọi hành động. Đội nền tảng có thể bổ sung cách tương tác mới, tích hợp công cụ của nhóm phát triển và tự động hóa quy trình mà vẫn giữ được một nguồn thực thi thống nhất cho năng lực, chính sách và trạng thái của nền tảng.

