# Service mesh, danh tính workload và giới hạn của xác thực tầng hạ tầng

Service mesh là một mô hình hạ tầng giúp các dịch vụ giao tiếp với nhau qua những thành phần trung gian có khả năng áp dụng chính sách kết nối, xác thực, mã hóa, quan sát và kiểm soát lưu lượng. Trong nhiều kiến trúc, mỗi workload có một danh tính mật mã riêng. Các thành phần mạng của mesh sử dụng chứng chỉ và mTLS để xác minh peer, thiết lập kênh được bảo vệ và áp dụng chính sách giữa các dịch vụ.

Cách tiếp cận này giúp giảm sự phụ thuộc vào mạng nội bộ được mặc định tin cậy. Tuy nhiên, một kết nối mTLS thành công chỉ chứng minh peer ở đầu kia của phiên có danh tính mật mã được chấp nhận theo chính sách. Nó không tự chứng minh người dùng cuối là ai, yêu cầu nghiệp vụ có hợp lệ không, workload đã được cấu hình an toàn không, hay principal đó được phép truy cập mọi tài nguyên.

Bài học thuộc module SECURITY_AUTHENTICATION_CERTIFICATE_AUTHENTICATION, chương Ứng dụng và kiến trúc triển khai. Nội dung trình bày service mesh, danh tính workload và giới hạn của xác thực tầng hạ tầng ở mức bảo mật chung, độc lập với ngôn ngữ lập trình và nền tảng triển khai.

Sau bài học, người học có thể:

- Giải thích vai trò của service mesh và danh tính workload trong giao tiếp dịch vụ.
- Phân biệt danh tính workload với địa chỉ mạng, danh tính máy chủ và danh tính người dùng.
- Mô tả cách chứng chỉ và mTLS xác thực hai workload.
- Giải thích trust domain, nguồn cấp danh tính, cấp phát và luân chuyển chứng chỉ.
- Thiết kế chính sách xác thực và phân quyền giữa các dịch vụ theo nguyên tắc quyền tối thiểu.
- Nhận diện giới hạn của xác thực tầng hạ tầng và các rủi ro khi workload bị xâm nhập.
- Phối hợp mTLS với xác thực người dùng, authorization ứng dụng và kiểm soát dữ liệu.
- Xây dựng kiểm thử cho danh tính sai, trust domain không được phép, quyền vượt phạm vi và lỗi thu hồi.

## 1. Service mesh giải quyết vấn đề gì?

Trong hệ thống phân tán, một ứng dụng thường gồm nhiều dịch vụ độc lập. Các dịch vụ giao tiếp qua mạng, có thể được triển khai ở nhiều máy, vùng hoặc cụm khác nhau. Mỗi dịch vụ cần xác minh dịch vụ đối tác, bảo vệ dữ liệu khi truyền và kiểm soát những lời gọi được phép.

Nếu mỗi dịch vụ tự triển khai xác thực, mã hóa, retry, timeout, telemetry và chính sách lưu lượng theo cách riêng, cấu hình dễ không đồng nhất. Một số kết nối có thể dùng TLS, số khác lại không; một dịch vụ có thể xác minh chứng chỉ đầy đủ trong khi dịch vụ khác bỏ qua hostname hoặc trust chain. Việc quản lý danh tính và vòng đời chứng chỉ cũng trở nên phân tán.

Service mesh đưa một phần chức năng giao tiếp dịch vụ vào lớp hạ tầng dùng chung. Tùy kiến trúc, mesh có thể bao gồm:

- Thành phần xử lý lưu lượng gần workload, thường được gọi là data plane.
- Thành phần quản lý cấu hình, chính sách và cấp phát danh tính, thường được gọi là control plane.
- Cơ chế xác minh workload hoặc môi trường triển khai trước khi cấp danh tính.
- Hệ thống phát hành, phân phối, luân chuyển và thu hồi chứng chỉ.
- Cơ chế áp dụng mTLS và chính sách giao tiếp giữa các workload.
- Công cụ quan sát để ghi nhận kết nối, lỗi xác thực và quyết định chính sách.

Service mesh có thể giúp áp dụng chính sách nhất quán giữa các dịch vụ mà không yêu cầu mọi nhóm phát triển tự xây dựng toàn bộ cơ chế truyền thông bảo mật. Tuy nhiên, mesh cũng trở thành một phần quan trọng của miền tin cậy. Nếu control plane, hệ thống cấp danh tính hoặc thành phần xử lý lưu lượng bị xâm nhập, phạm vi ảnh hưởng có thể lớn.

## 2. Danh tính workload là gì?

Workload là một đơn vị xử lý đang thực hiện công việc trong hệ thống, ví dụ một dịch vụ, tiến trình nền, tác vụ tự động, thành phần xử lý dữ liệu hoặc một instance của ứng dụng. Danh tính workload là định danh được gán cho đơn vị đó để các thành phần khác có thể xác thực và áp dụng chính sách.

Danh tính workload khác với địa chỉ IP hoặc tên máy:

