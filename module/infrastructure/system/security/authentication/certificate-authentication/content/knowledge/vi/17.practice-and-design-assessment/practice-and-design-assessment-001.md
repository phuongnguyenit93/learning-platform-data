# Thiết kế PKI nội bộ với CA gốc, CA trung gian và các vai trò chứng chỉ

Một hạ tầng khóa công khai nội bộ (Public Key Infrastructure — PKI) cần cung cấp cách phát hành, xác minh, gia hạn và thu hồi chứng chỉ có thể quản trị trong suốt vòng đời. Thiết kế PKI không chỉ là tạo một CA rồi cấp chứng chỉ cho các hệ thống. Cần xác định miền tin cậy, phân cấp CA, vai trò chứng chỉ, cách bảo vệ khóa ký, quy trình xác minh danh tính, cơ chế thu hồi và trách nhiệm vận hành.

Mô hình phổ biến là dùng **CA gốc (Root CA)** làm điểm neo tin cậy, CA trung gian (Intermediate CA) để phân tách chính sách và phạm vi phát hành, rồi các CA cấp phát (Issuing CA) phát hành chứng chỉ cho máy chủ, máy khách, người dùng hoặc thiết bị. Root CA thường được giữ ngoại tuyến và chỉ hoạt động trong các nghi thức quản trị có kiểm soát. Các Issuing CA được vận hành trực tuyến trong phạm vi giới hạn để phục vụ yêu cầu cấp chứng chỉ hằng ngày.

Bài học này hướng dẫn thiết kế một PKI nội bộ tổng quát: xác định yêu cầu, xây dựng cây CA, phân chia vai trò chứng chỉ, bảo vệ khóa và quyền vận hành, xây dựng profile phát hành, triển khai thu hồi, lập kế hoạch vòng đời và kiểm thử thiết kế. Nội dung áp dụng cho bảo mật và xác thực chứng chỉ nói chung, độc lập với ngôn ngữ lập trình hay nền tảng triển khai.

## 1. Xác định yêu cầu và miền tin cậy trước khi tạo CA

Trước khi chọn số tầng CA, cần xác định PKI phục vụ những danh tính và mục đích nào. Một PKI nội bộ có thể cấp chứng chỉ cho:

- Máy chủ và dịch vụ cần được xác thực qua TLS.
- Máy khách, workload hoặc dịch vụ cần xác thực hai chiều (mTLS).
- Người dùng hoặc quản trị viên cần xác thực bằng chứng chỉ.
- Thiết bị, máy móc hoặc thành phần hạ tầng cần danh tính mật mã.
- Thành phần cần ký hoặc xác minh dữ liệu theo một chính sách riêng, nếu nằm trong phạm vi PKI.

Không nên gộp mọi loại danh tính vào cùng một profile hoặc cùng một CA phát hành nếu chúng có mức rủi ro, quy trình xác minh và yêu cầu thu hồi khác nhau.

### 1.1. Các câu hỏi thiết kế ban đầu

| Câu hỏi | Quyết định cần ghi lại |
|---|---|
| PKI phục vụ những đối tượng nào? | Máy chủ, máy khách, người dùng, thiết bị, dịch vụ hoặc các nhóm được quản lý |
| Những mục đích nào được phép? | Xác thực máy chủ, xác thực máy khách, xác thực người dùng hoặc mục đích khác đã được phê duyệt |
| Ai có quyền xác minh danh tính trước khi cấp? | Registration Authority (RA), nhóm vận hành hoặc quy trình phê duyệt |
| Miền nào được phép tin cậy? | Tổ chức, môi trường, tenant, mạng, đối tác hoặc vùng triển khai |
| Rủi ro của khóa CA ở mức nào? | Mức bảo vệ vật lý, HSM, phân quyền, sao lưu và khôi phục |
| Thu hồi phải có hiệu lực nhanh đến đâu? | Mục tiêu cập nhật CRL/OCSP, cache và xử lý phiên cũ |
| Ai vận hành từng cấp CA? | Vai trò, trách nhiệm và người phê duyệt độc lập |
| Hệ thống cần hoạt động khi CA ngoại tuyến không? | Quy trình cấp phát, gia hạn và khôi phục khi Root CA không hoạt động |

### 1.2. Phân biệt miền tin cậy với cấu trúc tổ chức

Một đơn vị tổ chức không nhất thiết tương ứng với một CA riêng; ngược lại, một miền tin cậy có thể cần nhiều CA để phân tách vai trò. Quyết định dựa trên mức rủi ro và chính sách xác thực, không chỉ dựa trên sơ đồ phòng ban.

Ví dụ, chứng chỉ máy chủ công khai nội bộ và chứng chỉ máy khách mTLS cho workload có thể cần CA phát hành riêng vì:

- Danh tính được xác minh theo quy trình khác nhau.
- Mục đích sử dụng và EKU khác nhau.
- Quyền truy cập và tác động khi khóa bị lộ khác nhau.
- Đối tượng tin cậy có thể không giống nhau.
- Chu kỳ gia hạn, thời hạn và tốc độ thu hồi khác nhau.

Tách miền tin cậy giúp giới hạn tác động khi một CA cấp phát bị xâm phạm. Tuy nhiên, quá nhiều CA làm tăng chi phí vận hành, cập nhật trust store, giám sát và khôi phục. Cần cân bằng số lượng CA với khả năng quản trị thực tế.

## 2. Mô hình phân cấp Root CA – Intermediate CA – Issuing CA

### 2.1. Root CA

Root CA là gốc của một nhánh PKI và thường được cấu hình làm trust anchor trong các hệ thống cần xác minh chứng chỉ. Root CA ký chứng chỉ cho các CA cấp dưới, chứ không nên dùng để cấp chứng chỉ máy chủ hoặc máy khách thông thường.

