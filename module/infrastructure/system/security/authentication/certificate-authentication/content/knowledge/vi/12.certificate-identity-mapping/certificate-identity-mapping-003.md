# Chính sách chấp nhận theo CA, miền danh tính và mục đích chứng chỉ

Một chứng chỉ có chữ ký hợp lệ không mặc nhiên được chấp nhận trong mọi hệ thống. CA có thể phát hành chứng chỉ cho nhiều tổ chức, môi trường và loại chủ thể khác nhau; một chứng chỉ được cấp đúng quy trình cho môi trường thử nghiệm vẫn có thể không được phép dùng trong môi trường sản xuất. Tương tự, chứng chỉ xác thực máy chủ không tự động phù hợp để xác thực người dùng hoặc ký mã.

Chính sách chấp nhận chứng chỉ cần kết hợp ít nhất ba yếu tố: CA hoặc trust anchor được phép phát hành, miền danh tính mà chủ thể phải thuộc về, và mục đích sử dụng mà chứng chỉ được cấp. Các yếu tố này phải được đánh giá cùng đường dẫn chứng chỉ, danh tính đích, thời hạn, trạng thái thu hồi và chính sách thuật toán. Nếu chỉ kiểm tra CA hoặc chỉ so khớp tên, hệ thống có thể chấp nhận một chứng chỉ đúng về mặt mật mã nhưng sai phạm vi tin cậy.

Bài học thuộc module `SECURITY_AUTHENTICATION_CERTIFICATE_AUTHENTICATION`, chương `Ánh xạ danh tính`. Nội dung trình bày chính sách chấp nhận chứng chỉ trong PKI ở mức bảo mật chung, độc lập với ngôn ngữ lập trình và nền tảng triển khai.

Sau bài học, người học có thể:

- Giải thích vì sao tin cậy một CA không đồng nghĩa chấp nhận mọi chứng chỉ do CA đó phát hành.
- Xác định miền danh tính và namespace được phép cho từng loại chủ thể.
- Áp dụng Key Usage, Extended Key Usage và Certificate Policies theo mục đích.
- Thiết kế chính sách tách biệt theo CA, môi trường, loại chủ thể và dịch vụ.
- Đánh giá đường dẫn chéo, CA trung gian và giới hạn tên trong quyết định chấp nhận.
- Phân biệt xác thực chứng chỉ với phân quyền truy cập.
- Xây dựng quy trình ra quyết định và bộ kiểm thử cho chứng chỉ đúng CA nhưng sai danh tính hoặc mục đích.

## 1. Vì sao cần chính sách chấp nhận nhiều điều kiện?

PKI có thể phục vụ nhiều miền nghiệp vụ trong cùng một tổ chức hoặc giữa nhiều tổ chức. Một CA có thể phát hành chứng chỉ cho nhân viên, thiết bị, dịch vụ nội bộ và máy chủ công khai. Nếu mọi ứng dụng chỉ kiểm tra chữ ký và sự hiện diện của CA trong trust store, một chứng chỉ được cấp cho một mục đích có thể bị sử dụng ở mục đích khác.

Ví dụ:

- CA nội bộ phát hành chứng chỉ cho máy chủ thử nghiệm và máy chủ sản xuất.
- Một CA đối tác phát hành chứng chỉ cho hệ thống trao đổi dữ liệu, nhưng không được phép xác thực người dùng nội bộ.
- Một CA thiết bị cấp chứng chỉ cho cảm biến, nhưng không được phép cấp danh tính workload cho dịch vụ thanh toán.
- Một chứng chỉ có EKU cho xác thực máy khách không được dùng làm chứng chỉ xác thực máy chủ nếu profile không cho phép.
- Một chứng chỉ thuộc miền `test.example` không được chấp nhận khi dịch vụ yêu cầu danh tính thuộc miền `prod.example`.

Chính sách chấp nhận giải quyết câu hỏi: **chứng chỉ này có được phép đại diện cho chủ thể này trong vai trò và ngữ cảnh hiện tại hay không?**

Một quyết định chấp nhận không chỉ là kết quả kiểm tra mật mã. Nó là kết quả của nhiều điều kiện:

| Điều kiện | Câu hỏi |
|---|---|
| Đường dẫn tin cậy | Chứng chỉ có đường dẫn hợp lệ tới trust anchor được cấu hình không? |
| CA được phép | CA đó có được phép phát hành loại danh tính đang xét không? |
| Miền danh tính | Chủ thể có thuộc namespace hoặc miền quản trị được phép không? |
| Danh tính cụ thể | SAN hoặc định danh trong chứng chỉ có khớp đối tượng mong đợi không? |
| Mục đích | Key Usage, EKU và profile có phù hợp với vai trò không? |
| Chính sách chứng chỉ | Policy OID và ràng buộc đường dẫn có đáp ứng yêu cầu không? |
| Trạng thái | Chứng chỉ còn hạn và không bị thu hồi theo chính sách không? |
| Thuật toán | Khóa, chữ ký và tham số có được chấp nhận không? |

Mỗi điều kiện giải quyết một phần khác nhau. Chẳng hạn, CA được tin cậy không xác nhận rằng tên trong chứng chỉ đúng với tên dịch vụ đang kết nối. EKU phù hợp không chứng minh chủ thể thuộc đúng tenant. Một tên DNS khớp không tự chứng minh CA có quyền phát hành chứng chỉ cho namespace đó.