- Địa chỉ IP mô tả điểm định tuyến tại một thời điểm; nó có thể thay đổi hoặc được dùng lại.
- Tên máy mô tả một tài nguyên hạ tầng, không nhất thiết xác định ứng dụng đang chạy trên đó.
- Danh tính workload mô tả chủ thể dịch vụ theo một miền tin cậy và quy tắc cấp phát được quản trị.
- Danh tính người dùng mô tả cá nhân hoặc tài khoản đang thực hiện hành động; nó không tự động giống danh tính workload gửi yêu cầu.

Ví dụ, một workload có thể có định danh logic như:

~~~text
trust-domain: corp.example
namespace: finance
service: invoice-reader
environment: production
workload-id: invoice-reader-v3
~~~

Đây là mô hình minh họa. Hệ thống thực tế cần xác định cú pháp và nguồn cấp phát định danh. Điều quan trọng là định danh phải có tính duy nhất trong phạm vi đã quy định, có chủ sở hữu, có vòng đời và không thể được một workload bất kỳ tự chọn để nhận quyền cao hơn.

### Danh tính cần ổn định theo vai trò, không phụ thuộc vị trí tạm thời

Một workload có thể được di chuyển giữa các máy hoặc được tạo lại sau khi mở rộng quy mô. Nếu danh tính chỉ gắn với địa chỉ IP hoặc máy chủ vật lý, việc di chuyển có thể làm thay đổi danh tính hoặc dẫn tới cấp nhầm quyền khi địa chỉ được tái sử dụng.

Danh tính workload nên phản ánh vai trò và miền quản trị của workload, trong khi nguồn cấp danh tính phải xác minh workload thực sự được triển khai trong phạm vi đó. Tính ổn định không có nghĩa một danh tính được chia sẻ vô hạn giữa nhiều workload độc lập. Nếu cần truy vết và giới hạn phạm vi ảnh hưởng, có thể cấp danh tính riêng cho từng workload hoặc từng nhóm instance theo chính sách.

## 3. Trust domain và phạm vi danh tính

Trust domain là miền trong đó các định danh và chứng cứ xác thực được diễn giải theo một hệ thống tin cậy chung. Hai workload có thể cùng dùng định dạng chứng chỉ nhưng thuộc các trust domain khác nhau; điều đó không làm chúng tự động tin cậy lẫn nhau.

Trust domain giúp phân biệt:

- Tổ chức hoặc đơn vị quản trị cấp danh tính.
- Namespace và loại workload được phép.
- CA hoặc hệ thống phát hành chứng chỉ.
- Chính sách xác thực và phân quyền.
- Phạm vi mà một danh tính có ý nghĩa.

Ví dụ, môi trường thử nghiệm và sản xuất có thể dùng các miền tin cậy khác nhau. Một workload thử nghiệm không được chấp nhận trong sản xuất chỉ vì tên dịch vụ giống nhau. Tương tự, một đối tác có thể được tin cậy cho một API cụ thể nhưng không được đưa vào miền tin cậy chung của toàn bộ hệ thống.

Một chính sách cần nêu rõ:

1. Trust domain nào được chấp nhận cho từng dịch vụ.
2. Danh tính workload nào được phép gọi dịch vụ đích.
3. CA hoặc issuer nào được phép cấp danh tính đó.
4. Namespace và loại subject nào được phép.
5. Có cho phép giao tiếp xuyên trust domain hay không.
6. Nếu có, cơ chế ánh xạ danh tính và phạm vi quyền được giới hạn thế nào.

Không nên chấp nhận mọi chứng chỉ có thể xây dựng đường dẫn tới một CA được tin rộng rãi. Xác thực workload cần giới hạn issuer và namespace theo đúng mục đích của kết nối.

## 4. Cấp danh tính và xác minh workload

Trước khi cấp chứng chỉ cho workload, hệ thống cấp danh tính cần xác minh workload đủ điều kiện nhận danh tính được yêu cầu. Quá trình này thường được gọi là attestation hoặc xác minh nguồn gốc workload.

Nguồn chứng cứ có thể bao gồm:

- Danh tính của môi trường thực thi hoặc máy chủ.
- Thông tin workload được triển khai từ hệ thống điều phối.
- Namespace, service account hoặc đơn vị triển khai.
- Thuộc tính của image hoặc artifact đã được phê duyệt.
- Thông tin về môi trường, cụm hoặc tài nguyên.
- Bằng chứng từ nền tảng bảo vệ hoặc cơ chế phần cứng, nếu kiến trúc sử dụng.

Nguồn chứng cứ và mức độ bảo đảm khác nhau theo môi trường. Việc một workload chạy trên máy chủ được quản lý không tự chứng minh image hoặc cấu hình của nó an toàn. Attestation cần xác minh các thuộc tính thực sự được chính sách yêu cầu, không dựa vào một nhãn hoặc tên do workload tự khai.

### Luồng cấp danh tính khái quát

~~~text
Workload khởi tạo yêu cầu danh tính
                |
                v
Nguồn cấp danh tính xác minh môi trường
và thuộc tính workload
                |
                v
Đối chiếu trust domain, namespace,
service identity và chính sách
                |
          +-----+-----+
          |           |
        Đạt         Không đạt
          |           |
          v           v