Đặc điểm thiết kế thường gặp:

- Khóa riêng Root CA được bảo vệ ở mức cao, thường lưu trong HSM hoặc thiết bị mật mã phù hợp.
- Root CA được giữ ngoại tuyến phần lớn thời gian và chỉ kích hoạt khi thực hiện nghi thức được phê duyệt, chẳng hạn ký CA trung gian, gia hạn hoặc thu hồi CA cấp dưới.
- Quyền truy cập vật lý và logic được phân tách; thao tác quan trọng cần nhiều người cùng tham gia.
- Chứng chỉ Root CA có thời hạn dài hơn CA trung gian, nhưng thời hạn cụ thể phải dựa trên chính sách và kế hoạch thay thế.
- Quy trình sao lưu, phục hồi và hủy khóa phải được kiểm soát và kiểm toán.

Root CA là điểm tin cậy có phạm vi ảnh hưởng lớn. Nếu khóa riêng Root CA bị xâm phạm, kẻ tấn công có thể tạo CA cấp dưới giả được các bên tin cậy chấp nhận. Vì vậy, giảm tần suất sử dụng và bảo vệ nghi thức vận hành Root CA là biện pháp giảm rủi ro quan trọng.

### 2.2. Intermediate CA

Intermediate CA được Root CA hoặc một CA cấp trên ký chứng chỉ. Nó tạo một lớp phân tách chính sách và phạm vi. Intermediate CA có thể đóng vai trò Policy CA hoặc trực tiếp là Issuing CA tùy thiết kế.

Lợi ích:

- Root CA không cần trực tiếp ký chứng chỉ cuối.
- Có thể giới hạn một nhánh CA theo miền, môi trường hoặc loại danh tính.
- Có thể thu hồi một CA trung gian bị xâm phạm mà không phải thay Root CA, dù sự kiện vẫn cần xử lý toàn bộ chứng chỉ phía dưới và trust policy.
- Có thể thay một CA phát hành riêng mà không thay đổi điểm neo tin cậy gốc.

Intermediate CA cần có `Basic Constraints` cho phép CA, giới hạn `pathLenConstraint` nếu phù hợp, Key Usage có `keyCertSign` và các ràng buộc bổ sung theo chính sách. Không nên cấp cho CA trung gian quyền phát hành rộng hơn phạm vi mà nó cần.

### 2.3. Issuing CA

Issuing CA là CA trực tiếp phát hành chứng chỉ cuối cho máy chủ, máy khách, người dùng hoặc thiết bị. Issuing CA thường hoạt động trực tuyến để đáp ứng yêu cầu cấp và gia hạn, nhưng khóa riêng vẫn phải được bảo vệ bằng HSM hoặc cơ chế tương đương theo mức rủi ro.

Issuing CA cần được giới hạn:

- Chỉ phát hành những profile được phê duyệt.
- Chỉ nhận yêu cầu từ nguồn đăng ký được phép.
- Xác minh yêu cầu đã được RA hoặc quy trình quản trị phê duyệt.
- Không cho người yêu cầu tự chọn thuộc tính nhạy cảm như CA flag, EKU, SAN tùy ý hoặc policy OID.
- Duy trì cơ chế CRL/OCSP và ghi nhận sự kiện phát hành, gia hạn, thu hồi.

### 2.4. Sơ đồ phân cấp tham khảo

```text
                    Root CA
              (ngoại tuyến, trust anchor)
                       │
             ┌─────────┴─────────┐
             │                   │
       Policy CA nội bộ     Policy CA thiết bị
             │                   │
       ┌─────┴─────┐             │
       │           │             │
   Issuing CA  Issuing CA    Issuing CA
   TLS Server  TLS Client   Device Identity
       │           │             │
       ▼           ▼             ▼
   Chứng chỉ   Chứng chỉ     Chứng chỉ
   máy chủ     máy khách     thiết bị
```

Đây là một mô hình minh họa, không phải cấu trúc bắt buộc. Với hệ thống nhỏ, Root CA có thể ký trực tiếp một hoặc vài Issuing CA. Với môi trường nhiều miền tin cậy, có thể thêm Policy CA để tách chính sách. Số tầng phải đủ để giới hạn rủi ro nhưng vẫn có thể vận hành, kiểm toán và khôi phục.

## 3. Chọn số tầng CA và giới hạn đường dẫn

Thêm tầng CA giúp phân tách quyền nhưng cũng làm đường dẫn chứng chỉ dài hơn và tăng số thành phần phải quản lý. Cần chọn số tầng dựa trên nhu cầu thực tế.

| Mô hình | Ưu điểm | Chi phí hoặc giới hạn |
|---|---|---|
| Root CA ký trực tiếp Issuing CA | Đơn giản, ít tầng, dễ hiểu | Root phải quản lý nhiều CA phát hành trực tiếp hơn |
| Root → Policy CA → Issuing CA | Phân tách chính sách và miền phát hành | Thêm một cấp khóa, chứng chỉ, giám sát và quy trình thu hồi |
| Root → nhiều Intermediate/Issuing CA theo miền | Cô lập vai trò hoặc môi trường tốt hơn | Nhiều trust path, CRL/OCSP, lịch gia hạn và vận hành |

### 3.1. `pathLenConstraint`

`pathLenConstraint` trong Basic Constraints có thể giới hạn số CA trung gian được phép nằm dưới một CA trong đường dẫn. Thiết kế cần kiểm tra giới hạn này phù hợp với số tầng dự kiến.

Ví dụ, nếu một CA được phép có các Issuing CA phía dưới nhưng không được tạo thêm CA trung gian nữa, giới hạn đường dẫn phải phản ánh đúng cấu trúc đó. Không nên đặt giới hạn rộng hơn nhu cầu vì điều đó làm tăng khả năng phát sinh tầng CA ngoài dự kiến.

