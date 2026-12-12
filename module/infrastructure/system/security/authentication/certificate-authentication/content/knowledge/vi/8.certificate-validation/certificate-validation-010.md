# Kiểm tra name constraints và các ràng buộc định danh của tổ chức

Trong PKI, một CA trung gian thường được ủy quyền phát hành chứng chỉ cho một phạm vi chủ thể nhất định. Ví dụ, CA phục vụ dịch vụ nội bộ có thể chỉ được phát hành chứng chỉ cho tên thuộc miền của tổ chức; CA dành cho một đơn vị có thể chỉ được phát hành chứng chỉ cho các định danh thuộc đơn vị đó. Nếu bên xác minh chỉ kiểm tra chữ ký CA và thời hạn chứng chỉ, một chứng chỉ được ký hợp lệ nhưng chứa tên nằm ngoài phạm vi ủy quyền vẫn có thể bị chấp nhận.

X.509 cung cấp phần mở rộng **Name Constraints** để giới hạn không gian tên mà các chứng chỉ phía dưới một CA được phép sử dụng. Ràng buộc có thể áp dụng cho DNS, địa chỉ email, URI, địa chỉ IP và tên phân biệt (Distinguished Name, DN), cùng các dạng tên khác được định nghĩa trong chuẩn. Khi kết hợp với việc xác minh chuỗi chứng chỉ, Name Constraints giúp giới hạn phạm vi định danh mà CA trung gian có thể chứng thực.

Bài học trình bày xác minh chứng chỉ và ràng buộc định danh ở mức bảo mật tổng quát, độc lập với ngôn ngữ lập trình, thư viện, hệ điều hành hoặc nền tảng triển khai.

## Name Constraints giải quyết vấn đề gì?

Giả sử tổ chức có một CA trung gian được giao phát hành chứng chỉ cho các dịch vụ thuộc `corp.example`. CA này có thể ký một chứng chỉ cho `api.corp.example`, nhưng nếu khóa CA bị lạm dụng hoặc quy trình phát hành cấu hình sai, nó cũng có thể ký một chứng chỉ cho `admin.external.example`. Chữ ký của CA vẫn hợp lệ về mặt mật mã. Điều cần kiểm tra thêm là CA đó có được phép phát hành chứng chỉ cho namespace `external.example` hay không.

Name Constraints cho phép CA cấp trên đặt giới hạn cho các tên xuất hiện trong chứng chỉ được phát hành bên dưới nó trên đường dẫn chứng thực. Bên xác minh đánh giá các giới hạn này trong quá trình xác minh đường dẫn (certificate path validation). Nhờ đó, một CA trung gian có thể được tin cậy cho một miền tên hoặc một nhánh DN mà không được tự do chứng thực mọi định danh.

Name Constraints trả lời câu hỏi: **các tên trong chứng chỉ phía dưới CA này có nằm trong phạm vi tên mà đường dẫn tin cậy cho phép không?** Nó không trả lời đầy đủ các câu hỏi sau:

- Chủ thể có thực sự là tổ chức pháp lý được nêu trong chứng chỉ hay không?
- Người gửi yêu cầu cấp chứng chỉ có quyền đại diện cho tổ chức hay không?
- Chủ thể đã xác thực có được phép gọi một API hoặc truy cập một tài nguyên cụ thể hay không?
- Chứng chỉ có đúng mục đích sử dụng, còn hiệu lực và chưa bị thu hồi hay không?

Các câu hỏi này cần những kiểm tra khác như thẩm tra danh tính, chính sách cấp phát, xác minh chuỗi, Key Usage, Extended Key Usage (EKU), trạng thái thu hồi và authorization.

## Cấu trúc của phần mở rộng Name Constraints

Name Constraints là phần mở rộng trong chứng chỉ CA. Nó có hai nhóm giới hạn:

- `permittedSubtrees`: các không gian tên được phép. Một tên thuộc loại được giới hạn phải nằm trong ít nhất một subtree được cho phép.
- `excludedSubtrees`: các không gian tên bị loại trừ. Một tên không được nằm trong bất kỳ subtree bị loại trừ nào.