## 2. Tin cậy CA không phải là chấp nhận toàn bộ chứng chỉ

Trust anchor là điểm bắt đầu tin cậy do bên xác thực cấu hình hoặc quản trị. Khi đường dẫn chứng chỉ kết thúc ở trust anchor, bên xác thực có cơ sở tin cậy chữ ký của các issuer trên đường dẫn theo chính sách. Tuy nhiên, phạm vi chấp nhận còn phụ thuộc cách ứng dụng sử dụng chứng chỉ.

Cần phân biệt:

- **Tin cậy CA:** chấp nhận CA hoặc khóa của CA làm điểm tin cậy cho một phạm vi xác định.
- **Cho phép CA phát hành:** quy định CA được phép cấp chứng chỉ cho loại chủ thể hoặc namespace nào.
- **Chấp nhận chứng chỉ:** quyết định một chứng chỉ cụ thể có phù hợp với danh tính, mục đích và ngữ cảnh hiện tại hay không.
- **Phân quyền:** quyết định chủ thể đã xác thực được phép thực hiện hành động nào trên tài nguyên nào.

Một trust store chứa CA không nhất thiết có nghĩa mọi ứng dụng đều phải chấp nhận mọi chứng chỉ của CA đó. Ví dụ, hệ điều hành có thể tin một CA công cộng để xác thực máy chủ Internet, trong khi một dịch vụ nội bộ chỉ chấp nhận một tập CA nội bộ cho danh tính workload.

Tương tự, CA nội bộ có thể phát hành cả chứng chỉ máy chủ, chứng chỉ máy khách và chứng chỉ ký tài liệu. Mỗi ứng dụng cần giới hạn loại chứng chỉ được chấp nhận bằng profile, EKU, namespace và chính sách riêng.

### Ví dụ: cùng CA, khác phạm vi

Giả sử CA `Corporate Issuing CA` phát hành hai chứng chỉ:

- `api.prod.example`, EKU xác thực máy chủ, thuộc miền sản xuất.
- `analyst-test`, EKU xác thực máy khách, thuộc miền thử nghiệm.

Cả hai có thể xây dựng đường dẫn tới cùng trust anchor. Một dịch vụ API sản xuất chỉ nên chấp nhận chứng chỉ đầu tiên nếu các điều kiện khác đạt. Nó phải từ chối chứng chỉ thứ hai vì sai danh tính và mục đích, dù chữ ký CA hợp lệ.

Không nên dùng một quy tắc đơn giản kiểu “issuer nằm trong trust store thì chấp nhận”. Cần quy định CA nào được phép phát hành cho namespace nào và chứng chỉ được dùng trong vai trò nào.

## 3. Xác định miền danh tính và namespace

Miền danh tính là phạm vi quản trị trong đó một định danh có ý nghĩa và được một cơ quan có thẩm quyền quản lý. Namespace giúp phân biệt các chủ thể, tránh trùng tên và giới hạn phạm vi mà CA được phép chứng nhận.

Ví dụ về các miền khác nhau:

- Miền người dùng: nhân viên, nhà thầu hoặc đối tác.
- Miền thiết bị: máy trạm, máy chủ, thiết bị mạng hoặc cảm biến.
- Miền workload: dịch vụ, tác vụ tự động hoặc thành phần trong service mesh.
- Miền máy chủ công khai: tên DNS được tổ chức kiểm soát.
- Miền môi trường: phát triển, thử nghiệm, staging và sản xuất.
- Miền tổ chức: công ty, đơn vị, tenant hoặc đối tác cụ thể.

Một định danh ngắn như `payments` không đủ rõ nếu xuất hiện ở nhiều môi trường hoặc đơn vị. Một định danh có namespace có thể biểu diễn rõ hơn, ví dụ:

```text
urn:example:finance:prod:workload:payments
urn:example:finance:test:workload:payments
urn:example:devices:branch-12:sensor:temperature-07
```

Các chuỗi trên chỉ minh họa cách phân chia namespace. Tổ chức cần quy định cú pháp, nguồn cấp phát, tính duy nhất, quyền đăng ký và vòng đời của định danh.

### Nguyên tắc thiết kế namespace

**Có chủ sở hữu.** Mỗi namespace cần có đơn vị hoặc cơ quan chịu trách nhiệm cấp phát và thu hồi định danh.

**Có tính duy nhất trong phạm vi.** Cần xác định định danh duy nhất toàn tổ chức hay chỉ duy nhất trong một tenant, môi trường hoặc loại chủ thể.

**Không tái sử dụng tùy tiện.** Nếu định danh cũ được cấp cho chủ thể mới, chứng chỉ cũ hoặc log lịch sử có thể gây nhầm lẫn. Cần có quy trình chuyển giao và thời gian cách ly nếu tái sử dụng.

**Tách môi trường.** Danh tính thử nghiệm không được tự động có giá trị trong môi trường sản xuất. Có thể dùng namespace, CA, trust anchor hoặc profile riêng để thực thi ranh giới này.

