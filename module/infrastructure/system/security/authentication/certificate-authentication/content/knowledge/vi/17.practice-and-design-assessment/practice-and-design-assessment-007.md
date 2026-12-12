# Đánh giá thiết kế theo mô hình đe dọa và yêu cầu vận hành

Một thiết kế xác thực bằng chứng chỉ số có thể đúng về mặt mật mã nhưng vẫn không an toàn khi triển khai. Hệ thống có thể xác minh chữ ký chứng chỉ nhưng tin sai CA; xác thực được client nhưng ánh xạ nhầm principal; thu hồi chứng chỉ nhưng phiên cũ vẫn còn quyền; hoặc triển khai mTLS nhưng một đường truy cập khác bỏ qua kiểm tra. Vì vậy, đánh giá thiết kế cần xem xét đồng thời mô hình đe dọa, ranh giới tin cậy, yêu cầu nghiệp vụ và khả năng vận hành trong toàn bộ vòng đời.

Mô hình đe dọa giúp xác định tài sản cần bảo vệ, chủ thể có thể tấn công, đường đi của dữ liệu và cách các kiểm soát có thể thất bại. Yêu cầu vận hành biến các kiểm soát thành quy trình có người chịu trách nhiệm, thời hạn, giám sát và phương án khôi phục. Một thiết kế chỉ được xem là đủ khi có thể giải thích vì sao mỗi rủi ro quan trọng được xử lý và chứng minh hệ thống duy trì được trạng thái an toàn trong điều kiện bình thường lẫn sự cố.

Bài học này hướng dẫn đánh giá thiết kế xác thực bằng chứng chỉ số ở mức bảo mật hệ thống chung, độc lập với ngôn ngữ lập trình và nền tảng triển khai.

## Mục tiêu

Sau bài học, người học có thể:

- Xác định tài sản, chủ thể, ranh giới tin cậy và luồng dữ liệu trong hệ thống xác thực chứng chỉ.
- Xây dựng mô hình đe dọa cho cấp phát, lưu trữ khóa, bắt tay, ánh xạ danh tính, phân quyền và thu hồi.
- Đánh giá các kịch bản tấn công đối với CA, chứng chỉ, khóa riêng, proxy, trust store và trạng thái thu hồi.
- Chuyển yêu cầu bảo mật và vận hành thành tiêu chí thiết kế có thể kiểm chứng.
- Đánh giá khả năng sẵn sàng, mở rộng, phục hồi, tương thích và quản trị vòng đời.
- Lập risk register, xác định kiểm soát, chủ sở hữu và bằng chứng chấp nhận rủi ro.
- Thực hiện một buổi design review có cấu trúc và đưa ra quyết định dựa trên bằng chứng.

## 1. Vì sao cần kết hợp mô hình đe dọa với yêu cầu vận hành?

Mô hình đe dọa trả lời câu hỏi: điều gì có thể bị tấn công, ai có thể tấn công, đường tấn công nào tồn tại và kiểm soát nào ngăn chặn hoặc phát hiện được chúng?

Yêu cầu vận hành trả lời câu hỏi: ai triển khai và duy trì kiểm soát, hệ thống xử lý sự cố ra sao, trạng thái nào được giám sát, thay đổi được phê duyệt thế nào và dịch vụ phục hồi trong bao lâu?

Hai góc nhìn bổ sung cho nhau:

| Góc nhìn | Câu hỏi trọng tâm | Ví dụ trong xác thực chứng chỉ |
|---|---|---|
| Mô hình đe dọa | Kẻ tấn công có thể làm gì? | Giả mạo client, dùng chứng chỉ từ CA ngoài phạm vi, đánh cắp khóa |
| Thiết kế kiểm soát | Điều gì ngăn hoặc phát hiện hành vi đó? | Xác minh chain, giới hạn CA, bảo vệ khóa, ánh xạ danh tính |
| Vận hành | Kiểm soát được duy trì thế nào? | Gia hạn, thu hồi, cập nhật trust store, giám sát responder |
| Khả năng phục hồi | Điều gì xảy ra khi kiểm soát hoặc phụ thuộc bị lỗi? | CA ngừng hoạt động, OCSP lỗi, khóa CA bị xâm phạm |
| Bằng chứng | Làm sao biết thiết kế thực sự đáp ứng? | Kết quả kiểm thử, log, cấu hình, diễn tập và xác nhận chủ sở hữu |

Ví dụ, yêu cầu “dùng mTLS” chưa đủ để kết luận thiết kế an toàn. Cần biết CA nào được chấp nhận, client được cấp chứng chỉ bằng quy trình nào, khóa riêng được bảo vệ ra sao, danh tính được ánh xạ thế nào, backend có thể bị gọi trực tiếp không và khi chứng chỉ bị thu hồi thì phiên đang hoạt động được xử lý ra sao.

## 2. Xác định phạm vi và bối cảnh thiết kế

Trước khi phân tích mối đe dọa, cần thống nhất phạm vi. Nếu phạm vi không rõ, nhóm đánh giá có thể bỏ sót thành phần phụ thuộc hoặc xem xét quá rộng mà không đưa ra quyết định hữu ích.

### Xác định mục đích nghiệp vụ

Ghi rõ:

- Hệ thống cần xác thực người dùng, thiết bị, dịch vụ hay tổ chức nào.
- Xác thực một chiều hay hai chiều được yêu cầu.
- Tài nguyên và hành động nào cần bảo vệ.
- Mức nhạy cảm và tác động nếu danh tính bị giả mạo.
- Nhóm người dùng, thiết bị và đối tác được phép.
- Các yêu cầu pháp lý, hợp đồng hoặc chính sách nội bộ liên quan.

Không bắt đầu bằng việc chọn một công nghệ hoặc một trường trong chứng chỉ. Bắt đầu từ quyết định bảo mật mà hệ thống phải hỗ trợ.