Tạo/cấp chứng chỉ   Từ chối cấp
và private key      danh tính
          |
          v
Phân phối an toàn tới workload
          |
          v
Workload dùng danh tính trong mTLS
~~~

Khóa riêng nên được tạo và giữ trong môi trường bảo vệ phù hợp. Nếu kiến trúc cho phép, ưu tiên tạo khóa tại workload hoặc thiết bị bảo vệ để tránh truyền khóa riêng qua nhiều thành phần. Nếu khóa được cấp hoặc phân phối từ xa, phải có cơ chế bảo vệ, kiểm soát truy cập và kiểm toán phù hợp.

### Không để workload tự chọn danh tính tùy ý

Yêu cầu cấp danh tính cần được ràng buộc với bằng chứng workload và chính sách cấp phát. Nếu một workload có thể tự yêu cầu định danh của dịch vụ quản trị hoặc workload thanh toán mà không có xác minh, cơ chế cấp chứng chỉ sẽ trở thành đường leo thang quyền.

Cần kiểm tra quyền yêu cầu danh tính, namespace, service identity, môi trường và quan hệ giữa workload với chủ sở hữu. Những thuộc tính này phải đến từ nguồn có thẩm quyền, không chỉ từ dữ liệu trong yêu cầu cấp chứng chỉ.

## 5. Chứng chỉ workload và mTLS

Chứng chỉ workload thường mang khóa công khai và một định danh đã được xác minh trong Subject hoặc SAN theo profile. Chứng chỉ được ký bởi issuer thuộc trust domain được chấp nhận. Workload giữ khóa riêng và dùng nó để chứng minh quyền sử dụng khóa trong phiên TLS.

Mutual TLS (mTLS) là TLS trong đó hai bên xác thực lẫn nhau bằng chứng chỉ hoặc cơ chế xác thực client tương ứng. Trong giao tiếp dịch vụ:

- Workload A xác minh chứng chỉ server của workload B.
- Workload B xác minh chứng chỉ client của workload A.
- Hai bên xác minh trust chain, danh tính, mục đích và trạng thái chứng chỉ theo chính sách.
- Sau khi bắt tay thành công, hai bên có kênh được mã hóa và xác thực peer.

~~~text
Workload A                                      Workload B
    |                                                |
    |------------- TLS ClientHello ----------------->|
    |<------------ ServerHello ----------------------|
    |<------------ Certificate (B) ------------------|
    |<------------ CertificateVerify ----------------|
    |<------------ Certificate request (nếu cần) ----|
    |------------- Certificate (A) ----------------->|
    |------------- CertificateVerify -------------->|
    |<------------ Finished ------------------------>|
    |                                                |
    |      Hai bên xác minh danh tính và chính sách  |
    |                                                |
    |========== Kênh dữ liệu được bảo vệ ============|
~~~

Sơ đồ chỉ minh họa luồng xác thực hai chiều; thông điệp cụ thể và thứ tự phụ thuộc phiên bản TLS và chế độ bắt tay. Điều quan trọng là mỗi bên phải xác minh chứng chỉ của peer theo trust domain và mục đích được cấu hình.

mTLS giúp giảm nguy cơ một workload không được phép giả mạo dịch vụ khác chỉ bằng cách biết địa chỉ mạng. Tuy nhiên, nó không tự quyết định peer được phép gọi API hoặc đọc dữ liệu nào. Sau khi xác thực, hệ thống vẫn cần authorization.

## 6. Xác minh chứng chỉ workload

Một chứng chỉ workload cần được kiểm tra như chứng chỉ PKI thông thường, đồng thời áp dụng profile và namespace dành cho workload.

Các kiểm tra chính:

- Đường dẫn chứng chỉ kết thúc ở trust anchor được chấp nhận cho trust domain hiện tại.
- Issuer được phép cấp loại danh tính workload đó.
- SAN hoặc định danh workload khớp principal dự kiến.
- Chứng chỉ còn hiệu lực tại thời điểm xác thực.
- Key Usage và EKU phù hợp với vai trò client hoặc server.
- Thuật toán, kích thước khóa và tham số đáp ứng chính sách.
- Extension critical được xử lý đúng.
- Trạng thái thu hồi được đánh giá theo chính sách.
- Danh tính không thuộc namespace hoặc môi trường bị cấm.
- Chứng chỉ chưa bị thay thế hoặc loại khỏi danh sách được phép.

Nếu chứng chỉ có URI định danh workload, bên xác thực phải so khớp đúng URI hoặc dạng định danh theo profile. Không nên dùng so khớp chuỗi con hoặc bỏ qua trust domain. Ví dụ, danh tính thuộc môi trường test không được xem là tương đương danh tính production chỉ vì phần tên dịch vụ giống nhau.

### Xác thực peer không phải kiểm tra sức khỏe workload

Chứng chỉ hợp lệ chứng minh workload có thể sử dụng khóa riêng tương ứng với danh tính được cấp. Nó không chứng minh workload đang chạy phiên bản mới nhất, không có lỗ hổng, không bị xâm nhập hoặc mọi dữ liệu mà nó gửi đều đúng.