**Giới hạn quyền đăng ký.** Một chủ thể chỉ được yêu cầu chứng chỉ trong namespace mà nó có quyền quản lý. Không cho phép tự khai tên của dịch vụ hoặc người dùng khác mà không xác minh.

**Giữ dữ liệu định danh tối thiểu.** Chỉ đưa thuộc tính cần thiết vào chứng chỉ; thông tin nhạy cảm hoặc thay đổi thường xuyên có thể được quản lý ở hệ thống danh tính riêng.

## 4. Ánh xạ miền danh tính vào trường và extension X.509

X.509 có các trường và extension hỗ trợ biểu diễn danh tính, nhưng việc có một thuộc tính trong chứng chỉ không tự chứng minh thuộc tính đó đúng. CA phải xác minh trước khi phát hành, và bên xác thực phải so khớp theo profile.

| Trường hoặc extension | Công dụng | Cách dùng trong chính sách |
|---|---|---|
| Subject Distinguished Name | Biểu diễn tên phân biệt của chủ thể | Có thể chứa thông tin tổ chức hoặc định danh theo quy ước; cần tránh dựa vào tên hiển thị không duy nhất |
| Subject Alternative Name (SAN) | Chứa DNS name, IP address, URI, email và các loại tên khác | So khớp với định danh đích theo đúng loại GeneralName và quy tắc |
| Basic Constraints | Xác định chứng chỉ có phải CA và giới hạn path length | Kiểm tra quyền phát hành của CA trong đường dẫn |
| Name Constraints | Giới hạn namespace mà CA cấp dưới được phép chứng nhận | Ngăn CA cấp chứng chỉ ngoài miền tên được ủy quyền |
| Key Usage | Giới hạn thao tác khóa như digitalSignature hoặc keyCertSign | Kiểm tra khả năng mật mã có phù hợp vai trò không |
| Extended Key Usage | Nêu mục đích ứng dụng như serverAuth hoặc clientAuth | Giới hạn chứng chỉ vào vai trò được cấp |
| Certificate Policies | Chứa OID chính sách và thông tin liên quan | Ánh xạ tới profile hoặc chính sách cấp phát được quản trị |
| Policy Constraints / Inhibit Any Policy | Điều khiển việc xử lý chính sách trong đường dẫn | Áp dụng ràng buộc chính sách khi xác minh chuỗi |

### Subject và SAN

Subject có thể chứa Common Name, Organization, Organizational Unit và các thành phần DN khác. Những thuộc tính này hữu ích trong một số miền quản trị, nhưng tên hiển thị có thể trùng hoặc thay đổi. Không nên dùng CN như một quy tắc chung để thay thế việc xác minh SAN cho tên máy chủ.

SAN có thể chứa nhiều kiểu định danh. Bên xác thực cần so sánh đúng kiểu: DNS name với DNS name, địa chỉ IP với iPAddress, URI với URI theo quy tắc của profile. Không chuyển đổi tùy tiện giữa các kiểu chỉ vì chuỗi ký tự trông giống nhau.

Ví dụ, một chứng chỉ chứa `dNSName=api.prod.example` không tự động đại diện cho một workload có URI định danh riêng. Nếu ứng dụng yêu cầu danh tính workload dạng URI, phải kiểm tra đúng URI hoặc cơ chế định danh được profile quy định.

### Name Constraints

Name Constraints có thể giới hạn các tên mà CA cấp dưới được phép chứng nhận. Đây là một cơ chế quan trọng để thu hẹp phạm vi phát hành trong đường dẫn. Tuy nhiên, nó không thay thế chính sách ứng dụng: bên xác thực vẫn cần kiểm tra chứng chỉ đầu cuối có khớp danh tính mong đợi hay không.

Một CA bị giới hạn vào `prod.example` không nên phát hành chứng chỉ cho `test.example`. Nếu đường dẫn chứa vi phạm Name Constraints, phải từ chối theo quy tắc xác minh.

## 5. Chính sách theo CA và vai trò phát hành

Tổ chức nên xác định rõ CA nào được phép phát hành loại chứng chỉ nào. Một ma trận CA-vai trò giúp hạn chế việc dùng chứng chỉ đúng chữ ký nhưng sai mục đích.

Ví dụ:

| CA hoặc miền phát hành | Danh tính được phép | Mục đích được phép | Ví dụ nơi chấp nhận |
|---|---|---|---|
| CA máy chủ công khai | DNS name đã được xác minh | Xác thực máy chủ | Máy khách truy cập dịch vụ Internet |
| CA người dùng nội bộ | Người dùng trong danh bạ tổ chức | Xác thực máy khách hoặc ký theo profile | Cổng truy cập nội bộ |
| CA thiết bị | Thiết bị đã đăng ký trong hệ thống quản lý | Xác thực thiết bị | Mạng hoặc gateway thiết bị |
| CA workload sản xuất | Workload thuộc namespace sản xuất | Xác thực dịch vụ hoặc mTLS | Service mesh sản xuất |
| CA thử nghiệm | Danh tính thuộc môi trường thử nghiệm | Kiểm thử trong miền riêng | Môi trường development/test |
| CA đối tác | Danh tính đối tác đã thỏa thuận | Trao đổi dữ liệu theo hợp đồng | Gateway kết nối đối tác |

Đây là ví dụ thiết kế. Tên CA và phạm vi thực tế phải được xác định trong chính sách của tổ chức.