### 3.2. Name Constraints và Policy Constraints

Name Constraints có thể giới hạn không gian tên mà CA cấp dưới được phép cấp, chẳng hạn DNS namespace hoặc loại định danh phù hợp. Policy Constraints và Certificate Policies có thể hỗ trợ phân biệt chính sách chứng chỉ giữa các nhánh.

Các ràng buộc này chỉ hữu ích nếu:

- Được cấu hình đúng theo hồ sơ X.509.
- Các bên xác minh hỗ trợ và thực thi theo chuẩn.
- Danh tính trong chứng chỉ được kiểm tra theo đúng loại GeneralName.
- Có kiểm thử chứng minh chứng chỉ ngoài phạm vi bị từ chối.

Không nên dựa vào Name Constraints như biện pháp duy nhất để phân tách miền tin cậy nếu hệ thống xác minh không hỗ trợ đầy đủ. Cần kết hợp trust store, profile phát hành, chính sách RA và kiểm soát cấp quyền.

## 4. Phân chia CA theo vai trò chứng chỉ

Một nguyên tắc thiết kế quan trọng là phân biệt **vai trò chứng chỉ** và **CA có quyền phát hành vai trò đó**. Không phải mọi chứng chỉ được ký bởi cùng một CA đều có thể dùng cho mọi mục đích.

### 4.1. CA phát hành chứng chỉ máy chủ

Chứng chỉ máy chủ thường được dùng để xác thực endpoint TLS với máy khách. Profile nên quy định:

- SAN chứa DNS hoặc IP đúng loại và đúng reference identity.
- EKU phù hợp cho `serverAuth` khi profile sử dụng EKU.
- Key Usage phù hợp với thuật toán và cơ chế TLS được phép.
- Thời hạn đủ ngắn để giảm tác động khi khóa bị lộ nhưng đủ dài cho vận hành gia hạn.
- Subject và SAN chỉ chứa định danh đã được xác minh.
- Không cấp quyền CA cho chứng chỉ cuối.

Issuing CA máy chủ nên chỉ cấp profile máy chủ. Không cho phép yêu cầu tự thêm `clientAuth`, `keyCertSign` hoặc thuộc tính CA nếu không thuộc chính sách.

### 4.2. CA phát hành chứng chỉ máy khách/mTLS

Chứng chỉ máy khách dùng để xác thực workload, dịch vụ, thiết bị hoặc người dùng ở phía client. Profile cần xác định:

- Định danh máy khách theo SAN URI, `otherName` hoặc namespace đã quản trị.
- EKU phù hợp cho `clientAuth` khi được sử dụng.
- Key Usage phù hợp với cơ chế proof of possession.
- Trust anchor được các máy chủ mTLS chấp nhận.
- Thời hạn, quy trình gia hạn và tốc độ thu hồi phù hợp mức rủi ro.
- Quy tắc ánh xạ chứng chỉ sang principal nội bộ.

Không nên mặc định mọi CA được tin cậy cho máy chủ cũng được tin cậy cho máy khách. Máy chủ có thể dùng trust store riêng giới hạn CA được phép phát hành danh tính client.

### 4.3. CA phát hành chứng chỉ người dùng hoặc thiết bị

Nếu PKI phục vụ người dùng hoặc thiết bị, cần xác định cách chứng minh quyền sở hữu danh tính trước khi cấp. Một profile thiết bị có thể cần định danh tài sản, số quản lý hoặc namespace thiết bị; profile người dùng có thể cần định danh nhân sự hoặc tài khoản đã xác minh.

Không nên dùng CN tùy ý làm khóa tài khoản. Cần ánh xạ định danh đã xác minh sang principal ổn định và cấp quyền ở hệ thống quản lý danh tính riêng.

### 4.4. Tránh dùng một CA phát hành cho mọi mục đích

Một CA phát hành chung cho server, client, thiết bị và các mục đích khác có thể làm đơn giản quản trị ban đầu nhưng tăng phạm vi ảnh hưởng nếu khóa CA bị xâm phạm hoặc chính sách phát hành sai. Phân tách CA theo vai trò có thể giúp:

- Giới hạn EKU và Key Usage theo profile.
- Dùng trust store riêng cho từng nhóm bên xác minh.
- Áp dụng thời hạn và quy trình thu hồi khác nhau.
- Phân quyền RA và người vận hành theo nhóm danh tính.
- Thu hồi hoặc thay một nhánh CA mà không ảnh hưởng mọi loại chứng chỉ.

Việc phân tách phải có lý do rủi ro cụ thể; tránh tạo nhiều CA chỉ để phản ánh tên phòng ban nếu không có khác biệt về trust policy hoặc vận hành.

## 5. Thiết kế profile chứng chỉ

Profile là tập quy tắc xác định nội dung và mục đích của một loại chứng chỉ. Profile giúp Issuing CA cấp chứng chỉ nhất quán và ngăn người yêu cầu tự chọn các thuộc tính nhạy cảm.

Một profile cần quy định:

| Thành phần | Nội dung cần xác định |
|---|---|
| Loại chủ thể | Máy chủ, máy khách, người dùng, thiết bị hoặc CA |
| Subject | Thuộc tính được phép, bắt buộc và cách xác minh |
| SAN | Loại GeneralName, namespace và quy tắc duy nhất |
| Basic Constraints | Chứng chỉ cuối hay CA; giới hạn path length |
| Key Usage | Các bit được phép theo vai trò và thuật toán |
| Extended Key Usage | Mục đích sử dụng được phép |
| Certificate Policies | Policy OID và điều kiện áp dụng nếu có |
| Thời hạn | Khoảng hiệu lực tối đa và lịch gia hạn |
| Thu hồi | CRL/OCSP, thời gian cập nhật và chính sách khi không truy cập được |
| Thuật toán | Thuật toán khóa, kích thước và chữ ký được chấp nhận |
| Quy trình cấp | RA, phê duyệt, bằng chứng danh tính và nguồn yêu cầu |