Ví dụ khái niệm:

```text
CA trung gian: Corporate Services CA

permittedSubtrees:
  dNSName: corp.example
  directoryName: C=VN / O=Example Corporation

excludedSubtrees:
  dNSName: .restricted.corp.example
```

Trong ví dụ, CA bị giới hạn trong miền DNS `corp.example` và nhánh DN thuộc tổ chức `Example Corporation`; một miền con bị loại trừ riêng không được chấp nhận. Đây là mô tả ý nghĩa, không phải cú pháp cấu hình hoàn chỉnh cho mọi công cụ tạo chứng chỉ.

Theo profile X.509 của RFC 5280, Name Constraints phải được đánh dấu **critical**. Điều này yêu cầu bên xác minh phải hiểu và thực thi phần mở rộng. Nếu một bộ xác minh không thể xử lý phần mở rộng critical hoặc không thể đánh giá dạng tên có liên quan, nó phải từ chối đường dẫn thay vì âm thầm bỏ qua giới hạn. Name Constraints được đặt trong chứng chỉ CA; không dùng nó như một thuộc tính tùy ý của chứng chỉ đầu cuối để tự giới hạn chính nó.

### Cách kết hợp permitted và excluded

Với một loại tên có giới hạn, tên phải thỏa điều kiện được phép và đồng thời không được rơi vào vùng bị loại trừ. Nói cách khác, `excludedSubtrees` luôn loại bỏ tên thuộc vùng bị cấm, kể cả khi tên đó cũng khớp một vùng được cho phép.

Khi đường dẫn có nhiều CA đưa ra giới hạn, các giới hạn được tích lũy:

- Các vùng `permitted` phải cùng được thỏa mãn; về mặt tập hợp, phạm vi cuối cùng là phần giao của các phạm vi được phép trên đường dẫn.
- Các vùng `excluded` được cộng dồn; một tên bị loại trừ bởi bất kỳ giới hạn áp dụng nào đều không hợp lệ.

Ví dụ, một CA cấp trên chỉ cho phép DNS trong `corp.example`, còn CA trung gian bên dưới chỉ được phép phát hành trong `payments.corp.example`. Chứng chỉ `api.payments.corp.example` có thể nằm trong phần giao của hai phạm vi. Chứng chỉ `hr.corp.example` không nằm trong phạm vi hẹp hơn của CA bên dưới nên phải bị từ chối, dù vẫn thuộc miền mà CA cấp trên cho phép.

Nếu không có giới hạn cho một loại tên cụ thể, không được tự suy diễn rằng loại tên đó bị cấm. Cần đánh giá đúng các subtree được khai báo, dạng tên được áp dụng và quy tắc của chuẩn; không diễn giải một danh sách DNS thành giới hạn tự động cho mọi loại SAN khác.

## Những dạng tên có thể bị ràng buộc

Name Constraints làm việc với các dạng `GeneralName` trong X.509. Những dạng thường gặp gồm DNS, email, URI, IP và `directoryName`. Việc kiểm tra phải theo ngữ nghĩa của từng dạng tên; không thể dùng một phép so sánh chuỗi chung cho tất cả.

| Dạng tên | Vị trí thường gặp | Ý nghĩa ràng buộc |
|---|---|---|
| `dNSName` | SAN chứa tên DNS của máy chủ hoặc dịch vụ | Giới hạn miền hoặc tên DNS được phép |
| `rfc822Name` | SAN chứa địa chỉ email | Giới hạn mailbox hoặc miền email |
| `uniformResourceIdentifier` | SAN chứa URI định danh | Giới hạn phần host theo quy tắc URI name constraint |
| `iPAddress` | SAN chứa địa chỉ IP | Giới hạn địa chỉ hoặc mạng IP theo mask |
| `directoryName` | Subject DN hoặc tên DN trong SAN | Giới hạn nhánh tên phân biệt trong cây DN |
| `registeredID` và các dạng khác | Định danh theo OID hoặc dạng tên chuyên biệt | Chỉ được đánh giá đúng khi bộ xác minh hỗ trợ và chính sách xác định ngữ nghĩa |