### Tách CA theo môi trường

Tách CA hoặc trust anchor theo môi trường có thể giảm nguy cơ chứng chỉ thử nghiệm được chấp nhận trong sản xuất. Nếu dùng chung một CA, phải có ràng buộc bổ sung đủ mạnh như namespace, policy OID, EKU, Name Constraints và kiểm tra danh tính ứng dụng.

Không nên dựa duy nhất vào một tiền tố tên như `test-` để phân biệt môi trường nếu quy tắc đó không được thực thi tại CA và bên xác thực. Một chủ thể có thể tự tạo tên giống môi trường sản xuất nếu hệ thống cấp phát không kiểm tra quyền.

### Tách CA theo loại chủ thể

Có thể dùng CA hoặc profile riêng cho người dùng, thiết bị, workload và máy chủ. Cách này giúp giới hạn quyền phát hành và đơn giản hóa chính sách chấp nhận. Tuy nhiên, tách CA không thay thế việc kiểm tra danh tính cụ thể, EKU và quyền truy cập.

Nếu một CA được dùng chung cho nhiều loại chủ thể, ứng dụng cần kiểm tra thuộc tính và mục đích để không chấp nhận nhầm chứng chỉ của thiết bị như chứng chỉ người dùng.

## 6. Chính sách mục đích: Key Usage và Extended Key Usage

Mục đích sử dụng chứng chỉ cần được kiểm tra độc lập với danh tính và CA. Một chứng chỉ có thể đại diện đúng chủ thể nhưng không được phép dùng trong hoạt động hiện tại.

### Key Usage

Key Usage giới hạn thao tác mật mã được phép đối với khóa công khai trong chứng chỉ. Các bit phổ biến gồm:

- `digitalSignature`: dùng cho các mục đích ký số phù hợp.
- `keyEncipherment`: dùng trong các cơ chế mã hóa khóa theo profile cho phép.
- `keyAgreement`: dùng trong thỏa thuận khóa.
- `keyCertSign`: dùng để ký chứng chỉ CA.
- `cRLSign`: dùng để ký CRL.
- `contentCommitment` (tên lịch sử thường gặp là nonRepudiation): gắn với một số mục đích ký có yêu cầu đặc thù.

Bên xác thực cần kiểm tra các bit phù hợp với cách khóa được sử dụng. Không suy ra rằng có `digitalSignature` thì chứng chỉ được phép cho mọi mục đích ký hoặc mọi giao thức.

### Extended Key Usage

EKU mô tả mục đích ứng dụng dự kiến. Một số OID phổ biến:

| EKU | Mục đích khái quát |
|---|---|
| `serverAuth` | Xác thực máy chủ TLS |
| `clientAuth` | Xác thực máy khách TLS |
| `codeSigning` | Ký mã |
| `emailProtection` | Bảo vệ thư điện tử |
| `timeStamping` | Dịch vụ đóng dấu thời gian |
| `OCSPSigning` | Ký phản hồi OCSP |

Nếu EKU hiện diện, ứng dụng phải áp dụng quy tắc phù hợp của profile và mục đích yêu cầu. Một chứng chỉ chỉ có `clientAuth` không nên được chấp nhận làm chứng chỉ `serverAuth` trong chính sách yêu cầu tách biệt hai vai trò.

Trường hợp EKU vắng mặt hoặc có `anyExtendedKeyUsage` cần được xử lý theo chuẩn và profile áp dụng. Không tự suy ra rằng thiếu EKU luôn có nghĩa “mọi mục đích đều được phép”; cũng không nên tự tạo quy tắc cục bộ làm trái profile. Chính sách cần nêu rõ hành vi được phép cho từng loại chứng chỉ.

Key Usage và EKU có thể cùng xuất hiện. Khi cả hai có mặt, mục đích sử dụng phải phù hợp với các ràng buộc liên quan của cả hai. Việc một chứng chỉ có bit hoặc EKU phù hợp không tự cấp quyền truy cập tài nguyên.

## 7. Certificate Policies và ánh xạ vào profile nội bộ

Certificate Policies có thể chứa một hoặc nhiều Policy OID biểu thị chính sách mà chứng chỉ được phát hành theo đó. Một tổ chức có thể dùng OID để phân biệt profile chứng chỉ, mức xác minh danh tính hoặc điều kiện sử dụng.

Ví dụ về profile nội bộ có thể được định nghĩa:

- Profile xác thực máy chủ công khai.
- Profile xác thực workload nội bộ.
- Profile thiết bị được quản lý.
- Profile xác thực người dùng đặc quyền.
- Profile ký tài liệu theo quy trình được phê duyệt.

OID chỉ là định danh chính sách. Ý nghĩa và mức bảo đảm phải được tổ chức định nghĩa, quản lý và công bố cho các bên liên quan. Không nên coi sự hiện diện của một OID lạ là bằng chứng rằng chứng chỉ đạt mức bảo mật cao.

Khi bên xác thực sử dụng Certificate Policies, cần:

1. Xác định OID nào được chấp nhận cho ứng dụng hoặc giao dịch.
2. Ánh xạ OID tới profile có tài liệu và chủ sở hữu rõ ràng.
3. Kiểm tra cách policy được xử lý xuyên suốt đường dẫn, gồm policy constraints nếu có.
4. Xác định hành vi khi policy vắng mặt, không được nhận biết hoặc không đáp ứng yêu cầu.
5. Không tự động chấp nhận `anyPolicy` hoặc policy không xác định nếu chính sách yêu cầu một profile cụ thể.

Policy OID không thay thế EKU. EKU mô tả mục đích ứng dụng; Certificate Policies mô tả chính sách phát hành hoặc sử dụng theo profile. Hai loại thông tin có thể cùng cần thiết nhưng trả lời câu hỏi khác nhau.

## 8. Kết hợp CA, miền danh tính và mục đích

Một chính sách chấp nhận tốt kết hợp các điều kiện theo cách rõ ràng. Có thể dùng ma trận để xác định loại chứng chỉ nào được phép trong từng ngữ cảnh.

| Ngữ cảnh xác thực | CA/miền được chấp nhận | Danh tính cần khớp | Mục đích cần có |
|---|---|---|---|
| Máy khách truy cập API công khai | CA công cộng được cấu hình | DNS name đích | serverAuth và Key Usage phù hợp |
| Gateway xác thực workload nội bộ | CA workload sản xuất | URI hoặc namespace workload dự kiến | EKU/profile dành cho workload peer |
| Thiết bị truy cập mạng nội bộ | CA thiết bị được quản trị | ID thiết bị đã đăng ký | clientAuth hoặc profile thiết bị tương ứng |
| Người dùng truy cập cổng đặc quyền | CA người dùng nội bộ được chỉ định | ID người dùng từ danh bạ | clientAuth và profile xác thực người dùng |
| Dịch vụ thử nghiệm | CA và namespace thử nghiệm | Danh tính thuộc môi trường test | Mục đích được giới hạn cho thử nghiệm |
| Gateway kết nối đối tác | CA đối tác được phê duyệt | Danh tính đối tác đã đăng ký | Mục đích và policy theo thỏa thuận |

Một chứng chỉ chỉ được chấp nhận nếu đáp ứng tất cả điều kiện bắt buộc trong hàng chính sách tương ứng. Ví dụ, chứng chỉ từ CA đúng nhưng thuộc namespace thử nghiệm vẫn phải bị từ chối trong sản xuất. Chứng chỉ đúng namespace nhưng chỉ có EKU clientAuth không được dùng làm chứng chỉ máy chủ nếu chính sách yêu cầu serverAuth.

### Ví dụ quyết định

Giả sử một backend sản xuất yêu cầu chứng chỉ workload có danh tính `urn:example:finance:prod:workload:payments`.

Chứng chỉ được trình bày có các thuộc tính:

- Đường dẫn kết thúc ở CA workload sản xuất được cấu hình.
- SAN chứa URI định danh đúng.
- EKU phù hợp với xác thực workload theo profile.
- Key Usage phù hợp với cơ chế TLS đang dùng.
- Certificate Policy OID thuộc profile workload sản xuất.
- Chứng chỉ còn hạn, không bị thu hồi và thuật toán được chấp nhận.

Nếu mọi kiểm tra đường dẫn và chính sách đều đạt, backend có thể xác thực peer là workload đã đăng ký. Sau đó backend vẫn phải áp dụng authorization để quyết định workload có được phép gọi API cụ thể hay không.

Nếu chỉ một điều kiện quan trọng không đạt, chẳng hạn URI thuộc namespace test hoặc policy OID không được chấp nhận, backend phải từ chối chứng chỉ cho ngữ cảnh sản xuất.

## 9. Đường dẫn chéo và CA trung gian

Một CA trung gian có thể có nhiều chứng chỉ được ký chéo bởi các CA cấp cao khác nhau. Do đó, cùng một chứng chỉ đầu cuối đôi khi có thể xây dựng nhiều đường dẫn tới các trust anchor khác nhau.

Mỗi đường dẫn có thể có phạm vi tin cậy và chính sách khác nhau. Bên xác thực không nên chỉ chọn đường dẫn đầu tiên tìm thấy. Cần đánh giá từng đường dẫn ứng viên theo:

- Trust anchor có được phép cho ứng dụng và miền danh tính không?
- CA trung gian có được phép phát hành cho namespace đó không?
- Name Constraints có được tuân thủ không?
- Policy OID có được chấp nhận xuyên suốt đường dẫn không?
- Thuật toán và thời hạn của từng chứng chỉ có hợp lệ không?
- Trạng thái thu hồi của chứng chỉ có được chấp nhận không?

Ví dụ, CA trung gian được ký chéo bởi CA doanh nghiệp và CA đối tác. Một ứng dụng nội bộ chỉ được phép kết thúc đường dẫn tại CA doanh nghiệp. Đường dẫn kết thúc ở CA đối tác không được chấp nhận cho ứng dụng đó, dù chữ ký và cấu trúc chứng chỉ đều hợp lệ.

Không được mở rộng trust store tự động để chọn đường dẫn dễ xác minh hơn. Trust anchor là quyết định quản trị, không phải kết quả của thuật toán tìm đường dẫn.

## 10. Ánh xạ danh tính sang quyền truy cập

Chấp nhận chứng chỉ chỉ xác định danh tính đã được chứng minh trong một phạm vi tin cậy. Nó không tự quyết định chủ thể được phép làm gì.