### Xác định phạm vi kỹ thuật

Liệt kê các thành phần nằm trong và ngoài phạm vi:

- CA gốc, CA trung gian, issuing CA và Registration Authority (RA).
- Hệ thống yêu cầu, phê duyệt, cấp phát và quản lý chứng chỉ.
- Kho khóa, thiết bị bảo vệ khóa và cơ chế sao lưu.
- Client, thiết bị, dịch vụ và ứng dụng sử dụng chứng chỉ.
- Proxy, gateway, bộ cân bằng tải và điểm kết thúc TLS.
- Trust store, kho danh tính và kho chứng chỉ riêng của ứng dụng.
- CRL, OCSP responder và cơ chế phân phối trạng thái.
- Dịch vụ ánh xạ danh tính, quản lý quyền và nguồn dữ liệu chủ thể.
- Hệ thống log, giám sát, cảnh báo và ứng phó sự cố.

### Xác định giả định và phụ thuộc

Mỗi giả định cần có chủ sở hữu và cách xác minh. Ví dụ:

- “Mọi backend chỉ nhận lưu lượng từ proxy” cần được chứng minh bằng cấu hình mạng và kiểm thử đường truy cập trực tiếp.
- “CA chỉ cấp chứng chỉ cho nhân viên hiện tại” cần được chứng minh bằng quy trình RA và nguồn dữ liệu nhân sự.
- “Khóa riêng không thể xuất” cần được xác nhận từ cấu hình thiết bị và quyền quản trị.
- “Client kiểm tra thu hồi” cần xác định cơ chế, thời hạn cache và hành vi khi responder không sẵn sàng.

Một giả định không được kiểm chứng phải được ghi nhận như rủi ro hoặc điều kiện tiên quyết, không được xem là kiểm soát đã tồn tại.

## 3. Lập sơ đồ tài sản, chủ thể và luồng dữ liệu

### Tài sản cần bảo vệ

Trong một hệ thống chứng chỉ, tài sản không chỉ là chứng chỉ:

| Tài sản | Giá trị cần bảo vệ | Hậu quả nếu bị xâm phạm |
|---|---|---|
| Khóa riêng CA | Tính xác thực của chứng chỉ phát hành | Có thể tạo chứng chỉ giả trong phạm vi CA |
| Khóa riêng client/service | Danh tính mật mã của chủ thể | Kẻ khác có thể mạo danh chủ thể |
| Hồ sơ cấp phát và dữ liệu RA | Tính đúng đắn của danh tính và thuộc tính | Cấp chứng chỉ cho sai chủ thể hoặc sai quyền |
| Trust store | Cơ sở quyết định issuer nào được tin | Chấp nhận CA ngoài phạm vi hoặc từ chối CA hợp lệ |
| Bảng ánh xạ principal | Liên kết chứng chỉ với danh tính nghiệp vụ | Chứng chỉ hợp lệ bị gắn nhầm tài khoản |
| Chính sách phân quyền | Quyết định hành động được phép | Truy cập vượt quyền |
| Trạng thái thu hồi | Khả năng ngừng tin chứng chỉ | Chứng chỉ bị thu hồi tiếp tục được chấp nhận |
| Session ticket và token | Quyền tiếp tục truy cập | Danh tính đã bị thu hồi vẫn có phiên hoạt động |
| Nhật ký và bằng chứng | Khả năng phát hiện, điều tra và kiểm toán | Không xác định được phạm vi hoặc nguyên nhân sự cố |

### Chủ thể và vai trò

Liệt kê chủ thể hợp lệ và chủ thể có thể gây hại:

- Người dùng hợp lệ, quản trị viên, nhân viên vận hành PKI.
- Thiết bị được quản lý và thiết bị không được quản lý.
- Dịch vụ nội bộ, dịch vụ đối tác và client công khai.
- CA, RA, OCSP responder và các nhà cung cấp tin cậy.
- Kẻ tấn công bên ngoài, người nội bộ lạm dụng quyền và phần mềm độc hại.
- Thành phần trung gian có thể bị cấu hình sai hoặc bị chiếm quyền.

Không nên chỉ mô hình hóa kẻ tấn công bên ngoài. Sai sót quản trị, tài khoản dịch vụ quá quyền, quy trình phê duyệt yếu và lỗi đồng bộ cũng có thể tạo ra cùng hậu quả bảo mật.

### Sơ đồ luồng xác thực

~~~text
Chủ thể / Thiết bị
       |
       | yêu cầu cấp chứng chỉ
       v
RA: xác minh danh tính và phê duyệt
       |
       v
CA: ký chứng chỉ
       |
       v
Kho chứng chỉ và khóa riêng được bảo vệ
       |
       | TLS / mTLS
       v
Proxy hoặc dịch vụ xác minh
       |
       +--> Trust store / chain validation
       |
       +--> CRL / OCSP
       |
       +--> Identity mapping
       |
       v
Chính sách phân quyền
       |
       v
Tài nguyên được bảo vệ

Log, giám sát và ứng phó bao phủ toàn bộ luồng
~~~

Sơ đồ cần thể hiện dữ liệu nào đi qua ranh giới nào, thành phần nào có quyền ký, thành phần nào có quyền thay đổi trust và thành phần nào đưa ra quyết định cuối cùng.

## 4. Xác định ranh giới tin cậy

Ranh giới tin cậy là nơi dữ liệu hoặc quyền chuyển từ một miền kiểm soát sang miền khác. Đây là vị trí cần đặt kiểm tra, xác thực và giám sát.

Các ranh giới thường gặp:

1. Người yêu cầu chứng chỉ tới RA.
2. RA tới CA hoặc dịch vụ ký.
3. Kho khóa tới ứng dụng sử dụng khóa.
4. Client tới điểm kết thúc TLS.
5. Proxy tới backend.
6. Dịch vụ xác thực tới hệ thống ánh xạ danh tính.
7. Dịch vụ tới nguồn phân quyền.
8. Hệ thống nội bộ tới CA hoặc đối tác bên ngoài.
9. Hệ thống quản trị tới trust store và cấu hình PKI.

Với mỗi ranh giới, cần xác định:

- Bên gửi và bên nhận là ai?
- Dữ liệu nào được chuyển?
- Bên nhận xác minh nguồn gửi bằng cách nào?
- Tính toàn vẹn và tính mới của dữ liệu được bảo vệ ra sao?
- Ai được phép thay đổi cấu hình hoặc chính sách?
- Nếu xác minh thất bại, hệ thống từ chối hay chuyển sang cơ chế yếu hơn?

### Ví dụ: TLS kết thúc tại proxy

Nếu proxy xác minh chứng chỉ client rồi chuyển danh tính qua header, backend không thể chỉ tin tên header. Backend cần xác thực proxy, chỉ nhận request từ đường tin cậy và bảo đảm proxy loại bỏ header do client gửi. Nếu backend có thể được truy cập trực tiếp, thiết kế có đường bỏ qua xác thực.

### Ví dụ: trust giữa hai tổ chức

Nếu dịch vụ chấp nhận chứng chỉ của đối tác, cần giới hạn CA, profile, namespace và danh tính mà đối tác được phép cấp. Việc thêm root của đối tác vào trust store chung mà không giới hạn mục đích có thể mở rộng niềm tin tới các chứng chỉ không liên quan.

## 5. Xây dựng mô hình đe dọa

Có thể dùng STRIDE hoặc một phương pháp tương đương để rà soát có hệ thống. STRIDE nhóm mối đe dọa thành giả mạo, sửa đổi, chối bỏ, tiết lộ thông tin, từ chối dịch vụ và nâng quyền.

| Nhóm STRIDE | Câu hỏi trong hệ thống chứng chỉ | Ví dụ |
|---|---|---|
| Spoofing – giả mạo | Kẻ tấn công có thể giả làm ai? | Dùng chứng chỉ bị đánh cắp hoặc giả mạo header danh tính |
| Tampering – sửa đổi | Dữ liệu hoặc cấu hình nào có thể bị thay? | Sửa trust store, profile hoặc bảng ánh xạ |
| Repudiation – chối bỏ | Có thể phủ nhận hành động nào? | Phát hành chứng chỉ nhưng thiếu log phê duyệt |
| Information Disclosure – tiết lộ | Bí mật hoặc dữ liệu định danh nào có thể lộ? | Khóa riêng, mã thiết bị hoặc thông tin chủ thể |
| Denial of Service – từ chối dịch vụ | Thành phần nào có thể làm dịch vụ ngừng xác thực? | CA hoặc OCSP responder ngừng hoạt động |
| Elevation of Privilege – nâng quyền | Danh tính nào có thể nhận quyền cao hơn? | CN/OU bị ánh xạ thành vai trò quản trị |

### Phân tích theo luồng

Với từng luồng dữ liệu:

1. Xác định tài sản được truyền hoặc sử dụng.
2. Xác định nguồn gửi và đích nhận.
3. Xác định kẻ tấn công có thể kiểm soát thành phần nào.
4. Liệt kê cách giả mạo, sửa đổi, phát lại, chặn hoặc làm gián đoạn.
5. Xác định kiểm soát hiện có và điểm thất bại.
6. Xác định tác động nếu kiểm soát không hoạt động.
7. Ghi lại rủi ro còn lại và người chịu trách nhiệm.

### Phân biệt khả năng và giả định

Một kịch bản không cần phải dễ xảy ra mới đáng ghi nhận. Tuy nhiên, cần ghi rõ điều kiện để kịch bản xảy ra. Ví dụ, đánh cắp khóa CA có thể yêu cầu xâm nhập HSM hoặc chiếm quyền quản trị; giả mạo header có thể chỉ cần backend nhận request từ mạng không tin cậy. Các kịch bản có điều kiện và tác động khác nhau cần được ưu tiên khác nhau.

## 6. Danh mục mối đe dọa đặc thù của xác thực chứng chỉ

### Cấp phát và quản trị CA

- Người yêu cầu tự khai báo danh tính hoặc thuộc tính không được xác minh.
- RA phê duyệt sai hoặc một tài khoản có thể vừa yêu cầu vừa phê duyệt.
- Khóa CA bị lộ hoặc sử dụng ngoài quy trình.
- Tài khoản quản trị, API cấp phát hoặc hệ thống tự động bị chiếm.
- CA cấp chứng chỉ sai namespace, sai profile hoặc sai mục đích.
- Chứng chỉ bị cấp lại cho chủ thể khác do định danh bị tái sử dụng.

### Lưu trữ và sử dụng khóa

- Khóa riêng bị xuất, sao chép hoặc lưu không an toàn.
- Nhiều chủ thể dùng chung một khóa khiến không thể quy trách nhiệm.
- Ứng dụng có quyền sử dụng khóa rộng hơn nhu cầu.
- Khóa phần cứng mất khả năng truy cập hoặc bị cấu hình sai.
- Sao lưu chứa khóa không được bảo vệ hoặc không thể khôi phục.

### Xác minh chứng chỉ

- Trust store quá rộng hoặc có CA ngoài phạm vi.
- Không kiểm tra đầy đủ chain, EKU, Key Usage, SAN hoặc constraints.
- Bỏ qua trạng thái thu hồi hoặc dùng phản hồi quá cũ.
- Xử lý sai chứng chỉ hết hạn, không hợp lệ hoặc thiếu intermediate.
- Chấp nhận đường dẫn cross-sign ngoài chính sách.
- Xác minh tên bằng thuộc tính không phù hợp hoặc chuẩn hóa sai.

### Ánh xạ và phân quyền