Ví dụ profile khái niệm:

```text
Profile: Internal TLS Server
  Subject: thông tin tổ chức theo quy ước
  SAN: dNSName/IP đã được xác minh
  Basic Constraints: CA = FALSE
  EKU: serverAuth
  Key Usage: phù hợp thuật toán và TLS policy
  Lifetime: theo chính sách máy chủ
  Issuer: Issuing CA dành cho TLS Server
  Revocation: OCSP/CRL theo chính sách nội bộ

Profile: Internal mTLS Client
  Subject: thuộc tính mô tả tối thiểu
  SAN: URI hoặc định danh client theo namespace
  Basic Constraints: CA = FALSE
  EKU: clientAuth
  Key Usage: phù hợp cơ chế xác thực
  Lifetime: theo mức rủi ro workload
  Issuer: Issuing CA dành cho TLS Client
  Revocation: OCSP/CRL theo chính sách nội bộ
```

Các giá trị chỉ là minh họa. Profile thực tế phải căn cứ giao thức, thuật toán, chuẩn áp dụng và năng lực của các bên xác minh. Không sao chép cấu hình mẫu mà không kiểm tra tương thích và yêu cầu bảo mật.

## 6. Phân tách trách nhiệm CA, RA và người vận hành

PKI cần phân chia nhiệm vụ để một cá nhân hoặc một tài khoản bị xâm phạm không thể tự xác minh danh tính, phê duyệt, phát hành và thay đổi cấu hình CA mà không có kiểm soát.

Các vai trò thường gặp:

| Vai trò | Trách nhiệm |
|---|---|
| Policy owner | Phê duyệt Certificate Policy (CP), phạm vi tin cậy và mức bảo đảm |
| Certification Authority operator | Vận hành dịch vụ CA, quản lý yêu cầu ký và phát hành theo profile |
| Registration Authority (RA) | Xác minh danh tính, quyền yêu cầu và thuộc tính trước khi cấp |
| Security approver | Phê duyệt thao tác nhạy cảm như tạo CA, thay profile hoặc thu hồi khẩn cấp |
| HSM/security custodian | Quản lý thiết bị, phân quyền và nghi thức truy cập khóa |
| Auditor | Rà soát log, bằng chứng phê duyệt và tuân thủ chính sách |
| Service owner | Chịu trách nhiệm danh tính dịch vụ, yêu cầu gia hạn và thu hồi |

Không nhất thiết phải có một người riêng cho mỗi vai trò trong tổ chức nhỏ, nhưng các thao tác nhạy cảm nên có separation of duties và kiểm soát kép. Người yêu cầu chứng chỉ không nên tự phê duyệt danh tính hoặc tự cấp quyền CA cho chứng chỉ của mình.

## 7. Bảo vệ khóa riêng của CA

Khóa CA là tài sản trọng yếu. Nếu khóa Root CA hoặc Issuing CA bị lộ, kẻ tấn công có thể phát hành chứng chỉ giả trong phạm vi mà các bên tin cậy chấp nhận.

### 7.1. Sử dụng HSM hoặc cơ chế bảo vệ tương đương

HSM có thể bảo vệ khóa riêng và thực hiện thao tác ký mà không xuất khóa ra ngoài thiết bị. Khi chọn giải pháp bảo vệ khóa, cần đánh giá:

- Mức bảo đảm và chứng nhận phù hợp yêu cầu tổ chức.
- Khả năng phân quyền theo vai trò và xác thực nhiều người.
- Cơ chế sao lưu, phục hồi và thay thế thiết bị.
- Khả năng ghi log và kiểm toán thao tác.
- Quy trình xoay vòng, hủy và xử lý khi thiết bị bị xâm phạm.
- Tính sẵn sàng và khả năng khôi phục sau thảm họa.

### 7.2. Nghi thức tạo khóa và sử dụng Root CA

Tạo khóa Root CA cần một nghi thức được phê duyệt và ghi nhận. Có thể yêu cầu nhiều người giữ các phần thông tin kiểm soát hoặc cùng phê duyệt thao tác. Quy trình cần xác định ai tham gia, thiết bị nào được dùng, dữ liệu nào được tạo và cách kiểm tra kết quả.

Root CA nên được tắt hoặc cách ly mạng khi không sử dụng. Khi cần ký chứng chỉ CA trung gian, cần xác minh yêu cầu, fingerprint khóa công khai, Subject, Basic Constraints, path length, policy và thời hạn trước khi ký.

### 7.3. Sao lưu và phục hồi

Sao lưu khóa CA phải được mã hóa, kiểm soát quyền, phân tách địa điểm và kiểm tra khả năng phục hồi. Một bản sao lưu chưa từng được thử phục hồi không phải bằng chứng rằng hệ thống có thể khôi phục.

Kế hoạch cần bao gồm:

- Sao lưu khóa theo cơ chế được HSM hoặc nhà cung cấp hỗ trợ.
- Bảo vệ vật lý và logic của vật mang bản sao lưu.
- Phân tách người tạo, người giữ và người phê duyệt phục hồi.
- Kiểm tra phục hồi định kỳ trong môi trường kiểm soát.
- Kế hoạch thay thế thiết bị và xử lý mất quyền truy cập.
- Quy trình hủy khóa khi CA kết thúc vòng đời.

Không xuất hoặc lưu khóa riêng CA ở dạng không được bảo vệ chỉ để thuận tiện triển khai. Khóa riêng của CA không được gửi cho RA, người yêu cầu chứng chỉ hoặc dịch vụ sử dụng chứng chỉ.

## 8. Bảo vệ khóa riêng của chủ thể