Nếu chính sách cần trạng thái bảo mật của workload, cần nguồn kiểm tra riêng như trạng thái triển khai, attestation, kiểm tra cấu hình hoặc tín hiệu an ninh. Các tín hiệu này phải có nguồn gốc và thời hạn rõ ràng.

## 7. Chính sách giao tiếp giữa workload

Sau khi mTLS xác thực peer, hệ thống cần quyết định cặp workload nào được phép giao tiếp. Chính sách có thể mô tả theo nguồn, đích, hành động và ngữ cảnh.

Ví dụ ma trận:

| Workload nguồn | Workload đích | Quyền được phép | Phạm vi |
|---|---|---|---|
| invoice-api | customer-profile | Đọc hồ sơ khách hàng tối thiểu | Khách hàng liên quan tới yêu cầu |
| invoice-api | payment-service | Tạo yêu cầu thanh toán | Giao dịch thuộc tenant được phép |
| reporting-worker | analytics-store | Đọc dữ liệu tổng hợp | Dataset được phân công |
| monitoring-agent | metrics-endpoint | Đọc chỉ số | Endpoint giám sát được đăng ký |
| test-runner | production-payment | Không được phép | Không có giao tiếp xuyên môi trường |

Một chính sách giao tiếp nên xác định:

- Danh tính workload nguồn.
- Danh tính workload đích.
- Trust domain và issuer được chấp nhận.
- Giao thức hoặc loại hành động.
- Phạm vi tài nguyên.
- Điều kiện ngữ cảnh.
- Hành vi khi không thể xác minh thuộc tính.
- Cách ghi nhận và kiểm toán quyết định.

Không nên dùng quy tắc kiểu “mọi workload trong cùng namespace đều được gọi mọi dịch vụ”. Namespace có thể chứa các workload với mức quyền và dữ liệu khác nhau. Cần giới hạn theo service identity hoặc principal cụ thể khi rủi ro yêu cầu.

### Mặc định từ chối

Một mô hình an toàn thường mặc định từ chối các kết nối không được cho phép rõ ràng. Chỉ mở các luồng giao tiếp cần thiết. Khi một dịch vụ mới được triển khai, quyền gọi dịch vụ khác cần được cấp qua quy trình quản trị, không tự động kế thừa mọi quyền của namespace.

## 8. Xác thực tầng hạ tầng và authorization ứng dụng

Đây là ranh giới quan trọng nhất khi dùng service mesh. mTLS xác thực workload ở tầng kết nối. Authorization ứng dụng quyết định workload hoặc người dùng được phép làm gì.

Ví dụ, service A kết nối tới service B bằng mTLS. Service B xác minh chứng chỉ và nhận diện peer là workload A. Điều này không có nghĩa A được phép thực hiện mọi thao tác trong B.

B có thể áp dụng quyền:

- A được gọi endpoint tra cứu.
- A chỉ được đọc dữ liệu của tenant được gán.
- A không được gọi endpoint quản trị.
- A không được tạo hoặc xóa giao dịch.
- A chỉ được phép gọi trong một số điều kiện nghiệp vụ.

Xác thực tầng hạ tầng có thể cung cấp principal cho lớp ứng dụng, nhưng lớp ứng dụng vẫn cần kiểm tra quyền theo tài nguyên và hành động. Nếu chỉ dùng mTLS như một cơ chế phân quyền toàn diện, một workload bị cấp quyền kết nối có thể có khả năng truy cập vượt nhu cầu.

### Tách danh tính workload và người dùng cuối

Một request có thể bắt nguồn từ người dùng, đi qua gateway rồi tới nhiều workload. mTLS giữa các workload xác thực từng dịch vụ trong chuỗi, không tự chứng minh người dùng ban đầu.

Ví dụ:

1. Người dùng đăng nhập vào cổng truy cập.
2. Gateway xác thực người dùng và tạo token hoặc assertion.
3. Gateway kết nối tới service A bằng mTLS.
4. Service A kết nối tới service B bằng mTLS.
5. Service B xác minh workload A và đồng thời kiểm tra token hoặc assertion đại diện người dùng nếu nghiệp vụ cần.

Service B cần phân biệt:
- Peer workload đang kết nối là service A.
- Người dùng gốc được xác thực là một principal khác.
- Hành động được yêu cầu phải được authorization theo cả hai ngữ cảnh nếu chính sách yêu cầu.

Không chuyển tiếp header danh tính do client tự khai. Gateway phải loại bỏ hoặc ghi đè các trường không đáng tin và tạo assertion có chữ ký hoặc cơ chế bảo vệ tương đương. Các dịch vụ nhận phải xác minh issuer, audience, thời hạn, phạm vi và tính toàn vẹn.

## 9. RBAC và ABAC trong service mesh

Có thể dùng RBAC để gán quyền theo vai trò workload, và ABAC để giới hạn theo thuộc tính, tài nguyên hoặc ngữ cảnh.

### RBAC

Ví dụ:
- workload thuộc vai trò invoice-reader được phép đọc hóa đơn.
- workload thuộc vai trò payment-writer được phép tạo yêu cầu thanh toán.
- workload thuộc vai trò metrics-reader chỉ được đọc endpoint chỉ số.