Một luồng quyết định có thể gồm:

1. Xác minh đường dẫn và trust anchor.
2. Xác định CA và profile được phép.
3. Ánh xạ SAN hoặc định danh trong chứng chỉ sang bản ghi chủ thể.
4. Kiểm tra namespace, trạng thái và mục đích.
5. Xác định danh tính đã xác thực.
6. Áp dụng chính sách authorization cho tài nguyên và hành động.

Ví dụ, hai workload đều có chứng chỉ hợp lệ từ CA workload sản xuất. Workload A chỉ được phép đọc dữ liệu báo cáo; workload B được phép tạo giao dịch. Chứng chỉ giúp xác thực danh tính của từng workload, còn quyền cụ thể đến từ chính sách truy cập.

Không nên nhúng toàn bộ quyền truy cập thay đổi thường xuyên vào chứng chỉ. Chứng chỉ thường phù hợp để mang danh tính và ràng buộc tương đối ổn định. Quyền có thể thay đổi theo vai trò, tài nguyên, thời điểm, rủi ro và trạng thái nghiệp vụ nên cần được đánh giá tại thời điểm yêu cầu.

### Không dùng thuộc tính tự khai làm quyền

Một trường Subject hoặc SAN chỉ đáng tin trong phạm vi CA đã xác minh và chính sách chấp nhận. Không cấp quyền quản trị chỉ vì chứng chỉ chứa chuỗi `admin`, `root` hoặc tên nhóm đặc quyền. Cần ánh xạ định danh tới nguồn danh tính có thẩm quyền và áp dụng authorization riêng.

## 11. Quy trình ra quyết định chấp nhận

Một quy trình có thể được tổ chức như sau:

```text
Nhận chứng chỉ và ngữ cảnh yêu cầu
              |
              v
Xây dựng và xác minh đường dẫn
              |
              v
Trust anchor / CA có được phép?
              |
              v
Kiểm tra namespace và danh tính đích
              |
              v
Kiểm tra Key Usage, EKU và policy OID
              |
              v
Kiểm tra thời hạn, thu hồi, thuật toán
              |
              v
Tất cả điều kiện bắt buộc đạt?
          /             \
        Có               Không
        |                  |
        v                  v
Xác thực danh tính     Từ chối và ghi nhận
        |              nguyên nhân an toàn
        v
Authorization theo tài nguyên
        |
        v
Cho phép hoặc từ chối hành động
```

Các bước có thể được thực hiện theo thứ tự khác nhau trong từng bộ xác thực, nhưng mọi điều kiện bắt buộc phải được kiểm tra trước khi chấp nhận. Không được bỏ qua điều kiện chỉ vì một bước khác đã thành công.

Một biểu diễn logic đơn giản:

```text
ACCEPT =
    trusted_path
    AND issuer_allowed_for_context
    AND identity_matches_expected_domain
    AND purpose_allowed
    AND policy_profile_accepted
    AND validity_and_status_acceptable
    AND algorithms_acceptable
```

Biểu thức chỉ minh họa logic kết hợp. Chính sách thực tế cần định nghĩa rõ điều kiện bắt buộc, ngoại lệ hợp lệ và cách xử lý khi không thể kiểm tra một điều kiện.

### Hành vi mặc định

Nếu không xác định được CA, namespace hoặc mục đích được phép, không tự suy đoán từ tên hiển thị hoặc từ việc chữ ký hợp lệ. Từ chối theo chính sách và yêu cầu quy trình quản trị cập nhật nếu có nhu cầu hợp lệ.

Nếu dịch vụ trạng thái thu hồi không khả dụng, áp dụng chính sách đã định cho trạng thái không xác định. Không biến lỗi hạ tầng thành chấp nhận chứng chỉ.

Nếu có nhiều đường dẫn, chỉ chọn đường dẫn đáp ứng miền tin cậy và chính sách của ứng dụng. Không chuyển sang trust anchor rộng hơn để tránh lỗi.

## 12. Lỗi cấu hình và rủi ro thường gặp

### Tin mọi chứng chỉ từ một CA

Một CA có thể phát hành nhiều loại chứng chỉ. Nếu ứng dụng chấp nhận tất cả, chứng chỉ thiết bị hoặc thử nghiệm có thể được dùng trong vai trò máy chủ sản xuất.

Cách xử lý: giới hạn CA theo vai trò, namespace, EKU và profile; kiểm tra danh tính cụ thể.

### Dùng CN thay cho định danh được yêu cầu

Tên hiển thị có thể trùng, thay đổi hoặc không theo namespace. Dựa vào CN đơn lẻ có thể dẫn tới ánh xạ nhầm chủ thể.

Cách xử lý: dùng loại SAN hoặc định danh được profile quy định và so khớp chính xác theo quy tắc.

### Bỏ qua EKU hoặc Key Usage

Chứng chỉ được cấp cho một mục đích có thể bị sử dụng ở mục đích khác nếu bên xác thực không kiểm tra extension.

Cách xử lý: xác định rõ mục đích yêu cầu và kiểm tra các ràng buộc tương ứng.

### Dùng policy OID không có định nghĩa