### DNS name constraints

Ràng buộc DNS xác định miền tên mà CA được phép chứng thực. Ví dụ, constraint `corp.example` có thể cho phép tên `corp.example` và các tên con như `api.corp.example`, `auth.dev.corp.example`. Constraint bắt đầu bằng dấu chấm như `.corp.example` chỉ áp dụng cho các tên nằm bên dưới miền đó theo quy tắc DNS subtree, không bao gồm chính tên gốc `corp.example`.

Ví dụ minh họa:

| Constraint | Tên | Kết quả theo ngữ nghĩa subtree |
|---|---|---|
| `corp.example` | `corp.example` | Thuộc phạm vi |
| `corp.example` | `api.corp.example` | Thuộc phạm vi |
| `.corp.example` | `api.corp.example` | Thuộc phạm vi |
| `.corp.example` | `corp.example` | Không thuộc phạm vi con được chỉ định |
| `corp.example` | `corp-example.net` | Ngoài phạm vi |

Phép so sánh cần tuân theo quy tắc tên DNS, ranh giới label và xử lý tên miền quốc tế hóa thích hợp. Không nên dùng so khớp chuỗi con đơn giản: `notcorp.example` không phải tên con của `corp.example` chỉ vì chuỗi ký tự có phần đuôi giống nhau.

### Email name constraints

Với `rfc822Name`, constraint có thể giới hạn một mailbox cụ thể hoặc một miền email. Ví dụ, constraint `operator@corp.example` giới hạn đúng mailbox đó; constraint `corp.example` có thể áp dụng cho mailbox thuộc miền này; dạng `.corp.example` dùng để giới hạn các miền con theo quy tắc của email name constraints.

Không nên nhầm địa chỉ email với tên DNS của máy chủ. Hai dạng này có quy tắc subtree riêng. Một CA được phép cấp chứng chỉ cho máy chủ `mail.corp.example` không tự động có quyền cấp chứng chỉ cho mọi địa chỉ email trong miền đó.

### URI name constraints

Với SAN dạng URI, name constraint tập trung vào phần host của URI theo quy tắc X.509; constraint không phải là một bộ lọc tùy ý cho toàn bộ scheme, path, query hoặc fragment. Ví dụ, nếu URI định danh workload có host `service.corp.example`, constraint cần giới hạn namespace host tương ứng.

Nếu tổ chức muốn phân biệt các loại URI theo scheme hoặc cấu trúc path, cần có chính sách ứng dụng bổ sung. Không được cho rằng một URI constraint đã kiểm soát mọi thành phần của URI.

### IP address name constraints

Ràng buộc IP biểu diễn phạm vi địa chỉ bằng địa chỉ mạng và mask. Ví dụ, một constraint tương đương mạng `192.0.2.0/24` giới hạn địa chỉ trong dải mạng đó. Trong cấu trúc X.509, giá trị IP name constraint được mã hóa bằng phần địa chỉ và phần mask, không phải chỉ là chuỗi IP thông thường.

Khi kiểm tra, cần xác định đúng họ địa chỉ IPv4 hoặc IPv6, mask và cách biểu diễn. Không nên so sánh văn bản địa chỉ hoặc bỏ qua mask. Một địa chỉ IPv6 có nhiều cách viết tương đương; phép kiểm tra phải dựa trên biểu diễn địa chỉ theo chuẩn.

### directoryName và nhánh định danh tổ chức

`directoryName` cho phép giới hạn DN theo một nhánh trong cây tên X.500. Đây là dạng quan trọng khi tổ chức dùng DN để biểu diễn quốc gia, tổ chức, đơn vị và chủ thể.

Ví dụ khái niệm về một nhánh DN:

```text
C=VN
  O=Example Corporation
    OU=Payments
      CN=Payment Gateway
```