Vai trò cần được quản lý trong nguồn có thẩm quyền. Không nên lấy một tên nhóm tự khai từ metadata rồi biến thành vai trò đặc quyền.

### ABAC

Chính sách ABAC có thể xét:

- Subject: danh tính workload, trust domain, nhóm hoặc vai trò.
- Resource: tenant, loại dữ liệu, chủ sở hữu hoặc phân loại.
- Action: read, write, approve, delete hoặc execute.
- Environment: môi trường production/test, trạng thái triển khai, thời điểm hoặc mức rủi ro.

Ví dụ logic:

~~~text
ALLOW invoice.read
WHEN
  source.workload == "invoice-api"
  AND source.environment == "production"
  AND resource.tenant == request.tenant
  AND resource.classification <= "internal"
  AND request.user_assertion_is_valid == true
~~~

Đây là biểu diễn khái niệm, không phải cú pháp của một nền tảng. Hệ thống cần xác định nguồn thuộc tính và kiểm tra freshness. Không sử dụng giá trị do workload tự gửi nếu không có cơ chế xác thực.

RBAC và ABAC bổ sung cho nhau: vai trò xác định chức năng, thuộc tính giới hạn phạm vi và điều kiện. Cả hai đều cần nguyên tắc quyền tối thiểu và mặc định từ chối.

## 10. Vòng đời danh tính workload

Danh tính workload cần được quản lý xuyên suốt từ lúc tạo, hoạt động, thay đổi, luân chuyển đến khi kết thúc.

### Cấp phát

Khi workload được triển khai, hệ thống xác minh nguồn gốc và thuộc tính cần thiết, sau đó cấp danh tính trong đúng trust domain và namespace. Không cấp danh tính đặc quyền chỉ dựa trên tên workload hoặc dữ liệu do nó tự khai.

### Phân phối và sử dụng

Khóa riêng và chứng chỉ cần được phân phối tới đúng workload, bảo vệ trong môi trường thực thi và giới hạn quyền truy cập. Không chia sẻ một khóa riêng cho nhiều workload độc lập nếu cần truy vết và giới hạn phạm vi ảnh hưởng.

### Gia hạn và luân chuyển

Chứng chỉ workload thường có thời hạn tương đối ngắn trong các hệ thống tự động. Cần gia hạn trước khi hết hạn, tạo hoặc thay khóa theo chính sách, xác minh chứng chỉ mới và loại bỏ chứng chỉ cũ sau cửa sổ chuyển đổi được phê duyệt.

### Thu hồi

Khi workload bị xâm nhập, bị hủy, chuyển môi trường hoặc không còn được phép hoạt động, danh tính phải bị thu hồi hoặc loại khỏi chính sách chấp nhận. Việc thu hồi cần được truyền tới các điểm thực thi và cache trong thời gian đã xác định.

### Kết thúc

Khi workload bị xóa, hệ thống cần gỡ quyền, thu hồi chứng chỉ còn hiệu lực nếu cần, vô hiệu hóa token và phiên liên quan, đồng thời lưu hồ sơ phục vụ kiểm toán. Không để principal mồ côi tiếp tục được chấp nhận.

Bảng vòng đời:

| Sự kiện | Hành động bảo mật |
|---|---|
| Workload mới | Xác minh nguồn gốc, cấp danh tính tối thiểu |
| Tăng số instance | Cấp danh tính theo chính sách instance hoặc service |
| Thay đổi namespace | Xác minh lại quyền và trust domain |
| Chuyển từ test sang production | Cấp danh tính production theo quy trình riêng |
| Khóa sắp hết hạn | Gia hạn hoặc luân chuyển trước hạn |
| Khóa bị nghi lộ | Ngừng sử dụng, thu hồi, cấp khóa mới và điều tra |
| Workload bị hủy | Thu hồi danh tính, quyền, token và phiên |
| Trust anchor thay đổi | Cập nhật trust bundle có kiểm soát và kiểm thử tương thích |

## 11. Giới hạn của xác thực tầng hạ tầng

Service mesh và mTLS giải quyết một phần quan trọng của xác thực dịch vụ, nhưng không bao phủ mọi rủi ro.

### Không xác thực người dùng cuối

Chứng chỉ workload chứng minh danh tính dịch vụ đang kết nối. Nó không tự chứng minh cá nhân hoặc tài khoản người dùng đã khởi tạo hành động. Nếu nghiệp vụ cần danh tính người dùng, phải xác thực người dùng và truyền assertion an toàn.

### Không tự cấp quyền nghiệp vụ

mTLS không nói workload được phép đọc, sửa, xóa hoặc phê duyệt dữ liệu nào. Authorization phải được thực hiện theo principal, hành động, tài nguyên và ngữ cảnh.

### Không chứng minh workload không bị xâm nhập

Một workload đã được cấp chứng chỉ hợp lệ vẫn có thể bị khai thác sau khi khởi chạy. Kẻ tấn công có thể điều khiển tiến trình hoặc gọi khóa qua quyền mà workload được cấp. Cần bảo vệ runtime, quản lý lỗ hổng, kiểm tra cấu hình và giám sát hành vi.