Một OID xuất hiện trong chứng chỉ nhưng không có tài liệu hoặc chủ sở hữu không tạo ra mức bảo đảm có thể kiểm chứng.

Cách xử lý: quản lý OID, profile, quy trình xác minh và chính sách chấp nhận như một phần của quản trị PKI.

### Dùng chung CA cho test và production mà không có ranh giới

Nếu không có namespace hoặc profile được thực thi, chứng chỉ thử nghiệm có thể bị chấp nhận trong môi trường sản xuất.

Cách xử lý: tách CA/trust anchor hoặc áp dụng giới hạn danh tính, policy và authorization đủ chặt; kiểm thử chéo môi trường.

### Tin đường dẫn chéo đầu tiên

Bộ xây dựng đường dẫn có thể tìm thấy một chuỗi hợp lệ về mật mã nhưng kết thúc ở trust anchor không phù hợp.

Cách xử lý: ràng buộc trust anchor theo ứng dụng và đánh giá từng đường dẫn theo chính sách.

### Nhầm xác thực với phân quyền

Một chứng chỉ hợp lệ chỉ chứng minh danh tính trong phạm vi chính sách. Nó không tự cấp quyền truy cập mọi tài nguyên.

Cách xử lý: tách bước xác thực danh tính khỏi quyết định authorization và kiểm thử cả hai.

### Tự động nới lỏng khi gặp lỗi

Bỏ qua CA, EKU, trạng thái thu hồi hoặc hostname để duy trì kết nối có thể mở rộng miền tin cậy ngoài ý muốn.

Cách xử lý: dùng fail-secure; mọi ngoại lệ phải được phê duyệt, giới hạn phạm vi, có thời hạn và được kiểm toán.

## 13. Tình huống thực tế

### Tình huống A: CA đúng nhưng sai miền môi trường

Một chứng chỉ được CA doanh nghiệp phát hành, có chữ ký hợp lệ và còn hạn. SAN chứa `service.test.example`, nhưng ứng dụng đang yêu cầu danh tính `service.prod.example`.

Kết quả: từ chối. CA có thể được tin cậy nhưng danh tính không thuộc miền môi trường mà ứng dụng mong đợi.

### Tình huống B: đúng danh tính nhưng sai mục đích

Chứng chỉ thuộc đúng namespace workload và được CA workload sản xuất phát hành, nhưng EKU chỉ cho phép client authentication trong khi dịch vụ cần chứng chỉ server authentication theo profile.

Kết quả: từ chối cho vai trò server. Không bỏ qua EKU vì tên workload khớp.

### Tình huống C: CA đối tác được tin cho một dịch vụ nhưng không phải mọi dịch vụ

Một gateway được cấu hình tin CA đối tác để nhận chứng chỉ từ hệ thống trao đổi dữ liệu. Một chứng chỉ do CA đó phát hành được dùng để truy cập cổng quản trị nội bộ.

Kết quả: từ chối nếu chính sách cổng quản trị không cho phép CA đối tác hoặc namespace đó. Trust anchor phải được giới hạn theo ngữ cảnh, không lan truyền thành quyền tin cậy toàn hệ thống.

### Tình huống D: chứng chỉ đúng CA và EKU nhưng sai Policy OID

Một ứng dụng yêu cầu chứng chỉ được phát hành theo profile có OID cụ thể. Chứng chỉ có CA và EKU đúng nhưng không chứa policy OID được yêu cầu.

Kết quả: từ chối nếu profile bắt buộc policy đó. Không suy luận mức bảo đảm từ CA hoặc EKU thay cho policy.

### Tình huống E: cùng subject nhưng khác issuer

Hai CA phát hành chứng chỉ có Subject giống nhau cho hai chủ thể thuộc miền quản trị khác nhau. Một ứng dụng chỉ được phép chấp nhận chứng chỉ từ CA nội bộ được chỉ định.

Kết quả: chỉ chứng chỉ có đường dẫn và CA phù hợp mới được xem xét; tên Subject trùng không làm hai danh tính tương đương.

### Tình huống F: workload xác thực thành công nhưng không có quyền gọi API

Workload có chứng chỉ hợp lệ, thuộc namespace sản xuất và đúng EKU. Tuy nhiên, chính sách authorization không cấp quyền gọi endpoint quản trị.

Kết quả: xác thực danh tính thành công nhưng hành động bị từ chối. Không mở rộng quyền chỉ vì chứng chỉ hợp lệ.

## 14. Kiểm thử chính sách chấp nhận

Kiểm thử cần xác minh các điều kiện độc lập và sự kết hợp giữa chúng. Nên có cả ca chứng chỉ đúng CA nhưng sai miền, đúng danh tính nhưng sai mục đích và đúng các thuộc tính chứng chỉ nhưng không có quyền truy cập.