Nếu CA được phép cấp chứng chỉ trong nhánh `C=VN / O=Example Corporation`, một DN nằm sâu hơn như `OU=Payments / CN=Payment Gateway` có thể thuộc subtree đó theo quy tắc so khớp DN. Một DN thuộc `O=Another Corporation` nằm ngoài nhánh được phép.

Không được kiểm tra DN bằng cách so sánh tiền tố chuỗi hiển thị. DN là cấu trúc các Relative Distinguished Name (RDN) và cần được so khớp theo quy tắc tên X.500/LDAP thích hợp. Cách hiển thị DN có thể đảo thứ tự thành phần tùy công cụ, và các quy tắc chuẩn hóa/so khớp thuộc tính cũng quan trọng. Chuỗi `O=Example Corporation West` không tự động thuộc nhánh `O=Example Corporation` chỉ vì có cùng tiền tố ký tự.

Các thuộc tính `O` (Organization), `OU` (Organizational Unit), `C` (Country) hoặc `CN` có thể xuất hiện trong Subject DN, nhưng giá trị của chúng không tự chứng minh tư cách pháp lý hay quyền đại diện. CA/RA phải xác minh bằng chứng tổ chức trong quy trình đăng ký. Name Constraints giới hạn namespace mà CA phía dưới được phép sử dụng; nó không thay thế việc thẩm tra tổ chức.

## Cách Name Constraints được áp dụng trên đường dẫn chứng chỉ

Name Constraints được đánh giá trong quá trình xác minh đường dẫn chứng thực. Một CA có thể đưa ra giới hạn cho các chứng chỉ nằm phía dưới nó trong đường dẫn. Giới hạn không dùng để tự đánh giá tên của chính chứng chỉ CA đang mang phần mở rộng; nó được áp dụng cho các chứng chỉ tiếp theo trong đường dẫn theo quy tắc path processing.

```mermaid
flowchart TD
    T[Trust anchor được cấu hình] --> R[Root hoặc CA cấp trên]
    R --> I[CA trung gian có Name Constraints]
    I --> L[Chứng chỉ đầu cuối]
    L --> V[Bên xác minh xử lý đường dẫn]
    V --> A[Xác minh chữ ký và Basic Constraints]
    A --> B[Tích lũy permitted/excluded subtrees]
    B --> C[Kiểm tra Subject DN và các tên SAN liên quan]
    C --> D{Tất cả tên thỏa giới hạn?}
    D -- Có --> E[Tiếp tục kiểm tra thời hạn, mục đích và trạng thái]
    D -- Không --> F[Từ chối đường dẫn chứng chỉ]
```

Một trình xác minh thường cần thực hiện các công việc sau:

1. Xây dựng đường dẫn từ chứng chỉ đầu cuối đến trust anchor được chấp nhận.
2. Kiểm tra chữ ký, Basic Constraints, Key Usage và các điều kiện CA của từng chứng chỉ trung gian.
3. Thu thập Name Constraints từ các CA có phần mở rộng áp dụng trên đường dẫn.
4. Tích lũy các subtree được phép và bị loại trừ theo đúng thứ tự xử lý đường dẫn.
5. Đánh giá các tên liên quan trong Subject DN và SAN của các chứng chỉ phía dưới.
6. Từ chối nếu có tên nằm ngoài phạm vi được phép, nằm trong vùng bị loại trừ hoặc có phần mở rộng critical không thể xử lý.
7. Tiếp tục các bước xác minh khác như thời hạn, EKU, chính sách chứng chỉ và trạng thái thu hồi.

Các chứng chỉ CA `self-issued` (Subject và Issuer trùng nhau) có một ngoại lệ trong path validation: Name Constraints không được áp dụng lên chứng chỉ self-issued, trừ khi đó là chứng chỉ cuối cùng trong đường dẫn. Quy tắc này hỗ trợ CA rollover. `Self-issued` không đồng nghĩa với `self-signed`; bộ xác minh vẫn phải áp dụng giới hạn cho chứng chỉ đầu cuối và tuân thủ đầy đủ quy tắc xử lý đường dẫn.