- Dùng CN, email hoặc OU làm định danh duy nhất.
- Ánh xạ chứng chỉ của CA khác vào cùng principal.
- Dùng thuộc tính tĩnh đã lỗi thời để cấp quyền.
- Không tách xác thực danh tính khỏi phân quyền.
- Không kiểm tra trạng thái principal đã bị khóa.
- Cho phép fallback khi định danh thiếu hoặc mơ hồ.

### Proxy, gateway và tích hợp

- Client tự gửi header danh tính giả.
- Proxy không xóa header đầu vào hoặc nối thêm giá trị.
- Backend có thể bị truy cập trực tiếp.
- Proxy–backend không được xác thực.
- Nhiều hop được phép sửa danh tính mà không có quy tắc.
- Header hoặc assertion không có audience, thời hạn hoặc bảo vệ chống phát lại.

### Vận hành và khả năng phục hồi

- Chứng chỉ hết hạn hàng loạt do gia hạn thất bại.
- CA hoặc OCSP responder ngừng hoạt động.
- CRL không cập nhật hoặc client dùng cache cũ.
- Thu hồi chứng chỉ nhưng session ticket hoặc token còn hiệu lực.
- Root bị xâm phạm nhưng chỉ phát hành CRL mà không loại trust anchor.
- Thiết bị ngoại tuyến không nhận trust store mới.
- Khôi phục từ backup nhưng không xác minh tính toàn vẹn.

## 7. Chuyển mối đe dọa thành yêu cầu thiết kế

Mỗi mối đe dọa quan trọng phải dẫn tới một hoặc nhiều yêu cầu có thể kiểm chứng. Tránh dùng các câu chung chung như “bảo vệ khóa tốt” hoặc “kiểm tra chứng chỉ an toàn”.

| Mối đe dọa | Yêu cầu thiết kế cụ thể | Bằng chứng xác minh |
|---|---|---|
| Khóa CA bị truy cập trái phép | Khóa được bảo vệ, quyền ký giới hạn và thao tác nhạy cảm có phê duyệt | Cấu hình thiết bị bảo vệ khóa, log sử dụng, biên bản kiểm tra quyền |
| Cấp chứng chỉ sai chủ thể | RA xác minh nguồn danh tính có thẩm quyền và phân tách yêu cầu/phê duyệt | Quy trình, mẫu hồ sơ, log yêu cầu và kết quả kiểm thử |
| CA ngoài phạm vi được chấp nhận | Trust policy giới hạn CA theo mục đích và profile | Cấu hình trust, kiểm thử chứng chỉ từ CA không được phép |
| Client bị mạo danh | Bắt buộc chứng minh kiểm soát khóa riêng và kiểm tra trạng thái chứng chỉ | Kiểm thử mTLS, log xác thực, ca chứng chỉ không có khóa |
| Ánh xạ nhầm principal | Dùng định danh ổn định trong đúng trust domain và yêu cầu kết quả duy nhất | Bảng ánh xạ, test trùng/mơ hồ, audit log |
| Header danh tính bị giả | Proxy xóa header đầu vào, xác thực proxy–backend và chặn đường bypass | Kiểm thử header giả, truy cập trực tiếp backend |
| Chứng chỉ bị thu hồi vẫn dùng được | Trạng thái thu hồi và phiên/token được xử lý theo thời hạn xác định | Test CRL/OCSP, session invalidation, thời gian lan truyền |
| CA hoặc responder ngừng hoạt động | Có dự phòng, cảnh báo và hành vi fail-safe được xác định | Diễn tập sự cố, số liệu phục hồi và kết quả kiểm thử |

### Viết yêu cầu có thể kiểm chứng

Một yêu cầu tốt nên có:

- **Chủ thể và điều kiện:** ai hoặc thành phần nào phải thực hiện?
- **Hành vi:** hệ thống phải làm gì?
- **Phạm vi:** áp dụng cho endpoint, profile hoặc nhóm chủ thể nào?
- **Kết quả khi lỗi:** từ chối, cách ly, cảnh báo hay dùng cơ chế dự phòng nào?
- **Bằng chứng:** có thể kiểm tra bằng cấu hình, log, thử nghiệm hoặc diễn tập nào?

Ví dụ:

~~~text
Yêu cầu chưa đủ:
"Hệ thống phải kiểm tra chứng chỉ client."

Yêu cầu có thể kiểm chứng:
"Tại endpoint quản trị, chỉ chấp nhận chứng chỉ client có
đường dẫn tới trust anchor thuộc trust domain đã phê duyệt,
đúng profile client authentication, còn hiệu lực, không bị
thu hồi theo chính sách và ánh xạ duy nhất tới principal đang
hoạt động. Chứng chỉ từ CA ngoài danh sách phải bị từ chối."
~~~

## 8. Đánh giá yêu cầu vận hành

Một kiểm soát không có người chịu trách nhiệm hoặc không có quy trình duy trì sẽ suy yếu theo thời gian. Design review phải xem xét cả hoạt động thường ngày và tình huống bất thường.

### Cấp phát và gia hạn

- Ai xác minh danh tính trước khi cấp?
- Ai phê duyệt chứng chỉ đặc quyền?
- Làm sao phát hiện yêu cầu trùng hoặc sai namespace?
- Chủ thể nhận chứng chỉ qua kênh nào?
- Khóa được tạo ở đâu và có thể xuất hay không?
- Ai theo dõi ngày hết hạn?
- Gia hạn có tự động không, và lỗi được cảnh báo cho ai?
- Có khoảng chuyển tiếp giữa chứng chỉ cũ và mới không?

### Thu hồi và thay đổi danh tính