### Không bảo đảm dữ liệu ứng dụng đúng

TLS bảo vệ dữ liệu trên đường truyền giữa peer, nhưng không bảo đảm nội dung được gửi là chính xác, hợp pháp hoặc an toàn. Dịch vụ vẫn cần kiểm tra đầu vào, xác minh quy tắc nghiệp vụ và bảo vệ tính toàn vẹn dữ liệu ở tầng ứng dụng.

### Không ngăn lạm dụng quyền hợp lệ

Nếu workload được cấp quyền quá rộng, mTLS có thể giúp nó kết nối một cách xác thực nhưng không ngăn nó sử dụng quyền vượt nhu cầu. Cần giới hạn quyền, hạn mức, phân tách nhiệm vụ và giám sát.

### Không tự bảo vệ control plane

Service mesh phụ thuộc control plane, hệ thống cấp danh tính, trust bundle và phân phối chính sách. Nếu các thành phần này bị xâm nhập, kẻ tấn công có thể cấp danh tính giả, thay đổi chính sách hoặc mở rộng trust domain. Các thành phần quản trị cần được xác thực mạnh, phân quyền và kiểm toán riêng.

### Không bảo vệ dữ liệu sau khi TLS kết thúc

Khi sidecar, proxy hoặc gateway kết thúc TLS, dữ liệu có thể xuất hiện ở dạng rõ trong vùng xử lý. Cần bảo vệ bộ nhớ, log, trace, cache, dump và các kênh quan sát.

### Không tự giải quyết rủi ro xuyên trust domain

Một workload được tin trong domain A không mặc nhiên được tin trong domain B. Giao tiếp xuyên domain cần quy trình liên kết tin cậy, ánh xạ danh tính, giới hạn issuer và authorization riêng.

## 12. Rủi ro khi dùng sidecar hoặc proxy trung gian

Nhiều kiến trúc mesh đặt proxy cạnh workload để xử lý lưu lượng vào và ra. Một số kiến trúc dùng proxy dùng chung hoặc cơ chế xử lý khác. Dù cách triển khai nào, cần hiểu proxy có thể truy cập dữ liệu và có vai trò trong việc áp dụng chính sách.

Rủi ro gồm:

- Proxy bị xâm nhập có thể quan sát hoặc biến đổi lưu lượng đã giải mã.
- Quyền truy cập socket hoặc kênh quản trị proxy có thể bị lạm dụng.
- Một cấu hình sai có thể bỏ qua mTLS hoặc áp dụng chính sách không đồng nhất.
- Chứng chỉ và khóa có thể được chia sẻ rộng hơn dự kiến.
- Proxy có thể ghi nội dung nhạy cảm vào log hoặc trace.
- Một lỗi control plane có thể ảnh hưởng nhiều workload.
- Workload có thể truy cập đường mạng ngoài mesh để bỏ qua chính sách nếu mạng không được kiểm soát.

Biện pháp bảo vệ:

1. Giới hạn quyền của proxy và workload, tách kênh quản trị khỏi lưu lượng ứng dụng.
2. Bảo vệ control plane và xác minh mọi thay đổi chính sách.
3. Không cho phép đường bypass không được phê duyệt.
4. Giám sát phiên bản proxy, cấu hình và trạng thái chứng chỉ.
5. Hạn chế log nội dung và bảo vệ dữ liệu telemetry.
6. Tách danh tính và quyền theo workload.
7. Kiểm tra chính sách cả ở tầng mạng lẫn tầng ứng dụng khi cần.
8. Diễn tập thu hồi danh tính và khôi phục sau sự cố.

## 13. Quan sát và kiểm toán

Một hệ thống mesh cần cung cấp đủ thông tin để điều tra kết nối và quyết định chính sách mà không làm lộ bí mật.

Các sự kiện hữu ích:

- Workload nguồn và đích theo định danh chuẩn hóa.
- Trust domain và issuer đã xác minh.
- Kết quả xác minh chứng chỉ và trạng thái thu hồi.
- Phiên bản chính sách đã áp dụng.
- Quyết định allow hoặc deny và mã lý do.
- Thời điểm, request ID và thông tin kết nối cần thiết.
- Sự kiện cấp, gia hạn, luân chuyển và thu hồi danh tính.
- Thay đổi trust bundle hoặc cấu hình control plane.

Không ghi khóa riêng, bí mật phiên, token nguyên vẹn hoặc payload nhạy cảm vào log. Nếu cần tham chiếu chứng chỉ, có thể dùng fingerprint hoặc định danh đã được chuẩn hóa, với quyền truy cập và thời hạn lưu giữ phù hợp.

Telemetry cũng là dữ liệu nhạy cảm. Tên workload, quan hệ giao tiếp và tần suất gọi dịch vụ có thể tiết lộ cấu trúc hệ thống. Cần kiểm soát ai được xem, xuất hoặc chia sẻ dữ liệu quan sát.

## 14. Tình huống thực tế

### Tình huống A: workload có chứng chỉ hợp lệ nhưng gọi API ngoài quyền