PKI không chỉ bảo vệ khóa CA. Khóa riêng của máy chủ, máy khách, người dùng và thiết bị cũng phải được bảo vệ theo mức rủi ro.

Nguyên tắc:

- Khóa riêng nên được tạo trong môi trường do chủ thể hoặc hệ thống quản lý kiểm soát.
- Ưu tiên tạo khóa tại thiết bị hoặc HSM khi cần bảo đảm khóa không rời khỏi môi trường bảo vệ.
- CSR chỉ chứa khóa công khai và thông tin yêu cầu; không gửi khóa riêng cho CA.
- Hạn chế quyền đọc, sao chép và sử dụng khóa riêng.
- Có quy trình thay khóa khi nghi ngờ bị lộ, thiết bị mất hoặc chủ thể không còn được phép.
- Không dùng chung một khóa riêng cho nhiều chủ thể không liên quan.

Một chứng chỉ có thể được sao chép công khai; quyền kiểm soát khóa riêng mới là yếu tố cần bảo vệ. Nếu nhiều dịch vụ cùng dùng một khóa, việc xác định nguồn gây sự cố và thu hồi riêng lẻ sẽ khó hơn.

## 9. Quy trình đăng ký và phát hành chứng chỉ

Một quy trình cấp chứng chỉ nội bộ nên tách bước yêu cầu, xác minh, phê duyệt và ký phát hành.

```text
Chủ thể / Service Owner
        │
        │ Tạo khóa và gửi CSR
        ▼
Registration Authority
        │
        │ Xác minh danh tính và quyền yêu cầu
        ▼
Policy / Approval
        │
        │ Chọn profile đã phê duyệt
        ▼
Issuing CA
        │
        │ Kiểm tra yêu cầu và ký chứng chỉ
        ▼
Phân phối chứng chỉ + chuỗi cần thiết
        │
        ▼
Chủ thể cài đặt và kiểm tra
```

### 9.1. Xác minh yêu cầu

RA cần xác minh chủ thể có quyền yêu cầu định danh được ghi trong chứng chỉ. Với tên DNS, cần xác minh quyền kiểm soát namespace hoặc quyền được chủ sở hữu tên ủy quyền. Với dịch vụ nội bộ, cần xác minh quan hệ giữa workload, môi trường và principal. Với thiết bị, cần xác minh thiết bị thuộc danh mục và quy trình đăng ký hợp lệ.

### 9.2. Kiểm soát CSR

CSR có thể chứa Subject và public key, nhưng không được tin mọi thuộc tính do người gửi cung cấp. Issuing CA cần áp dụng profile, lọc hoặc thay thế thuộc tính theo kết quả xác minh của RA. Không cho phép CSR tự yêu cầu:

- `CA = TRUE` hoặc `keyCertSign` nếu chủ thể không phải CA được phê duyệt.
- EKU rộng hơn vai trò được phép.
- SAN ngoài namespace hoặc tài nguyên mà chủ thể kiểm soát.
- Policy OID hoặc Name Constraints ngoài profile.
- Thời hạn dài hơn giới hạn phát hành.

### 9.3. Kiểm tra trước khi phát hành

Trước khi ký, CA hoặc quy trình kiểm soát cần xác nhận:

- Yêu cầu được gửi bởi nguồn hợp lệ.
- Danh tính đã được xác minh và phê duyệt.
- Public key và thuật toán đáp ứng chính sách.
- Profile được chọn đúng vai trò.
- SAN, KU, EKU, Basic Constraints và thời hạn nằm trong giới hạn.
- Không có thuộc tính tùy ý làm mở rộng quyền phát hành.
- Thao tác được ghi log và liên kết với người phê duyệt.

## 10. Thiết kế trust store cho các bên xác minh

Trust store xác định những trust anchor mà một thành phần chấp nhận. Không phải mọi thành phần đều cần tin cậy toàn bộ Root CA của tổ chức.

Ví dụ:

| Thành phần | CA có thể được tin cậy |
|---|---|
| Máy khách xác minh máy chủ nội bộ | Root/nhánh CA phát hành chứng chỉ máy chủ |
| Máy chủ xác minh client mTLS | Root/nhánh CA phát hành chứng chỉ máy khách được phép |
| Hệ thống quản lý thiết bị | CA phát hành danh tính thiết bị |
| Hệ thống quản trị | CA và profile dành riêng cho quản trị viên |

Phân tách trust store theo vai trò giúp giảm rủi ro khi một CA được tin cậy ở miền khác bị xâm phạm. Nếu dùng chung Root CA, vẫn có thể giới hạn trust anchor hoặc policy theo ứng dụng và profile, nhưng cần xác minh thư viện có thực thi đúng các ràng buộc đó.

Không nên cài mọi intermediate như trust anchor độc lập nếu mục tiêu là buộc đường dẫn phải đi qua Root CA và chính sách cấp trên. Trust anchor là quyết định cấu hình tin cậy; một intermediate được cài như trust anchor có thể thay đổi phạm vi xác minh.

## 11. Thu hồi chứng chỉ và phân phối trạng thái

PKI phải có cách vô hiệu hóa chứng chỉ trước khi hết hạn. Hai cơ chế phổ biến là CRL và OCSP.

### 11.1. CRL

CA phát hành CRL có chữ ký, liệt kê các serial đã bị thu hồi. Thiết kế cần xác định:

- Điểm phân phối CRL (CDP) và khả năng truy cập từ các bên xác minh.
- Chu kỳ phát hành và thời gian `nextUpdate`.
- Kích thước CRL và cách phân phối tới môi trường nhiều vùng.
- Hỗ trợ delta CRL hoặc indirect CRL nếu cần.
- Cách cache và xử lý khi CRL hết hạn hoặc không tải được.

### 11.2. OCSP