### Ví dụ tích lũy giới hạn qua nhiều CA

Giả sử đường dẫn có hai CA trung gian:

| Cấp | Giới hạn DNS được phép | Giới hạn bị loại trừ |
|---|---|---|
| Corporate CA | `corp.example` | `.blocked.corp.example` |
| Payments CA | `.payments.corp.example` | `.legacy.payments.corp.example` |

Các kết quả minh họa:

| Tên trong chứng chỉ đầu cuối | Kết quả | Lý do |
|---|---|---|
| `api.payments.corp.example` | Chấp nhận về mặt Name Constraints | Nằm trong phạm vi cả hai CA cho phép và không bị loại trừ |
| `corp.example` | Từ chối | Không nằm trong subtree hẹp hơn mà Payments CA được phép phát hành |
| `hr.corp.example` | Từ chối | Thuộc phạm vi Corporate CA nhưng ngoài phạm vi Payments CA |
| `db.legacy.payments.corp.example` | Từ chối | Nằm trong vùng bị loại trừ của Payments CA |
| `service.blocked.corp.example` | Từ chối | Nằm trong vùng bị loại trừ của Corporate CA |

“Chấp nhận về mặt Name Constraints” chỉ có nghĩa tên vượt qua loại kiểm tra này. Chứng chỉ vẫn có thể bị từ chối vì chữ ký sai, hết hạn, sai EKU, bị thu hồi, tên dịch vụ không khớp với yêu cầu kết nối hoặc chính sách cục bộ không chấp nhận CA.

## Ràng buộc định danh tổ chức trong thiết kế PKI

Tổ chức có thể chia namespace thành nhiều miền trách nhiệm: dịch vụ Internet, dịch vụ nội bộ, thiết bị, người dùng, workload, môi trường thử nghiệm và môi trường sản xuất. Cấu trúc CA và Name Constraints nên phản ánh ranh giới đó.

Ví dụ:

- CA dành cho dịch vụ công khai chỉ được phép cấp chứng chỉ trong các miền DNS công khai do tổ chức kiểm soát.
- CA dành cho workload nội bộ chỉ được phép cấp URI hoặc DNS định danh trong namespace nội bộ đã quy định.
- CA dành cho một đơn vị chỉ được phép cấp DN thuộc nhánh tổ chức của đơn vị đó.
- CA dành cho thiết bị có thể bị giới hạn vào namespace thiết bị hoặc dải định danh riêng.

Việc phân chia CA theo namespace giúp giới hạn thiệt hại nếu một CA trung gian bị lạm dụng. Tuy nhiên, Name Constraints chỉ giới hạn những dạng tên mà phần mở rộng hỗ trợ và bộ xác minh thực thi. Nếu tổ chức đưa quyền hoặc thuộc tính nghiệp vụ vào một extension tùy chỉnh, Name Constraints không tự hiểu ý nghĩa của thuộc tính đó. Ứng dụng vẫn phải kiểm tra các claim hoặc định danh tùy chỉnh theo chính sách riêng.

### Không nhầm Name Constraints với các ràng buộc X.509 khác

Một số phần mở rộng khác cũng có từ “constraint” hoặc giới hạn phạm vi nhưng giải quyết vấn đề khác:

| Cơ chế | Phạm vi kiểm soát | Không thay thế cho |
|---|---|---|
| Name Constraints | Namespace của tên trong các chứng chỉ phía dưới CA | Thẩm tra danh tính, quyền đăng ký và authorization |
| Basic Constraints / `pathLenConstraint` | Chứng chỉ có phải CA hay không và số cấp CA trung gian được phép phía dưới | Giới hạn DNS, DN, email hoặc IP |
| Key Usage | Các thao tác mật mã được phép với khóa | Danh tính hoặc phạm vi tên |
| Extended Key Usage | Mục đích chứng chỉ như server authentication hoặc client authentication | Kiểm tra tên thuộc namespace nào |
| Certificate Policies | Các chính sách chứng chỉ được áp dụng và xử lý trên đường dẫn | Ràng buộc subtree tên |
| Policy Constraints / `inhibitAnyPolicy` | Cách xử lý policy OID trong đường dẫn | Kiểm tra SAN hoặc Subject DN |
| Authorization của ứng dụng | Hành động và tài nguyên mà principal được phép sử dụng | Xác minh đường dẫn chứng chỉ |