Service A có danh tính workload hợp lệ và kết nối mTLS thành công tới service B. A gọi endpoint quản trị mà vai trò của nó không được phép sử dụng.

Kết quả: xác thực peer thành công, nhưng authorization từ chối hành động. Không mở rộng quyền chỉ vì kết nối mTLS hợp lệ.

### Tình huống B: workload test trình bày chứng chỉ cho production

Một workload thử nghiệm có chứng chỉ do CA test phát hành, nhưng cố kết nối tới dịch vụ production. Tên service có thể giống tên workload production.

Kết quả: từ chối vì trust domain hoặc namespace không được phép. Không coi tên giống nhau là cùng một danh tính.

### Tình huống C: workload bị xâm nhập nhưng chứng chỉ còn hạn

Một tiến trình bị khai thác và kẻ tấn công có thể sử dụng khóa hoặc quyền gọi ký của workload. Chứng chỉ vẫn hợp lệ và mTLS vẫn thành công.

Kết quả: xác thực tầng hạ tầng không phát hiện đầy đủ việc workload bị xâm nhập. Cần cách ly workload, thu hồi danh tính, chấm dứt phiên và token liên quan, điều tra và cấp danh tính mới sau khi khắc phục.

### Tình huống D: control plane cấp nhầm danh tính

Một lỗi phân quyền cho phép workload trong namespace thông thường yêu cầu danh tính của dịch vụ thanh toán. Nếu nguồn cấp danh tính chỉ dựa vào tên do yêu cầu gửi, workload có thể nhận chứng chỉ vượt quyền.

Kết quả: thiết kế attestation và chính sách cấp phát phải xác minh namespace, chủ sở hữu, loại workload và quyền yêu cầu. Cần thu hồi chứng chỉ cấp sai và điều tra mọi kết nối đã sử dụng nó.

### Tình huống E: service mesh bị bypass

Một workload có thể mở kết nối trực tiếp tới backend qua đường mạng không đi qua proxy hoặc điểm thực thi chính sách.

Kết quả: chính sách mesh có thể không được áp dụng. Cần kiểm soát đường mạng, giới hạn egress/ingress và bảo đảm backend chỉ chấp nhận peer đã xác thực theo chính sách.

### Tình huống F: danh tính workload đúng nhưng người dùng không có quyền

Người dùng đã đăng nhập nhưng không được phép đọc dữ liệu của tenant khác. Gateway gọi backend bằng workload identity hợp lệ và chuyển token người dùng.

Kết quả: backend phải xác minh cả danh tính workload lẫn assertion người dùng, sau đó kiểm tra quyền theo tenant. mTLS của gateway không thay thế authorization người dùng.

## 15. Quy trình thiết kế triển khai

Một quy trình tổng quát:

1. **Xác định workload.** Liệt kê các dịch vụ, tác vụ, môi trường và chủ sở hữu cần danh tính.
2. **Thiết kế trust domain.** Xác định miền tin cậy, namespace và CA được phép.
3. **Chọn nguồn attestation.** Quy định cách xác minh môi trường và thuộc tính workload trước khi cấp chứng chỉ.
4. **Định nghĩa profile.** Xác định SAN, EKU, Key Usage, thuật toán, thời hạn và mục đích.
5. **Bảo vệ khóa.** Xác định nơi tạo, lưu, sử dụng, luân chuyển và hủy khóa riêng.
6. **Bật mTLS theo phạm vi.** Bắt đầu với các luồng cần bảo vệ, xác minh peer hai chiều khi chính sách yêu cầu.
7. **Thiết lập authorization.** Quy định workload nào được gọi dịch vụ nào, hành động và tài nguyên nào.
8. **Tích hợp danh tính người dùng.** Nếu nghiệp vụ cần, truyền assertion có nguồn gốc và phạm vi rõ ràng.
9. **Kiểm soát đường bypass.** Bảo đảm không có đường mạng không được bảo vệ bỏ qua chính sách.
10. **Giám sát và kiểm toán.** Theo dõi cấp phát, xác thực, deny, thay đổi policy và thu hồi.
11. **Diễn tập sự cố.** Thử thu hồi workload, khóa bị lộ, control plane lỗi và trust bundle thay đổi.
12. **Rà soát định kỳ.** Loại bỏ principal, quyền và trust anchor không còn cần thiết.

Triển khai theo từng nhóm dịch vụ giúp phát hiện vấn đề tương thích và xác minh danh tính trước khi áp dụng chính sách nghiêm ngặt toàn hệ thống. Tuy nhiên, chế độ quan sát hoặc chuyển tiếp tạm thời cần có thời hạn; không để các luồng chưa xác thực tồn tại vô hạn.

## 16. Kiểm thử service mesh và workload identity