OCSP cho phép bên xác minh truy vấn trạng thái chứng chỉ. Cần xác định responder, khả năng sẵn sàng, xác minh chữ ký phản hồi, CertID, `thisUpdate`/`nextUpdate` và cách xử lý `good`, `revoked`, `unknown`.

### 11.3. Chính sách khi nguồn trạng thái không khả dụng

Không thể truy cập OCSP/CRL không đồng nghĩa chứng chỉ tốt. PKI cần quy định fail-closed hoặc ngoại lệ fail-open có giới hạn cho trường hợp nguồn trạng thái không khả dụng. Kết quả `revoked` phải được xử lý như trạng thái thu hồi, không được coi là lỗi mạng có thể bỏ qua.

Khi thu hồi khẩn cấp, cần xem xét cả kết nối đang mở, session ticket, cache trạng thái và assertion nội bộ. Việc phát hành CRL mới không tự động đóng mọi phiên TLS đã thiết lập.

## 12. Quản lý vòng đời CA và chứng chỉ

### 12.1. Vòng đời CA

CA có vòng đời riêng, khác với chứng chỉ cuối:

1. Phê duyệt chính sách, phạm vi và trách nhiệm.
2. Tạo khóa trong nghi thức kiểm soát.
3. Tạo và ký chứng chỉ CA.
4. Phân phối trust anchor hoặc chứng chỉ CA cấp dưới theo kế hoạch.
5. Vận hành phát hành, thu hồi, giám sát và kiểm toán.
6. Gia hạn hoặc thay khóa CA trước khi hết hạn theo kế hoạch.
7. Thu hồi CA cấp dưới khi bị xâm phạm hoặc không còn được phép.
8. Kết thúc vòng đời, lưu hồ sơ và hủy khóa theo quy trình.

### 12.2. Vòng đời chứng chỉ cuối

Chứng chỉ máy chủ, máy khách, người dùng hoặc thiết bị cần có quy trình:

- Yêu cầu và xác minh danh tính.
- Tạo khóa và phát hành theo profile.
- Phân phối chứng chỉ và intermediate cần thiết.
- Cài đặt, kiểm tra và đưa vào sử dụng.
- Theo dõi thời hạn và gia hạn.
- Thay khóa khi cần.
- Thu hồi khi mất thiết bị, lộ khóa, thay đổi danh tính hoặc kết thúc quyền.
- Xóa khóa cũ và cập nhật ánh xạ principal.

### 12.3. Kế hoạch rollover

Thay CA hoặc khóa CA cần có kế hoạch tương thích:

- Tạo CA mới và chứng chỉ CA mới theo nghi thức được phê duyệt.
- Phân phối trust anchor mới tới các bên xác minh trước khi chuyển phát hành.
- Có giai đoạn chuyển tiếp nếu chính sách cho phép, nhưng không kéo dài chấp nhận CA cũ ngoài nhu cầu.
- Chuyển các Issuing CA và profile theo thứ tự có kiểm soát.
- Theo dõi đường dẫn được chọn và kết quả xác minh trên tất cả vùng.
- Thu hồi hoặc ngừng tin cậy CA cũ theo kế hoạch.
- Xử lý phiên, ticket và cache cũ nếu cần áp dụng thay đổi ngay.

Cross-signing có thể hỗ trợ chuyển đổi giữa các miền tin cậy, nhưng làm đường dẫn phức tạp hơn. Cần kiểm thử path building, trust anchor được chọn và chính sách từng bên xác minh trước khi triển khai.

## 13. Giám sát và kiểm toán PKI

Một PKI vận hành tốt cần phát hiện sớm hoạt động bất thường và cung cấp bằng chứng cho điều tra.

Những sự kiện nên theo dõi:

- Tạo, thay đổi, thu hồi và kết thúc CA.
- Tạo khóa, ký chứng chỉ CA, thay đổi profile và cấu hình phát hành.
- Yêu cầu cấp chứng chỉ, kết quả xác minh RA, phê duyệt và từ chối.
- Số lượng chứng chỉ được cấp theo profile, issuer và principal.
- Chứng chỉ sắp hết hạn, gia hạn thất bại và chứng chỉ không còn được sử dụng.
- CRL/OCSP phát hành, lỗi cập nhật, trạng thái unknown và độ trễ phân phối.
- Thay đổi trust store và kết quả xác minh giữa các nút.
- Thao tác HSM, truy cập khóa, lỗi xác thực quản trị và phục hồi.
- Phát hành bất thường, SAN ngoài namespace hoặc số lượng chứng chỉ tăng đột biến.

Log cần được bảo vệ khỏi sửa đổi và truy cập trái phép. Không ghi khóa riêng, bí mật HSM hoặc dữ liệu xác thực có thể tái sử dụng. Khi cần tham chiếu chứng chỉ, fingerprint, issuer và serial thường hữu ích hơn việc sao chép toàn bộ nội dung chứng chỉ vào mọi log.

## 14. Threat model cho PKI nội bộ

Thiết kế cần xem xét các tình huống đe dọa chính:

| Mối đe dọa | Tác động | Biện pháp kiểm soát |
|---|---|---|
| Khóa Root CA bị lộ | Kẻ tấn công có thể tạo CA cấp dưới giả trong miền tin cậy | Offline root, HSM, kiểm soát kép, phân tách vật lý và kiểm toán |
| Khóa Issuing CA bị lộ | Phát hành chứng chỉ giả trong phạm vi CA đó | HSM, giới hạn profile, giám sát phát hành, thu hồi CA và xử lý chứng chỉ phía dưới |
| RA xác minh sai danh tính | Chứng chỉ được cấp cho chủ thể không có quyền | Bằng chứng xác minh, phê duyệt độc lập, audit và giới hạn quyền RA |
| CSR chứa thuộc tính độc hại | Cấp EKU/SAN/CA flag vượt quyền | CA áp profile, lọc thuộc tính và từ chối extension không được phép |
| Trust store bị thay đổi | Hệ thống tin CA không được phê duyệt | Quản lý cấu hình, phê duyệt thay đổi và kiểm tra integrity |
| OCSP/CRL không cập nhật | Chứng chỉ bị thu hồi vẫn có thể được chấp nhận | Giám sát freshness, HA, cache policy và xử lý sự cố |
| Khóa chủ thể bị lộ | Kẻ tấn công mạo danh principal | Bảo vệ khóa, thu hồi nhanh, thay khóa và kiểm tra phiên/ticket |
| Phát hành sai profile | Chứng chỉ dùng sai vai trò hoặc quyền | Profile riêng, kiểm thử policy và review định kỳ |
| Sao lưu CA không phục hồi được | PKI mất khả năng phát hành hoặc thu hồi | Thử phục hồi, phân tách backup và kế hoạch DR |

Threat model cần xác định tài sản, đối thủ, đường tấn công, tác động và chủ sở hữu kiểm soát. Bảng trên là điểm khởi đầu; mỗi tổ chức cần bổ sung rủi ro từ kiến trúc, quy trình và yêu cầu riêng.

## 15. Ví dụ thiết kế PKI nội bộ

Giả sử một tổ chức cần xác thực máy chủ nội bộ, mTLS giữa các dịch vụ và danh tính thiết bị quản lý. Một thiết kế có thể như sau:

### 15.1. Cấu trúc CA

```text
Root CA (offline)
   │
   ├── Internal Policy CA
   │      ├── Issuing CA: TLS Server
   │      └── Issuing CA: TLS Client / Workload
   │
   └── Device Policy CA
          └── Issuing CA: Managed Device
```

Root CA chỉ ký CA cấp dưới. Internal Policy CA phân tách chứng chỉ máy chủ và máy khách. Device Policy CA quản lý danh tính thiết bị theo một miền tin cậy riêng. Tổ chức có thể chọn cấu trúc ít tầng hơn nếu không cần Policy CA riêng, nhưng vẫn phải phân biệt profile và quyền phát hành.

### 15.2. Trust policy

- Máy khách nội bộ chỉ tin nhánh TLS Server cho xác thực máy chủ nội bộ.
- Dịch vụ yêu cầu mTLS chỉ tin nhánh TLS Client/Workload cho danh tính máy khách.
- Hệ thống quản lý thiết bị chỉ tin nhánh Device CA.
- Không tự động tin mọi chứng chỉ được ký bởi bất kỳ CA nào thuộc cùng Root nếu profile và vai trò không phù hợp.

### 15.3. Quy trình phát hành

1. Service owner đăng ký dịch vụ và định danh mong muốn.
2. RA xác minh quyền sở hữu namespace hoặc workload.
3. Chủ thể tạo khóa và gửi CSR.
4. Issuing CA áp profile theo vai trò, kiểm tra SAN/KU/EKU và ký.
5. Chứng chỉ cùng intermediate cần thiết được phân phối.
6. Dịch vụ kiểm tra chứng chỉ, khóa và đường dẫn trước khi triển khai.
7. Hệ thống giám sát thời hạn và trạng thái thu hồi.

### 15.4. Xử lý sự cố khóa máy khách bị lộ

1. Xác định chứng chỉ, issuer, serial, principal và phạm vi dịch vụ liên quan.
2. Thu hồi chứng chỉ theo quy trình khẩn cấp.
3. Cập nhật CRL/OCSP và xác nhận các bên xác minh nhận trạng thái mới.
4. Vô hiệu hóa session ticket, cache hoặc kết nối cũ theo mức độ rủi ro.
5. Tạo khóa mới trong môi trường an toàn và yêu cầu cấp chứng chỉ mới.
6. Kiểm tra ánh xạ principal và quyền trước khi cho phép kết nối trở lại.
7. Điều tra việc sử dụng khóa và lưu hồ sơ sự cố.

## 16. Các quyết định thiết kế cần ghi thành tài liệu

Một thiết kế PKI nên có tối thiểu các tài liệu và quyết định sau:

- **Certificate Policy (CP):** mục tiêu, đối tượng, mức bảo đảm, trách nhiệm và điều kiện sử dụng chứng chỉ.
- **Certification Practice Statement (CPS):** cách CA thực hiện xác minh, phát hành, bảo vệ khóa, thu hồi và kiểm toán.
- **Sơ đồ phân cấp CA:** Root, Intermediate, Issuing CA, phạm vi và path length.
- **Danh mục profile:** Subject/SAN, KU/EKU, Basic Constraints, policy OID, thuật toán và thời hạn.
- **Ma trận trust store:** bên xác minh nào tin CA nào và cho vai trò gì.
- **Quy trình RA:** bằng chứng danh tính, phê duyệt và xử lý ngoại lệ.
- **Quy trình vận hành khóa:** tạo, bảo vệ, sao lưu, phục hồi, rollover và hủy.
- **Quy trình thu hồi:** OCSP, CRL, thời hạn cập nhật, cache và fail policy.
- **Kế hoạch giám sát và kiểm toán:** sự kiện, cảnh báo, người chịu trách nhiệm và lưu giữ.
- **Kế hoạch ứng phó sự cố và DR:** xử lý khóa bị lộ, CA bị xâm phạm, mất thiết bị hoặc mất dịch vụ trạng thái.

Các tài liệu phải nhất quán. Ví dụ, CP có thể quy định chứng chỉ máy khách có thời hạn tối đa; profile và cấu hình Issuing CA phải thực thi đúng giới hạn đó. CPS cần mô tả cách chứng minh RA đã xác minh danh tính trước khi phát hành.

## 17. Ma trận kiểm thử thiết kế PKI