- Ai có quyền yêu cầu thu hồi?
- Bao lâu từ lúc báo mất khóa tới lúc chứng chỉ bị từ chối?
- Hệ thống xử lý khi OCSP/CRL không truy cập được thế nào?
- Thay đổi nhân sự, thiết bị hoặc quyền có được phản ánh kịp thời không?
- Thu hồi chứng chỉ có vô hiệu hóa phiên, ticket và token liên quan không?
- Có thể chặn một principal mà không phải thu hồi toàn bộ CA không?

### Khả năng sẵn sàng

- CA, RA và responder có dự phòng phù hợp không?
- Nếu CA không thể cấp mới, dịch vụ hiện tại tiếp tục hoạt động trong bao lâu?
- Nếu OCSP lỗi, chính sách fail-open hay fail-closed? Vì sao?
- Có giới hạn thời gian cache trạng thái và chứng chỉ không?
- Có đủ năng lực xử lý gia hạn đồng loạt hoặc cấp lại sau sự cố không?
- Hệ thống có phụ thuộc một trust store hoặc một điểm phân phối duy nhất không?

### Giám sát và hỗ trợ

- Có cảnh báo chứng chỉ sắp hết hạn và lỗi gia hạn không?
- Có giám sát tỷ lệ handshake thất bại theo issuer, profile và nguyên nhân không?
- Có phát hiện thay đổi bất thường trong số lượng chứng chỉ được phát hành không?
- Log có thể liên kết chứng chỉ, principal, quyết định quyền và phiên không?
- Ai tiếp nhận cảnh báo ngoài giờ?
- Có quy trình hỗ trợ client mất khóa, thay thiết bị hoặc không thể cập nhật không?

### Khôi phục và diễn tập

- Có bản sao lưu được bảo vệ và kiểm tra phục hồi không?
- Có kế hoạch thay root/intermediate khi CA bị xâm phạm không?
- Có kênh độc lập để phân phối trust anchor mới không?
- Có danh sách dịch vụ và client phụ thuộc từng CA không?
- Có diễn tập sự cố và tiêu chí đóng sự cố không?

## 9. Đánh giá các quyết định thiết kế quan trọng

### Bắt buộc hay tùy chọn mTLS?

Chế độ bắt buộc phù hợp khi mọi client được phép phải có danh tính chứng chỉ. Chế độ tùy chọn chỉ nên dùng khi có nhóm client cần truy cập không chứng chỉ và các quyền của nhóm này được giới hạn rõ. Không được coi kết nối TLS thành công là client đã được xác thực bằng chứng chỉ.

Design review cần hỏi:

- Endpoint nào bắt buộc mTLS?
- Client không có chứng chỉ có được tiếp tục không?
- Chứng chỉ không hợp lệ có bị từ chối hay bị hạ xuống truy cập vô danh?
- Có endpoint khác bỏ qua chính sách bắt buộc không?
- Có kế hoạch chuyển từ tùy chọn sang bắt buộc không?

### Một CA hay nhiều trust domain?

Một CA đơn giản hóa quản trị nhưng có thể tạo phạm vi tin cậy quá rộng. Nhiều CA hoặc profile tách biệt giúp giới hạn mục đích nhưng tăng chi phí vận hành, gia hạn và giám sát.

Đánh giá cần cân bằng:

- Phạm vi chủ thể và mục đích.
- Mức độ cô lập khi một CA bị xâm phạm.
- Năng lực vận hành và quản trị khóa.
- Tính tương thích với client và đối tác.
- Chi phí phân phối trust store và thu hồi.

### Thuộc tính trong chứng chỉ hay tra cứu động?

Thuộc tính ít thay đổi và có quy trình cấp phát đáng tin có thể được đưa vào chứng chỉ theo profile. Vai trò, phòng ban hoặc quyền thay đổi thường xuyên nên được tra cứu từ nguồn có thẩm quyền sau khi ánh xạ principal.

Design review phải đánh giá thời gian trễ cập nhật, khả năng nguồn dữ liệu không sẵn sàng và hành vi khi dữ liệu mâu thuẫn.

### Kiểm tra thu hồi theo chế độ nào?

Fail-closed giảm nguy cơ chấp nhận chứng chỉ không thể xác minh trạng thái, nhưng lỗi responder có thể gây gián đoạn. Fail-open tăng khả năng sẵn sàng nhưng có thể tiếp tục chấp nhận chứng chỉ đã bị thu hồi.

Không có lựa chọn chung cho mọi hệ thống. Cần phân loại endpoint theo mức rủi ro, xác định thời gian chịu lỗi, cơ chế cache, dự phòng và ngoại lệ. Mọi fallback phải có giới hạn và giám sát.

### Khóa phần cứng hay khóa phần mềm?

Khóa phần cứng có thể giảm khả năng xuất khóa và hỗ trợ kiểm soát sử dụng, nhưng cần tính đến tính sẵn sàng thiết bị, khả năng phục hồi, chi phí, quản lý PIN và tích hợp. Khóa phần mềm có thể đơn giản hơn nhưng cần bảo vệ hệ thống lưu trữ, quyền truy cập và backup.

Đánh giá theo mức rủi ro và khả năng vận hành thực tế, không chỉ theo nhãn công nghệ.

## 10. Định lượng và ưu tiên rủi ro

Một risk register giúp nhóm không bỏ qua rủi ro sau buổi họp. Mỗi rủi ro cần mô tả kịch bản, tài sản, điều kiện, tác động, khả năng xảy ra, kiểm soát và rủi ro còn lại.

### Mẫu risk register