| Ca kiểm thử | Thiết lập | Kết quả mong đợi |
|---|---|---|
| Workload hợp lệ | Chứng chỉ đúng trust domain, namespace và mục đích | mTLS xác thực thành công |
| Sai issuer | Chứng chỉ từ CA không được chấp nhận | Từ chối peer |
| Sai trust domain | Workload thuộc miền không được liên kết | Từ chối |
| Sai namespace | Định danh thuộc namespace không được phép | Từ chối |
| Danh tính giả | Workload yêu cầu ID của dịch vụ đặc quyền mà không có attestation | Không cấp chứng chỉ |
| Chứng chỉ hết hạn | Chứng chỉ peer quá thời hạn | Bắt tay thất bại |
| Chứng chỉ revoked | Trạng thái chứng chỉ bị thu hồi | Từ chối theo chính sách |
| EKU sai | Chứng chỉ không phù hợp vai trò client/server | Từ chối |
| Khóa không khớp | Peer không tạo được bằng chứng sở hữu khóa | Bắt tay thất bại |
| Peer xác thực nhưng không có quyền | mTLS hợp lệ nhưng hành động không nằm trong policy | Authorization deny |
| Test gọi production | Workload test truy cập dịch vụ production | Từ chối |
| Workload bị cách ly | Principal bị đánh dấu không còn được phép | Từ chối kết nối mới và xử lý phiên cũ |
| Control plane bị gián đoạn | Không thể cấp hoặc gia hạn danh tính | Áp dụng chính sách dự phòng; không cấp danh tính tùy tiện |
| Luân chuyển chứng chỉ | Chứng chỉ mới được cấp và chứng chỉ cũ hết hạn | Chuyển đổi theo cửa sổ được kiểm soát |
| Khóa bị lộ | Chứng chỉ bị thu hồi và workload bị cách ly | Ngừng chấp nhận danh tính cũ |
| Bypass mesh | Workload thử kết nối trực tiếp không qua điểm thực thi | Bị chặn hoặc vẫn được backend xác thực theo chính sách |
| Header người dùng giả | Client tự gửi header nhận diện người dùng | Header không được tin; assertion hợp lệ mới được chấp nhận |
| Assertion sai audience | Token người dùng dành cho dịch vụ khác | Backend từ chối |
| Quyền vượt tenant | Workload có vai trò nhưng yêu cầu tài nguyên tenant khác | Authorization deny |
| Log chứa bí mật | Request có token hoặc dữ liệu nhạy cảm | Không ghi bí mật vào log |

Ngoài kiểm thử chức năng, cần kiểm tra tính nhất quán của chính sách giữa các instance và điểm thực thi. Một workload không nên được chấp nhận ở một node nhưng bị từ chối ở node khác chỉ vì trust bundle hoặc policy version không đồng bộ ngoài giới hạn đã định.

## 17. Checklist vận hành

Trước khi đưa service mesh vào vận hành, hãy trả lời:

1. Danh tính workload được tạo từ nguồn nào và ai có quyền cấp?
2. Attestation xác minh những thuộc tính nào trước khi phát hành chứng chỉ?
3. Trust domain và namespace có được tách theo môi trường và tổ chức không?
4. Mỗi workload có danh tính riêng hay đang dùng chung khóa không cần thiết?
5. Chứng chỉ có SAN, EKU, Key Usage, thời hạn và thuật toán phù hợp không?
6. mTLS có xác minh peer hai chiều ở các luồng cần thiết không?
7. Trust store có giới hạn issuer và namespace theo dịch vụ không?
8. Chính sách giao tiếp có mặc định từ chối và giới hạn theo hành động/tài nguyên không?
9. Authorization ứng dụng có phân biệt workload với người dùng cuối không?
10. Token hoặc assertion có issuer, audience, thời hạn và phạm vi phù hợp không?
11. Có đường bypass mesh hoặc đường plaintext ngoài chính sách không?
12. Khóa và chứng chỉ được luân chuyển, thu hồi và hủy như thế nào?
13. Cache, phiên và token cũ bị vô hiệu hóa trong thời gian bao lâu?
14. Control plane và hệ thống cấp danh tính có được bảo vệ, phân quyền và kiểm toán không?
15. Log và telemetry có tránh lưu bí mật hoặc dữ liệu nhạy cảm không?
16. Có kiểm thử workload bị xâm nhập, CA sai, trust domain sai và quyền vượt phạm vi không?
17. Có diễn tập khi control plane lỗi hoặc trust bundle thay đổi không?

## Kết luận

Service mesh có thể đưa xác thực workload, mTLS và chính sách giao tiếp vào một lớp hạ tầng dùng chung. Danh tính workload cần được cấp từ nguồn có thẩm quyền sau khi xác minh môi trường, namespace và vai trò. Chứng chỉ liên kết danh tính với khóa công khai; mTLS cho phép hai workload xác minh peer và bảo vệ dữ liệu trên kết nối.

Tuy nhiên, xác thực tầng hạ tầng chỉ chứng minh danh tính mật mã của peer trong phiên. Nó không tự xác thực người dùng cuối, không cấp quyền nghiệp vụ, không chứng minh workload không bị xâm nhập và không bảo đảm dữ liệu ứng dụng đúng. Hệ thống cần kết hợp mTLS với authorization theo principal, hành động, tài nguyên và ngữ cảnh; bảo vệ control plane, khóa, log và đường mạng; đồng thời quản lý vòng đời danh tính và thu hồi nhất quán. Quyền tối thiểu và mặc định từ chối giúp giới hạn thiệt hại ngay cả khi một workload hợp lệ bị lạm dụng.