Kiểm thử không chỉ chứng minh chứng chỉ hợp lệ được chấp nhận. Cần chứng minh chứng chỉ sai vai trò, sai miền hoặc được phát hành ngoài chính sách sẽ bị từ chối.

| Trường hợp | Kết quả mong đợi |
|---|---|
| Chứng chỉ máy chủ được cấp bởi Issuing CA TLS Server, đúng SAN và profile | Chấp nhận nếu mọi kiểm tra khác đạt |
| Chứng chỉ máy khách được cấp bởi Issuing CA TLS Client và đúng định danh | Chấp nhận trong miền mTLS được phép |
| Chứng chỉ máy khách được cấp bởi CA chỉ dành cho máy chủ | Từ chối theo trust policy hoặc purpose policy |
| Chứng chỉ cuối có `CA = TRUE` hoặc quyền ký CA ngoài chính sách | Không phát hành hoặc từ chối theo policy |
| CSR yêu cầu SAN ngoài namespace | RA/CA từ chối hoặc chỉ cấp thuộc tính đã được xác minh |
| CSR yêu cầu EKU hoặc Key Usage vượt profile | CA loại bỏ hoặc từ chối thuộc tính không được phép |
| Intermediate vượt `pathLenConstraint` | Đường dẫn bị từ chối |
| CA cấp dưới phát hành tên ngoài Name Constraints | Bên xác minh hỗ trợ constraint phải từ chối |
| Issuing CA bị thu hồi | Chứng chỉ phía dưới không còn được chấp nhận theo chính sách đường dẫn |
| Chứng chỉ cuối bị thu hồi | OCSP/CRL phản ánh trạng thái và bên xác minh từ chối theo policy |
| OCSP/CRL không khả dụng | Áp dụng fail policy đã phê duyệt; không coi lỗi mạng là `good` |
| Root CA ngoại tuyến nhưng cần ký intermediate | Chỉ thực hiện qua nghi thức kiểm soát và có bằng chứng phê duyệt |
| Khóa CA cần phục hồi | Quy trình backup/restore hoạt động và được kiểm toán |
| Trust store thiếu Root CA mới trong rollover | Kết nối bị từ chối có kiểm soát cho tới khi trust được phân phối |
| Các nút có trust store khác nhau | Phát hiện khác biệt và đồng bộ theo quy trình thay đổi |
| Khóa chủ thể bị lộ | Có thể thu hồi, thay khóa và xử lý phiên cũ theo mục tiêu thời gian |

## 18. Checklist đánh giá thiết kế

Trước khi đưa PKI nội bộ vào vận hành, hãy rà soát:

- Mục đích, chủ thể và miền tin cậy đã được xác định rõ.
- Cấu trúc Root/Intermediate/Issuing CA phù hợp mức rủi ro và khả năng vận hành.
- Root CA được bảo vệ, hạn chế hoạt động và có nghi thức kiểm soát.
- Mỗi CA trung gian có phạm vi, Basic Constraints, path length và quyền phù hợp.
- Issuing CA chỉ phát hành profile được phê duyệt.
- Vai trò server, client, user và device được phân biệt theo trust policy và profile.
- Subject/SAN được xác minh và có namespace rõ ràng.
- KU, EKU, Basic Constraints, policy OID và thời hạn phù hợp từng vai trò.
- CSR không thể tự mở rộng quyền hoặc đưa thuộc tính không được xác minh vào chứng chỉ.
- RA, CA operator, approver, HSM custodian và auditor có trách nhiệm rõ ràng.
- Khóa CA và khóa chủ thể được bảo vệ, sao lưu và phục hồi có kiểm soát.
- Trust store được giới hạn theo vai trò và miền xác thực.
- CRL/OCSP có nguồn, độ sẵn sàng, độ mới và chính sách lỗi rõ ràng.
- Gia hạn, thay khóa, rollover, thu hồi và hủy khóa có quy trình.
- Giám sát bao phủ phát hành, thu hồi, HSM, trust store và bất thường.
- Có threat model, kế hoạch ứng phó sự cố và khôi phục sau thảm họa.
- Ma trận kiểm thử bao gồm cả đường chấp nhận và từ chối.

## 19. Nguyên tắc cần ghi nhớ

PKI nội bộ cần được thiết kế như một hệ thống quản trị danh tính mật mã trong suốt vòng đời. Root CA tạo điểm neo tin cậy và nên được bảo vệ nghiêm ngặt; Intermediate CA phân tách chính sách và phạm vi; Issuing CA phát hành chứng chỉ cuối theo profile cụ thể. Phân cấp chỉ có giá trị khi mỗi cấp được giới hạn bằng Basic Constraints, path length, chính sách phát hành và trust store phù hợp.

Các vai trò chứng chỉ như máy chủ, máy khách, người dùng và thiết bị cần được phân biệt bằng định danh đã xác minh, KU/EKU, thời hạn và quy trình cấp phát. Khóa CA phải được bảo vệ, quyền RA/CA phải được phân tách, và CRL/OCSP phải hỗ trợ thu hồi đúng hạn. Cuối cùng, một PKI đáng tin cậy cần có tài liệu CP/CPS, giám sát, kiểm toán, kế hoạch rollover, ứng phó sự cố và kiểm thử chứng minh cả trường hợp hợp lệ lẫn trường hợp phải bị từ chối.

## Tài liệu chuẩn tham khảo

- RFC 5280 — Internet X.509 Public Key Infrastructure Certificate and Certificate Revocation List (CRL) Profile.
- RFC 3647 — Internet X.509 Public Key Infrastructure Certificate Policy and Certification Practices Framework.
- RFC 6960 — X.509 Internet Public Key Infrastructure Online Certificate Status Protocol (OCSP).
- NIST SP 800-57 Part 1 — Recommendation for Key Management: General.
- NIST SP 800-53 — Security and Privacy Controls for Information Systems and Organizations.