| ID | Kịch bản | Tác động | Kiểm soát hiện có | Rủi ro còn lại | Chủ sở hữu | Trạng thái |
|---|---|---|---|---|---|---|
| R-01 | Khóa CA bị sử dụng trái phép | Giả mạo danh tính trên diện rộng | HSM, phân tách nhiệm vụ | Phụ thuộc kiểm soát quản trị và backup | PKI owner | Cần kiểm chứng |
| R-02 | Backend tin header client gửi | Mạo danh principal | Proxy strip header | Cần test mọi listener và đường bypass | Service owner | Mở |
| R-03 | CA ngoài phạm vi được chấp nhận | Client không được phép truy cập | Trust store riêng | Chưa xác minh profile và cross-sign | Security owner | Mở |
| R-04 | Thu hồi không lan truyền kịp | Chứng chỉ bị thu hồi vẫn truy cập | OCSP/CRL | Cache và phiên cũ | Operations owner | Cần kiểm chứng |

### Chấm điểm rủi ro

Có thể dùng thang định tính hoặc định lượng. Một cách đơn giản là đánh giá:

- **Khả năng xảy ra:** thấp, trung bình, cao.
- **Tác động:** thấp, trung bình, cao, nghiêm trọng.
- **Khả năng phát hiện:** dễ, trung bình, khó.
- **Phạm vi ảnh hưởng:** một chủ thể, một dịch vụ, nhiều dịch vụ hoặc toàn miền tin cậy.

Không nên chỉ nhân hai con số rồi xem kết quả là sự thật khách quan. Điểm số là công cụ ưu tiên; quyết định cần giải thích điều kiện, bằng chứng và mức không chắc chắn.

### Xử lý rủi ro còn lại

Mỗi rủi ro còn lại phải được:

- Khắc phục bằng kiểm soát bổ sung.
- Giảm phạm vi hoặc tác động.
- Chuyển giao qua hợp đồng hoặc nhà cung cấp với trách nhiệm rõ.
- Chấp nhận có thời hạn bởi người có thẩm quyền và có biện pháp bù trừ.

Không nên để nhóm kỹ thuật tự chấp nhận rủi ro nghiệp vụ nghiêm trọng nếu không có thẩm quyền. Ngoại lệ cần nêu rõ lý do, phạm vi, thời hạn, người phê duyệt và điều kiện kết thúc.

## 11. Ví dụ đánh giá một thiết kế mTLS cho dịch vụ nội bộ

### Bối cảnh

Một dịch vụ nội bộ nhận yêu cầu từ các dịch vụ khác. Mỗi client được cấp chứng chỉ theo danh tính dịch vụ đã đăng ký. TLS kết thúc tại gateway. Gateway xác minh client và chuyển danh tính tới backend. Backend sử dụng danh tính để quyết định quyền gọi các API nghiệp vụ.

### Tài sản và yêu cầu

- Khóa riêng của CA và client phải được bảo vệ.
- Chỉ dịch vụ đã đăng ký được kết nối tới endpoint nội bộ.
- Danh tính client phải ánh xạ duy nhất tới principal.
- Mỗi principal chỉ có quyền với API và dữ liệu được phê duyệt.
- Chứng chỉ bị thu hồi hoặc principal bị khóa phải ngừng được chấp nhận trong thời hạn xác định.
- Gateway và backend phải duy trì ranh giới tin cậy.
- Hệ thống phải tiếp tục vận hành hoặc thất bại an toàn khi CA/OCSP gặp sự cố.

### Kịch bản đe dọa

| Kịch bản | Điểm yếu cần tìm | Yêu cầu kiểm soát |
|---|---|---|
| Dịch vụ lạ dùng chứng chỉ từ CA công khai | Trust store client quá rộng | Chỉ chấp nhận trust domain và profile nội bộ |
| Client giả header của dịch vụ quản trị | Gateway không xóa header đầu vào | Strip rồi tạo lại header sau xác thực |
| Backend bị gọi trực tiếp | Listener không giới hạn nguồn | Chặn đường bypass và xác thực gateway |
| Chứng chỉ bị đánh cắp | Khóa riêng không được bảo vệ | Bảo vệ khóa, giới hạn quyền, thu hồi nhanh |
| Principal đã bị khóa nhưng cert còn hạn | Chỉ kiểm tra chứng chỉ | Tra cứu trạng thái principal và phân quyền hiện hành |
| OCSP ngừng hoạt động | Không có chính sách lỗi | Quy định fail-safe, dự phòng và thời hạn cache |
| CA bị xâm phạm | Không có kế hoạch thay trust | Quy trình cô lập, root mới và phân phối trust store |

### Kiến trúc kiểm soát đề xuất

~~~text
Service client
   |
   | chứng chỉ client + bằng chứng khóa riêng
   v
Gateway
   |-- kiểm tra trust domain và profile
   |-- kiểm tra chain, thời hạn, EKU, thu hồi
   |-- ánh xạ định danh theo hồ sơ
   |-- xóa header đầu vào, tạo danh tính chuẩn
   |
   | mTLS tới backend
   v
Backend
   |-- xác minh gateway
   |-- chỉ nhận danh tính từ gateway
   |-- kiểm tra trạng thái principal
   |-- áp dụng quyền theo API và tài nguyên
   v
Dữ liệu nghiệp vụ
~~~

### Tiêu chí chấp nhận

Thiết kế chỉ được thông qua khi có bằng chứng rằng:

1. Client từ CA ngoài phạm vi bị từ chối.
2. Chứng chỉ sai profile, sai EKU, hết hạn hoặc bị thu hồi bị từ chối theo chính sách.
3. Client không có khóa riêng tương ứng không thể hoàn tất mTLS.
4. Header giả do client gửi không thể làm thay đổi principal.
5. Backend từ chối kết nối trực tiếp hoặc kết nối từ proxy không được xác thực.
6. Định danh không tồn tại hoặc ánh xạ mơ hồ không được tự động cấp quyền.
7. Principal bị khóa không thể tiếp tục truy cập bằng chứng chỉ còn hạn.
8. Có quy trình xử lý CA/OCSP lỗi và kiểm thử được hành vi.
9. Có giám sát gia hạn, thu hồi, thay đổi trust và lỗi xác thực.
10. Có kế hoạch phục hồi khi CA hoặc khóa bị xâm phạm.