Một chứng chỉ có thể thỏa Name Constraints nhưng vẫn sai EKU. Một chứng chỉ có thể có policy OID phù hợp nhưng tên SAN nằm ngoài namespace được phép. Một DN nằm trong nhánh tổ chức không có nghĩa chủ thể được quyền quản trị mọi tài nguyên của tổ chức. Các kiểm tra phải được thực hiện độc lập và kết hợp theo chính sách.

## Các trường hợp biên và lỗi triển khai

| Trường hợp | Rủi ro hoặc kết quả sai | Cách xử lý đúng |
|---|---|---|
| Chỉ kiểm tra chữ ký CA, bỏ qua Name Constraints | Chứng chỉ ngoài namespace vẫn được chấp nhận | Dùng path validator thực thi đầy đủ extension critical |
| So sánh DNS bằng chuỗi con | Tên có phần đuôi giống nhau nhưng khác ranh giới label có thể bị chấp nhận sai | So khớp theo label và quy tắc DNS subtree |
| So sánh DN bằng chuỗi hiển thị | Nhầm thứ tự RDN, cách chuẩn hóa hoặc tiền tố ký tự | Dùng quy tắc matching của DN, không dùng string prefix |
| Chỉ kiểm tra Subject CN | Bỏ sót SAN hoặc định danh khác cần kiểm tra | Xác định và kiểm tra đúng các dạng tên trong Subject/SAN theo chuẩn và profile |
| Cho rằng constraint DNS cũng giới hạn URI, email hoặc IP | Một loại tên khác có thể vượt khỏi namespace dự kiến | Khai báo và xác minh từng GeneralName type cần kiểm soát |
| CA trung gian thiếu constraint cần thiết | CA có thể phát hành tên rộng hơn phạm vi tổ chức mong muốn | Thiết kế hierarchy và profile phát hành với giới hạn rõ ràng |
| Bỏ qua extension critical không hỗ trợ | Bộ xác minh chấp nhận đường dẫn mà không hiểu giới hạn | Từ chối đường dẫn nếu không thể xử lý extension critical |
| Chỉ kiểm tra chứng chỉ đầu cuối riêng lẻ | Không đánh giá được các giới hạn tích lũy từ CA trung gian | Xác minh toàn bộ đường dẫn đến trust anchor |
| Tin `O` hoặc `OU` trong Subject như bằng chứng pháp lý | Chủ thể có thể tự khai giá trị tổ chức không được xác minh | Thẩm tra danh tính và quyền đăng ký tại RA/CA |
| Tin một chứng chỉ hợp lệ là được phép truy cập | Nhầm xác thực với phân quyền | Ánh xạ principal và kiểm tra quyền ứng dụng riêng |

## Kiểm thử Name Constraints

Kiểm thử cần bao phủ từng dạng tên được tổ chức sử dụng, các CA trên đường dẫn và những trường hợp ranh giới. Không nên chỉ thử một tên DNS hợp lệ rồi kết luận phần mở rộng hoạt động đúng.

Các nhóm test quan trọng gồm:

1. **DNS nằm trong permitted subtree:** tên gốc và tên con được cho phép phải vượt qua Name Constraints theo quy tắc dấu chấm và label.
2. **DNS ngoài permitted subtree:** tên ở miền khác hoặc có phần đuôi ký tự giống nhưng khác ranh giới label phải bị từ chối.
3. **Excluded subtree:** tên thuộc vùng bị loại trừ phải bị từ chối ngay cả khi nó cũng nằm trong vùng permitted rộng hơn.
4. **Nhiều CA trung gian:** kiểm tra phần giao của permitted subtrees và hợp của excluded subtrees trên toàn đường dẫn.
5. **Email:** kiểm tra mailbox cụ thể, miền email và miền con theo quy tắc `rfc822Name`.
6. **URI:** kiểm tra host thuộc và không thuộc namespace; xác nhận không nhầm path hoặc scheme với host constraint.
7. **IP:** kiểm tra địa chỉ thuộc mạng, ngoài mạng, IPv4 và IPv6 theo mask.
8. **directoryName:** kiểm tra DN thuộc nhánh tổ chức, DN ở nhánh khác, RDN có giá trị gần giống và cách hiển thị đảo thứ tự.
9. **Critical extension:** xác nhận bộ xác minh thực thi Name Constraints và từ chối extension critical không thể xử lý.
10. **Path variants:** nếu có nhiều đường dẫn chứng thực hợp lệ, xác minh mỗi đường dẫn được xây dựng đều được đánh giá theo các giới hạn của chính nó.
11. **Self-issued CA certificate:** kiểm tra đúng quy tắc ngoại lệ trong path processing, không bỏ qua giới hạn của chứng chỉ đầu cuối.
12. **Kiểm tra độc lập:** xác nhận chứng chỉ vẫn bị từ chối khi sai thời hạn, EKU, chữ ký hoặc trạng thái thu hồi dù tên nằm trong subtree hợp lệ.

Một bộ test nên ghi rõ đường dẫn chứng thực được sử dụng, trust anchor, các CA trung gian, các extension liên quan và tên cụ thể gây ra quyết định. Điều này giúp phân biệt lỗi Name Constraints với lỗi xây dựng đường dẫn, lỗi trust store hoặc lỗi chính sách ứng dụng.

## Tiêu chí review thiết kế và vận hành

Khi review một PKI có ràng buộc định danh tổ chức, hãy xác nhận:

- Mỗi CA trung gian có phạm vi namespace và mục đích phát hành được xác định rõ.
- Name Constraints được đặt trên chứng chỉ CA phù hợp, được đánh dấu critical và được phát hành theo profile đã kiểm soát.
- Các loại tên thực tế xuất hiện trong Subject/SAN đã được xác định; không giả định một constraint DNS bao phủ mọi loại tên.
- Bộ xác minh xây dựng và kiểm tra toàn bộ đường dẫn, tích lũy các giới hạn từ mọi CA liên quan.
- Phép so khớp DNS, email, URI, IP và directoryName tuân theo quy tắc riêng của từng GeneralName type.
- DN tổ chức được so khớp theo cấu trúc và quy tắc X.500; bằng chứng pháp lý và quyền đại diện vẫn được thẩm tra riêng.
- Mọi thay đổi CA, trust anchor, namespace hoặc định danh tổ chức đều có quy trình phê duyệt và kiểm thử.
- Certificate Policies, EKU, Key Usage, trạng thái thu hồi và authorization được kiểm tra riêng với Name Constraints.
- Lỗi hoặc extension critical không hỗ trợ dẫn đến từ chối an toàn, không âm thầm bỏ qua.
- Nhật ký xác minh cho phép điều tra đường dẫn và lý do một tên bị chấp nhận hoặc từ chối mà không làm lộ bí mật.

## Kết luận

Name Constraints giới hạn namespace mà CA có thể chứng thực trong các chứng chỉ phía dưới nó trên đường dẫn tin cậy. `permittedSubtrees` xác định vùng được phép, `excludedSubtrees` loại bỏ vùng cấm; các giới hạn tích lũy qua nhiều CA trung gian. Việc xác minh phải hiểu đúng từng dạng tên như DNS, email, URI, IP và directoryName. Ràng buộc DN có thể giúp giới hạn nhánh định danh tổ chức, nhưng không thay thế thẩm tra tư cách pháp lý hoặc quyền đại diện. Name Constraints cũng không thay thế EKU, certificate policies, trạng thái thu hồi hay authorization. Chỉ khi toàn bộ đường dẫn và từng chính sách liên quan được kiểm tra, relying party mới có cơ sở quyết định có chấp nhận chứng chỉ hay không.