| Ca kiểm thử | Thiết lập | Kết quả mong đợi |
|---|---|---|
| CA và danh tính hợp lệ | Đường dẫn tới CA được phép, SAN thuộc namespace đúng | Tiếp tục kiểm tra mục đích và chính sách |
| CA không được phép | Chứng chỉ hợp lệ về chữ ký nhưng issuer ngoài danh sách cho ngữ cảnh | Từ chối |
| CA đúng, sai namespace | CA được tin nhưng SAN/URI thuộc miền test thay vì prod | Từ chối |
| Danh tính sai | SAN không khớp chủ thể hoặc tên đích mong đợi | Từ chối |
| Subject trùng, issuer khác | Hai CA cấp chứng chỉ có tên giống nhau | Chỉ chấp nhận CA được phép |
| EKU không phù hợp | Chứng chỉ clientAuth dùng cho vai trò serverAuth | Từ chối |
| Key Usage không phù hợp | Bit cần thiết cho mục đích không có hoặc không hợp lệ | Từ chối |
| EKU vắng mặt | Profile có quy định rõ cách xử lý trường hợp vắng mặt | Áp dụng đúng profile; không tự suy diễn |
| Policy OID hợp lệ | OID nằm trong danh sách profile được chấp nhận | Tiếp tục nếu các điều kiện khác đạt |
| Policy OID không biết | OID không có định nghĩa hoặc không được chính sách chấp nhận | Từ chối nếu policy là điều kiện bắt buộc |
| Name Constraints bị vi phạm | CA cấp dưới phát hành tên ngoài phạm vi | Từ chối đường dẫn |
| Path length bị vi phạm | Chuỗi có quá nhiều CA cấp dưới | Từ chối |
| Đường dẫn chéo | Có nhiều đường dẫn, chỉ một đường dẫn kết thúc ở trust anchor được phép | Chọn đường dẫn phù hợp chính sách |
| CA test trong production | Trust store rộng nhưng chính sách môi trường yêu cầu tách miền | Từ chối chứng chỉ test |
| Chứng chỉ hết hạn | notAfter đã qua | Từ chối |
| Chứng chỉ bị thu hồi | CRL/OCSP báo revoked | Từ chối theo chính sách |
| Trạng thái không xác định | Không có đủ dữ liệu trạng thái | Áp dụng chính sách unknown; không coi là good |
| Thuật toán bị cấm | Khóa hoặc chữ ký ngoài danh sách được phép | Từ chối |
| Xác thực thành công, thiếu quyền | Chứng chỉ hợp lệ nhưng không có quyền gọi tài nguyên | Authorization từ chối |
| Header tự khai danh tính | Chủ thể gửi metadata giả mạo định danh | Không dùng metadata chưa xác minh làm căn cứ chấp nhận |
| CA mới chưa phê duyệt | Trust anchor được thêm ngoài quy trình quản trị | Ngăn chặn hoặc phát hiện và cảnh báo |

Nên kiểm thử ở cả mức chứng chỉ đơn lẻ và mức đường dẫn. Một extension có thể hợp lệ khi xét riêng nhưng không hợp lệ trong ngữ cảnh đường dẫn do Name Constraints hoặc policy constraints. Đồng thời, kiểm thử phải xác minh rằng các thành phần khác nhau áp dụng cùng một chính sách cho cùng một ngữ cảnh.

## 15. Checklist quản trị chính sách

Trước khi đưa chính sách chấp nhận vào vận hành, hãy trả lời:

1. CA nào được phép phát hành cho từng loại chủ thể và mục đích?
2. Trust anchor được phân phối và thay đổi qua quy trình nào?
3. Namespace nào đại diện cho người dùng, thiết bị, workload, đối tác và môi trường?
4. Ai có quyền đăng ký định danh trong từng namespace?
5. SAN hoặc thuộc tính nào được dùng để ánh xạ danh tính?
6. Có quy tắc tránh trùng và tái sử dụng định danh không?
7. Key Usage và EKU nào bắt buộc cho từng vai trò?
8. Policy OID nào được chấp nhận và ai quản lý ý nghĩa của chúng?
9. Name Constraints và path length được áp dụng ra sao?
10. Đường dẫn chéo được xử lý theo trust anchor và chính sách nào?
11. Thời hạn, thu hồi và thuật toán có được kiểm tra nhất quán không?
12. Có tách CA/trust store giữa test, staging và production không?
13. Xác thực chứng chỉ được tách khỏi authorization như thế nào?
14. Khi thiếu thông tin hoặc gặp lỗi, hệ thống có từ chối an toàn không?
15. Các thay đổi CA, namespace, profile và policy có được phê duyệt, ghi log và kiểm thử không?

## Kết luận

Chính sách chấp nhận chứng chỉ phải kết hợp CA được phép, miền danh tính và mục đích sử dụng trong đúng ngữ cảnh. Tin cậy một CA chỉ tạo cơ sở xây dựng đường dẫn; nó không có nghĩa mọi chứng chỉ do CA đó phát hành đều phù hợp. Bên xác thực cần kiểm tra namespace, SAN, Name Constraints, Key Usage, EKU, Certificate Policies, thời hạn, trạng thái thu hồi và thuật toán theo profile.

Một quyết định tốt phân biệt rõ xác thực đường dẫn, ánh xạ danh tính và phân quyền. Chứng chỉ đúng CA nhưng sai môi trường, sai danh tính hoặc sai mục đích phải bị từ chối. Chứng chỉ đã xác thực vẫn cần qua bước authorization trước khi được phép thực hiện hành động. Việc quản trị CA, namespace và profile rõ ràng giúp giới hạn miền tin cậy, giảm nguy cơ dùng nhầm chứng chỉ và giữ quyết định xác thực nhất quán giữa các hệ thống.