### Rủi ro còn lại

Ngay cả khi thiết kế đạt các tiêu chí trên, vẫn có thể còn rủi ro như khóa client bị sao chép trước khi phát hiện, dữ liệu danh tính nguồn bị sửa, lỗi cấu hình trên một gateway chưa cập nhật hoặc thiết bị ngoại tuyến chưa nhận trust store mới. Những rủi ro này cần chủ sở hữu, thời hạn và biện pháp giám sát cụ thể.

## 12. Checklist cho buổi design review

### Bối cảnh và tài sản

- [ ] Mục tiêu nghiệp vụ, endpoint và nhóm chủ thể được xác định.
- [ ] Tài sản, dữ liệu nhạy cảm và tác động khi bị xâm phạm được liệt kê.
- [ ] Các thành phần và phụ thuộc bên ngoài được lập danh mục.
- [ ] Giả định và giới hạn phạm vi được ghi nhận.

### Mô hình đe dọa

- [ ] Sơ đồ luồng dữ liệu và ranh giới tin cậy đã được rà soát.
- [ ] Kẻ tấn công bên ngoài, nội bộ và thành phần bị chiếm quyền đã được xét.
- [ ] Các nhóm STRIDE hoặc phương pháp tương đương đã được áp dụng.
- [ ] Kịch bản giả mạo, sửa đổi, tiết lộ, từ chối dịch vụ và nâng quyền được xem xét.
- [ ] Rủi ro theo CA, khóa, trust store, proxy, mapping và thu hồi được ghi nhận.

### Kiểm soát xác thực và phân quyền

- [ ] CA và profile được phép được giới hạn theo mục đích.
- [ ] Chain, thời hạn, KU, EKU, SAN và constraints được kiểm tra.
- [ ] Khóa riêng được bảo vệ và quyền sử dụng được giới hạn.
- [ ] Định danh được ánh xạ duy nhất tới principal.
- [ ] Xác thực được tách khỏi phân quyền.
- [ ] Header hoặc assertion chuyển tiếp có nguồn gốc và tính toàn vẹn được bảo vệ.
- [ ] Backend không có đường bỏ qua kiểm soát.

### Vận hành và phục hồi

- [ ] Có quy trình cấp phát, gia hạn, thu hồi và thay khóa.
- [ ] Có chủ sở hữu cho CA, RA, responder, trust store và dịch vụ phụ thuộc.
- [ ] Có cảnh báo hết hạn, lỗi trạng thái và bất thường phát hành.
- [ ] Có chính sách khi CA, OCSP hoặc CRL không sẵn sàng.
- [ ] Session, ticket và token sau thu hồi được xem xét.
- [ ] Có kế hoạch ứng phó xâm phạm CA và phân phối trust mới.
- [ ] Có backup, kiểm tra phục hồi và diễn tập.

### Bằng chứng và quyết định

- [ ] Mỗi yêu cầu bảo mật có tiêu chí chấp nhận và cách kiểm chứng.
- [ ] Các ca kiểm thử âm đã được xác định.
- [ ] Rủi ro còn lại có chủ sở hữu và thời hạn.
- [ ] Ngoại lệ có phê duyệt và ngày hết hạn.
- [ ] Quyết định review và điều kiện phát hành được ghi lại.

## 13. Cách tổ chức buổi đánh giá thiết kế

Một buổi review hiệu quả cần có tài liệu đầu vào và người có thẩm quyền tham gia.

### Thành phần tham gia

- Kiến trúc sư hoặc người chịu trách nhiệm thiết kế.
- Chủ sở hữu PKI/CA.
- Security architect hoặc chuyên gia đánh giá mối đe dọa.
- Chủ sở hữu dịch vụ và vận hành.
- Đại diện danh tính, thiết bị và phân quyền.
- Đại diện tích hợp hoặc đối tác khi có ranh giới liên tổ chức.

### Tài liệu đầu vào

- Sơ đồ kiến trúc và luồng dữ liệu.
- Danh mục CA, profile, trust store và chứng chỉ.
- Yêu cầu bảo mật và vận hành.
- Mô hình đe dọa và risk register hiện tại.
- Quy trình cấp phát, gia hạn, thu hồi và ứng phó.
- Kết quả kiểm thử và diễn tập trước đó.

### Trình tự review

1. Xác nhận phạm vi, mục tiêu và các giả định.
2. Đi theo luồng dữ liệu từ yêu cầu cấp chứng chỉ tới quyết định quyền.
3. Xác định ranh giới tin cậy và thành phần có quyền quyết định.
4. Rà soát từng kịch bản đe dọa quan trọng.
5. Kiểm tra kiểm soát và bằng chứng tương ứng.
6. Rà soát khả năng vận hành, lỗi phụ thuộc và khôi phục.
7. Ghi nhận rủi ro còn lại, người chịu trách nhiệm và thời hạn.
8. Ra quyết định: chấp nhận, chấp nhận có điều kiện hoặc yêu cầu sửa thiết kế.

### Kết quả đầu ra

Biên bản review nên ghi:

- Phiên bản thiết kế và phạm vi đã đánh giá.
- Người tham gia và vai trò.
- Các quyết định đã thống nhất.
- Rủi ro được phát hiện và mức ưu tiên.
- Kiểm soát cần bổ sung.
- Bằng chứng còn thiếu.
- Người phụ trách và hạn hoàn thành.
- Điều kiện để đánh giá lại hoặc phát hành.

Không nên ghi đơn giản “đã review bảo mật” mà không có kết luận và bằng chứng.

## 14. Tiêu chí ra quyết định

Có thể sử dụng ba kết quả:

| Kết quả | Khi nào áp dụng | Điều kiện tiếp theo |
|---|---|---|
| Chấp nhận | Rủi ro trọng yếu đã có kiểm soát và bằng chứng đạt | Theo dõi các điều kiện vận hành đã cam kết |
| Chấp nhận có điều kiện | Rủi ro còn lại có thể giới hạn và có biện pháp bù trừ | Ghi người phê duyệt, thời hạn và tiêu chí đóng |
| Yêu cầu sửa thiết kế | Có đường nâng quyền, giả mạo hoặc mất tin cậy chưa được kiểm soát | Không phát hành cho tới khi khắc phục và kiểm thử lại |

Các vấn đề thường cần chặn phát hành gồm:

- Khóa riêng CA hoặc client không được bảo vệ phù hợp với mức rủi ro.
- CA ngoài phạm vi có thể xác thực client.
- Backend tin header danh tính mà client có thể tự gửi.
- Principal được ánh xạ mơ hồ hoặc có thể tự tạo.
- Không có cách ngừng tin chứng chỉ bị thu hồi hoặc CA bị xâm phạm.
- Không có chủ sở hữu vận hành hoặc quy trình ứng phó cho thành phần trọng yếu.

Quyết định chấp nhận rủi ro phải thuộc người có thẩm quyền phù hợp với tác động nghiệp vụ. Nhóm thiết kế cần cung cấp thông tin và đề xuất, không tự ý bỏ qua rủi ro vì áp lực tiến độ.

## 15. Những lỗi thường gặp khi đánh giá

- **Chỉ xem sơ đồ TLS:** bỏ qua RA, ánh xạ principal, phân quyền, phiên và vận hành.
- **Xem chứng chỉ hợp lệ là đủ:** không kiểm tra CA có thẩm quyền cho mục đích cụ thể hay không.
- **Chỉ kiểm tra happy path:** không thử chứng chỉ sai, thu hồi, thiếu khóa, CA ngoài phạm vi và dịch vụ trạng thái lỗi.
- **Bỏ qua đường phụ:** backend, endpoint dự phòng hoặc môi trường quản trị có thể không áp dụng cùng chính sách.
- **Dựa vào giả định không có bằng chứng:** ví dụ tin rằng khóa không thể xuất hoặc thiết bị luôn cập nhật.
- **Không đánh giá quyền quản trị:** tài khoản RA, CA và trust store có thể tạo tác động lớn hơn một chứng chỉ leaf.
- **Không tính thời gian lan truyền thu hồi:** trạng thái cũ có thể tồn tại trong cache, phiên và token.
- **Không xác định chủ sở hữu:** không ai chịu trách nhiệm gia hạn, cập nhật CA hoặc xử lý cảnh báo.
- **Chỉ chấm điểm mà không xử lý:** risk score không thay thế quyết định, biện pháp và thời hạn.
- **Chấp nhận ngoại lệ vô thời hạn:** cấu hình tạm trở thành đường tin cậy lâu dài.
- **Không kiểm thử khôi phục:** thiết kế có thể hoạt động bình thường nhưng thất bại khi CA bị xâm phạm.

## 16. Bài tập tự kiểm tra

1. Chọn một hệ thống xác thực client bằng chứng chỉ. Liệt kê ít nhất năm tài sản và giải thích hậu quả nếu mỗi tài sản bị xâm phạm.
2. Vẽ luồng từ yêu cầu cấp chứng chỉ tới quyết định phân quyền. Đánh dấu mọi ranh giới tin cậy và thành phần có quyền thay đổi dữ liệu.
3. Dùng STRIDE để xây dựng tối thiểu sáu kịch bản đe dọa cho một dịch vụ mTLS nội bộ.
4. Một CA được tin cậy chung phát hành chứng chỉ clientAuth cho một tổ chức đối tác. Dịch vụ nội bộ có nên chấp nhận chứng chỉ đó không? Nêu điều kiện trust domain, profile và danh tính cần có.
5. Gateway xác minh chứng chỉ rồi chuyển Subject qua HTTP header tới backend. Hãy phân tích kịch bản giả mạo và đề xuất các kiểm soát ở cả gateway lẫn backend.
6. Chứng chỉ bị thu hồi nhưng session ticket và token còn hiệu lực. Hãy xây dựng yêu cầu vận hành để xác định thời gian tối đa quyền cũ còn tồn tại.
7. OCSP responder không sẵn sàng trong một khoảng thời gian. So sánh fail-open và fail-closed cho endpoint quản trị và endpoint ít nhạy cảm; nêu cơ chế dự phòng và giới hạn ngoại lệ.
8. Xây dựng risk register có ít nhất năm rủi ro, mỗi rủi ro gồm kịch bản, tác động, kiểm soát, rủi ro còn lại, chủ sở hữu và hạn xử lý.
9. Thiết kế một ma trận kiểm thử âm cho CA ngoài allowlist, sai EKU, chứng chỉ hết hạn, principal bị khóa, ánh xạ mơ hồ và truy cập backend trực tiếp.
10. Đưa ra quyết định review cho một thiết kế còn thiếu quy trình thu hồi và khôi phục CA. Nêu điều kiện cần hoàn thành trước khi phát hành.

## Kết luận

Đánh giá thiết kế xác thực bằng chứng chỉ cần kết hợp mô hình đe dọa với yêu cầu vận hành. Mô hình đe dọa làm rõ tài sản, chủ thể, ranh giới tin cậy và kịch bản tấn công; yêu cầu vận hành bảo đảm các kiểm soát được duy trì qua cấp phát, gia hạn, thu hồi, giám sát và khôi phục. Mỗi rủi ro quan trọng cần được chuyển thành yêu cầu có thể kiểm chứng, có chủ sở hữu và bằng chứng chấp nhận. Một thiết kế chỉ nên được thông qua khi xác minh được nguồn tin cậy, danh tính, quyền, hành vi khi lỗi và khả năng phục hồi; các rủi ro còn lại phải được giới hạn, phê duyệt và theo dõi rõ ràng.
