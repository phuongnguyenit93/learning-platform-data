# Chọn phiên bản đích cùng đọc hướng dẫn nâng cấp

## Mục tiêu và phạm vi

Nâng cấp Keycloak bắt đầu bằng một quyết định: **hệ thống đang chạy phiên bản nào, sẽ đến phiên bản nào, theo đường nào và với những thay đổi bắt buộc nào?** Đổi tag image rồi xem dịch vụ có khởi động không chỉ kiểm tra được một phần rất nhỏ của quyết định đó.

Keycloak nằm giữa người dùng, ứng dụng và nguồn danh tính. Một thay đổi ở token, đăng xuất, cơ chế MFA, ánh xạ thuộc tính hoặc phân quyền quản trị có thể ảnh hưởng nhiều hệ thống dù process vẫn chạy và health check vẫn xanh. Chọn phiên bản đích vì thế là công việc quản lý rủi ro của nền tảng danh tính, không chỉ là chọn gói phần mềm mới.

Sau bài này, bạn có thể:

- Lập hồ sơ phiên bản nguồn và tập ứng viên đích có căn cứ.
- Phân biệt release notes, migration changes và tài liệu cấu hình theo release.
- Đọc các thay đổi trong toàn khoảng nguồn đến đích, kể cả bản trung gian không triển khai.
- Chuyển một ghi chú nâng cấp thành hành động, bằng chứng và phép thử.
- Xác định điều kiện về database, topology, provider, theme và các bên tích hợp.
- Chốt một quyết định có thể tái hiện bằng release cụ thể, artifact cố định và tiêu chí dừng.

Nội dung thuộc chương **Sao lưu và nâng cấp**, áp dụng cho Keycloak làm nền tảng danh tính tập trung với OIDC/SAML, người dùng, role, group, MFA, federation và nhiều tenant. Các ví dụ độc lập ngôn ngữ ứng dụng, không phụ thuộc Java hay Spring. Bài tập trung vào việc chọn đích và đọc hướng dẫn; kế hoạch triển khai thực tế phải tiếp tục cụ thể hóa lịch, trách nhiệm và runbook phục hồi.

## 1. Phiên bản đích là một bộ quyết định

### 1.1. Số phiên bản chưa mô tả toàn bộ hệ thống

Hai môi trường có cùng release Keycloak vẫn có thể khác nhau về tính năng bật/tắt, cấu hình proxy, database, cache, provider, theme và hạ tầng triển khai. Vì vậy, câu “đã chạy thử phiên bản này” chỉ có giá trị khi biết đã chạy thử với bộ thành phần nào.

Hồ sơ đích nên bao gồm:

```text
Bản phân phối và release Keycloak cụ thể
Artifact/image digest đã chọn
Build options và feature flags có hiệu lực
Cấu hình server tương ứng
Database và các phụ thuộc hạ tầng
Provider/theme tùy chỉnh và phiên bản của chúng
Operator/công cụ triển khai nếu dùng
Những giao thức, client và tích hợp phải tiếp tục hoạt động
```

Đây là bộ có thể triển khai và kiểm chứng. Một số thành phần vẫn giữ nguyên so với nguồn, nhưng quyết định giữ nguyên cũng cần căn cứ tương thích.

### 1.2. “Mới nhất” là thông tin để khảo sát

Trang [Downloads của Keycloak](https://www.keycloak.org/downloads) cung cấp các loại artifact và liên kết tới các bản phát hành lưu trữ. Dùng nguồn chính thức để xác định ứng viên, sau đó ghi lại release cụ thể. Một địa chỉ có `latest` hoặc tag tự thay đổi không phải định danh ổn định cho một đợt nâng cấp.

Nếu sau khi diễn tập xuất hiện patch mới, cần quyết định lại phạm vi thay đổi. Không tự thay artifact đã thử bằng một bản khác trong giờ triển khai rồi giữ nguyên kết luận kiểm chứng cũ.

Tương tự, không suy thời hạn được sửa lỗi từ việc vẫn tải được một release cũ trong [Downloads archive](https://www.keycloak.org/downloads-archive). Khả năng tải artifact và cam kết duy trì của một kênh phân phối là hai thông tin cần xác minh riêng.

### 1.3. Xác định đúng nguồn phân phối và nguồn hỗ trợ

Trước khi so sánh ứng viên, ghi rõ hệ thống dùng upstream Keycloak hay một bản phân phối có chính sách riêng. Nếu có hợp đồng hỗ trợ, đối chiếu lifecycle, cấu hình hỗ trợ và đường nâng cấp của đúng nhà cung cấp đó.

Không áp một tuyên bố hỗ trợ của sản phẩm này cho mọi image có chứa Keycloak. Cũng không suy một chính sách LTS chỉ từ cách đánh số release hoặc kinh nghiệm với hệ sinh thái khác.

Mục tiêu là trả lời cụ thể: ai cung cấp bản sửa lỗi cần thiết, trên nhánh nào, trong khoảng thời gian tổ chức cần vận hành?

## 2. Bắt đầu từ phiên bản nguồn thực tế

### 2.1. Không chỉ nhìn manifest mong muốn

Trong hệ thống đang vận hành, manifest có thể khác artifact thực tế. Một rollout dở, build tùy chỉnh hoặc node chưa cập nhật có thể làm cluster không đồng nhất.

Lập baseline từ nguồn có thể kiểm chứng:

| Hạng mục | Thông tin cần ghi | Vì sao ảnh hưởng lựa chọn đích |
|---|---|---|
| Server | Release thực chạy trên các node, bản phân phối | Xác định điểm bắt đầu và khoảng migration |
| Artifact | Digest/checksum, nguồn lấy và revision build | Phân biệt bản chuẩn với bản đã tùy chỉnh |
| Cấu hình | Tham số có hiệu lực, build/runtime options | Phát hiện option cũ và default đang được dựa vào |
| Tính năng | Feature flags và trạng thái theo release nguồn | Xác định phần có thể đổi hành vi hoặc bị loại bỏ |
| Database | Engine, phiên bản, dung lượng và đặc điểm vận hành | Đánh giá tương thích và thời gian migration |
| Topology | Số node, site, cache, proxy và cơ chế triển khai | Xác định loại cập nhật có thể dùng |
| Tùy chỉnh | Provider, theme, tài nguyên email, dependency | Kiểm tra khả năng có artifact tương thích |
| Tích hợp | Client OIDC/SAML, LDAP, IdP, SMTP, automation | Xác định chủ sở hữu và phép thử bắt buộc |

Bảng inventory có thể chứa thông tin hạ tầng nhạy cảm; ghi các tham chiếu phù hợp thay vì chép mật khẩu, token hoặc private key vào hồ sơ nâng cấp.

### 2.2. Ghi cả hành vi mà ứng dụng đang dựa vào

Một client có thể hoạt động nhờ cấu hình tương thích từ nhiều năm trước. Nếu chỉ kiểm kê tên client, nhóm nâng cấp chưa biết hành vi đó có bị tác động không.

Ví dụ cần hỏi:

- API có kỳ vọng một claim, audience hoặc role mapping cụ thể không?
- Ứng dụng có xử lý đúng redirect và lỗi giao thức không?
- Đăng xuất cần kết thúc phiên tại ứng dụng, Keycloak hay cả IdP nguồn?
- Một tenant có flow MFA riêng hoặc theme riêng không?
- Công cụ provisioning đang dùng quyền quản trị và endpoint nào?
- Federation có chế độ ghi về nguồn hay chỉ đọc, có đồng bộ theo lịch không?

Không phải trả lời bằng suy đoán. Dùng cấu hình, tài liệu tích hợp và phép thử đại diện để có baseline trước nâng cấp.

## 3. Lập tập ứng viên rồi loại bằng điều kiện bắt buộc

### 3.1. Xác định lý do nâng cấp

Những lý do thường gặp gồm khắc phục lỗ hổng, duy trì vòng đời được hỗ trợ, sửa lỗi gây sự cố, đáp ứng yêu cầu giao thức hoặc chuẩn bị một thay đổi hạ tầng. Ghi mục tiêu thành điều kiện có thể kiểm tra.

Ví dụ: “bản đích có bản sửa cho advisory đang ảnh hưởng cấu hình của tổ chức” rõ hơn “tăng bảo mật”; “database đang dùng thuộc phạm vi hỗ trợ của release đích” rõ hơn “tương thích database”.

Nếu không xác định được lý do và điều kiện thành công, nhóm dễ mở rộng đợt nâng cấp thành việc bật hàng loạt tính năng mới chưa có kế hoạch thử.

### 3.2. Điều kiện bắt buộc đứng trước điểm số ưu tiên

Có thể chấm điểm ứng viên theo công sức hoặc thời gian gián đoạn, nhưng điểm cao ở giao diện đẹp không bù được việc thiếu bản sửa bảo mật bắt buộc.

Chia việc đánh giá thành hai lượt:

1. **Điều kiện bắt buộc:** bản sửa cần thiết, đường nâng cấp được chấp nhận, phụ thuộc tương thích, khả năng phục hồi, yêu cầu vận hành và hỗ trợ.
2. **Ưu tiên giữa các ứng viên đạt điều kiện:** mức thay đổi, công sức chuẩn bị, thời gian dự kiến, tính năng có ích và chi phí duy trì tiếp theo.

Nếu chưa có bằng chứng cho một điều kiện bắt buộc, đánh dấu “chưa xác minh”. Không đổi nó thành “đạt” vì chưa thấy báo lỗi.

### 3.3. Patch cũng phải đọc

Cách đánh số phiên bản giúp tổ chức khảo sát, nhưng không đủ để kết luận không có thay đổi hành vi. Một bản sửa lỗi hoặc bảo mật có thể làm yêu cầu trước đây được chấp nhận trở thành bị từ chối.

Vì vậy, với mọi ứng viên, kiểm tra ghi chú của đúng khoảng phiên bản. Không bỏ phần migration chỉ vì ký tự thay đổi nằm ở cuối số release.

### 3.4. Chỉ bật tính năng mới khi thuộc phạm vi đã chọn

Một release có thể giới thiệu tính năng ở trạng thái thử nghiệm, preview hoặc hỗ trợ chính thức. Đọc trạng thái trong tài liệu của chính release đó; [Release Notes](https://www.keycloak.org/docs/latest/release_notes/index.html) là điểm bắt đầu để nhận biết những thay đổi và tính năng được giới thiệu.

Tổ chức cần tự đặt tiêu chí sử dụng phù hợp: khả năng hỗ trợ, thay đổi tương lai chấp nhận được và mức kiểm chứng cần có. Không mặc định một tính năng đủ điều kiện cho production chỉ vì đã xuất hiện trong giao diện hoặc có thể bật bằng flag.

Nếu mục tiêu chỉ là áp dụng bản sửa, việc đồng thời chuyển sang một cơ chế phiên hoặc flow mới làm tăng số biến phải giải thích. Chỉ gộp khi phụ thuộc kỹ thuật hoặc mục tiêu đã được nêu rõ.

## 4. Đọc đúng loại tài liệu

### 4.1. Ba câu hỏi, ba nhóm tài liệu

| Tài liệu | Câu hỏi chính | Kết quả cần lấy |
|---|---|---|
| Release notes | Release này đưa vào điều gì đáng chú ý? | Danh sách khu vực cần khảo sát |
| Upgrading Guide và migration changes | Khi đi từ hệ thống cũ sang release này cần thay đổi gì? | Hành động và rủi ro chuyển đổi |
| Tài liệu cấu hình/vận hành theo release | Cách cấu hình đúng sau chuyển đổi là gì? | Giá trị, điều kiện và giới hạn để triển khai |

Changelog hoặc danh sách issue giúp đào sâu một mục cụ thể, nhưng không thay nhiệm vụ đọc hướng dẫn nâng cấp. Một issue đóng không tự chứng minh tổ chức đã áp dụng đầy đủ điều kiện của bản sửa.

Hướng dẫn chính thức yêu cầu xem migration changes trước khi nâng cấp server. Hướng dẫn cũng nêu việc sao lưu installation/database và giới hạn quay lại schema cũ sau nâng cấp. Đây là lý do phải kết hợp đọc thay đổi với chuẩn bị phục hồi, thay vì xem nâng cấp là việc thay executable. Xem [Keycloak Upgrading Guide](https://www.keycloak.org/docs/latest/upgrading/index.html).

### 4.2. Gắn tài liệu với release đang xét

Đường dẫn tài liệu có `latest` có thể thay nội dung về sau. Khi lập hồ sơ quyết định, ghi:

```text
Release nguồn và release đích
Tên/mục tài liệu liên quan
URL và phiên bản tài liệu hiển thị
Ngày đối chiếu
Các ghi chú áp dụng cho hệ thống
Bằng chứng hoặc issue cần tham khảo thêm
```

Ưu tiên tài liệu tương ứng release khi nguồn chính thức cung cấp bộ tài liệu phiên bản. Nếu phải dùng trang tổng hợp đang cập nhật, phải nhận diện ranh giới các mục theo release, thay vì coi toàn trang là hướng dẫn riêng cho đích đã chốt.

Không lấy cú pháp option của một release mới hơn để sửa một bước trung gian cũ nếu chưa xác minh nó tồn tại ở bước đó.

### 4.3. Đọc toàn khoảng nguồn đến đích

Giả sử nguồn là S, các release nằm giữa là I1, I2, I3 và đích là T. Cần đọc những thay đổi áp dụng trong khoảng đó, kể cả khi kế hoạch không triển khai I1, I2, I3.

```mermaid
flowchart LR
    S[Hệ thống nguồn S] --> R[Đọc thay đổi I1, I2, I3 và T]
    R --> M[Lập ma trận ảnh hưởng]
    M --> P[Chọn đường chuyển đổi phù hợp]
    P --> T[Đích T đã kiểm chứng]
```

**Đọc các release trung gian không đồng nghĩa bắt buộc cài lần lượt mọi release.** Đường đi phụ thuộc hướng dẫn và điều kiện tương thích thực tế. Nếu cần một bước trung gian để thay cấu hình hoặc dữ liệu theo cách được hỗ trợ, ghi rõ bước đó. Nếu đi trực tiếp được, vẫn phải xử lý những thay đổi tích lũy.

Không tạo quy tắc chung “luôn nhảy thẳng” hay “luôn đi từng minor” khi chưa có căn cứ cho cặp nguồn–đích.

## 5. Chuyển ghi chú thành ma trận ảnh hưởng

### 5.1. Mỗi ghi chú phải dẫn đến một kết luận

Đọc xong một mục, có thể kết luận:

- Áp dụng và có hành động bắt buộc.
- Áp dụng nhưng hành vi mới đã phù hợp, cần phép thử xác nhận.
- Không áp dụng vì thành phần/tính năng không được sử dụng, có bằng chứng.
- Chưa xác định, cần người phụ trách điều tra.

“Đã đọc” không phải kết luận về tác động. “Không áp dụng” cũng không phải cách đóng việc khi chưa biết hệ thống có dùng thành phần đó hay không.

Mẫu bảng:

| Mục thay đổi | Bằng chứng hệ thống có dùng | Tác động dự kiến | Hành động | Cách xác nhận | Người phụ trách |
|---|---|---|---|---|---|
| Option bị đổi hoặc bỏ | Cấu hình có hiệu lực | Startup/cấu hình sai | Chuyển sang cấu hình đích | Khởi động và kiểm tra hành vi | Nền tảng |
| Kiểm tra giao thức chặt hơn | Client gửi yêu cầu liên quan | Một luồng bị từ chối | Sửa client theo quy tắc mới | Kiểm tra hợp lệ và không hợp lệ | Chủ ứng dụng |
| Quyền quản trị thay đổi | Automation dùng endpoint đó | Provisioning lỗi | Điều chỉnh quyền tối thiểu | Chạy thao tác được phép và bị cấm | IAM |
| Thành phần bị loại bỏ | Inventory có sử dụng | Không có khả năng tương đương ngay | Chọn thay thế trước nâng cấp | Thử chức năng thay thế | Chủ tích hợp |
| Thay đổi session/cache | Topology và policy liên quan | Gián đoạn hoặc đổi trạng thái | Chọn chiến lược phù hợp | Kiểm tra phiên và failover | Vận hành |

Các dòng là nhóm ví dụ để phân tích; không khẳng định mọi release đều có những thay đổi này.

### 5.2. Phân biệt loại thay đổi

**Breaking change:** tìm điều kiện khiến cấu hình hoặc tích hợp hiện tại không còn hợp lệ. Cần biết thay đổi thuộc startup, dữ liệu, giao thức, API hay giao diện.

**Default thay đổi:** tìm những thiết lập đang để ngầm định. Không có dòng cấu hình không có nghĩa không phụ thuộc vào hành vi cũ.

**Deprecated:** xác định đường thay thế và thời điểm cần loại bỏ phụ thuộc. Deprecated không tự có nghĩa đã biến mất ở release đang chọn, cũng không phải lời hứa tồn tại vô hạn.

**Removed:** nếu đang dùng, phải có giải pháp thay thế hoặc thay đổi phạm vi trước khi triển khai đích.

**Notable change hoặc cải tiến bảo mật:** đánh giá cả tác động vận hành lẫn ranh giới tin cậy. Tên mục nhẹ hơn không có nghĩa hệ thống chắc chắn không bị ảnh hưởng.

### 5.3. Đọc điều kiện nhỏ trong một ghi chú

Các từ như “mặc định”, “chỉ khi”, “client mới”, “client đã migration”, “bật feature”, “Operator” hoặc “multi-site” thường quyết định phạm vi áp dụng.

Ví dụ giả định: một quy tắc chỉ thay đổi cho client mới chưa chắc thay đổi client được migration. Khi đó kiểm tra cả client cũ và client tạo sau nâng cấp. Nếu chỉ thử đăng nhập client cũ, nhóm có thể bỏ qua lỗi provisioning về sau.

Tương tự, một thay đổi dành cho proxy không thể được bỏ qua chỉ vì Keycloak không kết thúc TLS trực tiếp. Cần xét toàn đường request và nguồn header mà server tin cậy.

## 6. Kiểm tra tương thích trên toàn chuỗi

### 6.1. Database và migration dữ liệu

Trang [Configuring the database](https://www.keycloak.org/server/db) phân biệt các database và phiên bản nằm trong phạm vi hỗ trợ. Đối chiếu đúng release tài liệu; đừng suy “kết nối thành công” là đủ điều kiện hỗ trợ.

Với ứng viên đích, cần trả lời:

- Engine/version hiện tại phù hợp không, có cần một đợt thay đổi database riêng không?
- Migration có yêu cầu quyền, thời gian, dung lượng hoặc thao tác bổ sung nào không?
- Dữ liệu lớn ở realm/client/session/event nào ảnh hưởng thời gian thử nghiệm?
- Nếu cần thay đổi engine và Keycloak, có đường sắp xếp giữ được tương thích ở từng chặng không?
- Cơ chế backup/restore đã thử với điểm dữ liệu và bộ artifact cần quay lại chưa?

Một kết quả migration nhanh trên database vài người dùng không đủ đại diện cho production có lịch sử dài và nhiều tenant. Dữ liệu diễn tập cần đại diện cho quy mô, được bảo vệ theo mức nhạy cảm thực tế.

### 6.2. Cluster, cache và chiến lược cập nhật

Rolling update yêu cầu tương thích khi node cũ và mới cùng tồn tại. Việc một orchestrator có thể thay pod từng cái không chứng minh ứng dụng hỗ trợ trộn hai phiên bản đó.

Tài liệu [Checking if rolling updates are possible](https://www.keycloak.org/server/update-compatibility) mô tả cơ chế kiểm tra tương thích và phân biệt rolling với recreate. Nếu release đang xét có công cụ này, dùng đúng binary, cấu hình và artifact cho hai phía, rồi đọc các giới hạn liên quan. Kết quả còn phải được đặt cạnh migration notes cụ thể của cặp phiên bản.

Không sao chép nguyên một lệnh từ tài liệu mới nhất vào release cũ mà chưa xác nhận có hỗ trợ. Không biến việc thiếu metadata hoặc lỗi kiểm tra thành kết luận “rolling được”.

Cần ghi chiến lược dự kiến ngay khi chọn đích: có thời gian dừng hay không, yêu cầu số node, thời gian drain, khả năng giữ phiên và chức năng nào được hỗ trợ trong giai đoạn trộn phiên bản. Nếu một ghi chú cụ thể loại trừ rolling cho thay đổi đang làm, kế hoạch phải phản ánh điều đó.

### 6.3. Theme, provider và công cụ triển khai

Kiểm tra artifact tùy chỉnh có phiên bản tương thích với đích hay cần sửa/build lại. Đối với theme, kiểm tra cả trang login, MFA, lỗi, reset mật khẩu và email. Một ảnh chụp trang đăng nhập chính không bao phủ đầy đủ các flow.

Với Operator hoặc nền tảng quản lý triển khai, xác minh phiên bản công cụ, tài nguyên cấu hình, strategy và image tùy chỉnh theo phạm vi hỗ trợ của nó. Không mặc định nâng Operator và nâng server là một thay đổi có thể hoán đổi thứ tự tùy ý.

Bản thân việc theme/provider nạp được chưa chứng minh ngữ nghĩa xác thực và phân quyền đúng. Các thành phần nằm trên đường danh tính cần phép thử chức năng và trường hợp từ chối.

### 6.4. Client và các bên tích hợp

Đọc tác động giao thức độc lập với ngôn ngữ ứng dụng:

| Bên liên quan | Những gì cần kiểm chứng khi chọn đích |
|---|---|
| OIDC client/API | Redirect, PKCE nếu dùng, token/refresh, issuer, audience, claim và logout |
| SAML SP/IdP | Metadata, chữ ký, mã hóa nếu dùng, định dạng danh tính và logout |
| MFA | Enrollment, challenge, recovery và hành vi flow theo tenant |
| LDAP/user federation | Tìm người dùng, mapping, đồng bộ, credential và quyền ghi nếu có |
| Identity broker | Liên kết tài khoản, first login, thuộc tính và phiên ở IdP nguồn |
| SMTP | Email xác minh, reset và template trong môi trường thử |
| Admin automation | Endpoint, representation, phân trang và quyền tối thiểu |
| Quan sát hệ thống | Health, metrics, logs và các cảnh báo phụ thuộc vào chúng |

Không yêu cầu mọi SDK hoặc thư viện client có cùng số phiên bản với server bằng suy luận thuần túy. Đối chiếu chính sách tương thích của từng thành phần và kiểm tra luồng thực tế. Chuẩn giao thức là nền tảng tương tác, nhưng cách triển khai và việc sửa lỗi vẫn có thể thay đổi những giả định ở client.

## 7. Đưa yêu cầu an ninh vào quyết định phiên bản

### 7.1. Đối chiếu advisory theo cấu hình thực tế

Với một advisory liên quan, ghi các bản bị ảnh hưởng, bản sửa được công bố, điều kiện khai thác đã biết và thành phần tổ chức sử dụng. Phân biệt thông tin chính thức với suy đoán từ tiêu đề CVE hoặc điểm số.

Đánh giá mức khẩn cấp cần kết hợp phạm vi ảnh hưởng và khả năng lộ ra thực tế. Chưa biết đủ điều kiện khai thác không chứng minh hệ thống an toàn; đó là một điểm cần điều tra hoặc xử lý thận trọng trong kế hoạch.

Mục tiêu của hồ sơ không phải chép toàn advisory, mà chỉ rõ vì sao ứng viên đích đáp ứng yêu cầu sửa lỗi và còn phụ thuộc hành động cấu hình nào.

### 7.2. Không giải quyết phép thử bằng cách bỏ bảo vệ

Sau nâng cấp, một request sai redirect hoặc thiếu thông tin bắt buộc có thể bị từ chối đúng hơn. Khi đó cần sửa tích hợp theo hành vi được hỗ trợ.

Nếu tài liệu có compatibility mode hoặc tùy chọn chuyển tiếp, chỉ sử dụng sau khi biết chính xác tác dụng, rủi ro, phạm vi và kế hoạch loại bỏ. Không gọi việc tắt kiểm tra là bằng chứng rằng nâng cấp không ảnh hưởng an ninh.

Các phép thử từ chối phải còn đạt: truy cập chéo tenant bị cấm, role thiếu bị cấm, redirect không hợp lệ bị cấm và automation không có quyền không được thực hiện thao tác nhạy cảm.

### 7.3. Lựa chọn tạm thời cần hạn và chủ sở hữu

Đôi khi một ứng viên sửa vấn đề khẩn cấp với ít thay đổi hơn là lựa chọn tạm thời hợp lý, trong khi ứng viên dài hạn cần sửa provider hoặc hạ tầng. Khi đó ghi rõ hai đợt và điều kiện hoàn tất từng đợt.

Đừng để “tạm thời” trở thành trạng thái không có người chịu trách nhiệm. Mọi ngoại lệ có ảnh hưởng an ninh cần ngày xem lại và tiêu chí kết thúc phù hợp quy trình của tổ chức.

## 8. Đánh giá khả năng quay lại trước khi chốt đích

Hướng dẫn nâng cấp cảnh báo schema sau nâng cấp không tương thích server cũ và không có cơ chế rollback thay đổi database chung; kế hoạch quay lại phải xét khôi phục installation và database đã sao lưu. Xem [Upgrading Guide: Preparing for an upgrade](https://www.keycloak.org/docs/latest/upgrading/index.html#_preparing_for_an_upgrade).

Vì vậy, “còn image cũ” chưa đủ để kết luận có rollback. Khi đánh giá ứng viên, cần biết điểm nào dữ liệu bắt đầu thay đổi, bản sao dùng để restore, bộ cấu hình/secret phù hợp và thời gian phục hồi đã đo.

Cũng cần xét dữ liệu phát sinh sau khi mở traffic: người dùng mới, mật khẩu đổi, role bị thu hồi và phiên mới. Restore điểm cũ có thể làm mất hoặc hồi sinh trạng thái ngoài ý định. Điều này ảnh hưởng cả việc chọn cửa sổ chuyển đổi lẫn tiêu chí chuyển sang phương án phục hồi.

Không tự thử server mới trên database production chỉ để xem có chạy được. Việc khởi động có thể là một bước có tác động dữ liệu; khả năng thử nghiệm phải được chuẩn bị trước trong môi trường phù hợp.

## 9. Ví dụ ra quyết định giữa ba ứng viên

Giả sử hệ thống nguồn S phục vụ nhiều tenant, có một theme riêng, federation LDAP và automation quản lý client. Nhóm có ba ứng viên A, B, C. Đây là ký hiệu giả định, không phải khuyến nghị cho một release cụ thể.

| Tiêu chí | A | B | C |
|---|---|---|---|
| Có bản sửa bắt buộc đã xác minh | Không | Có | Có |
| Database hiện tại phù hợp | Có | Có | Cần thay đổi thêm |
| Theme/provider sẵn sàng | Có | Cần cập nhật nhỏ đã có artifact | Chưa xác minh |
| Automation tương thích | Chưa thử | Đã xác định thay đổi quyền và phép thử | Chưa xác minh |
| Chiến lược cập nhật | Chưa xét | Đã xác minh theo cặp nguồn–đích | Chưa xét |
| Khả năng phục hồi | Có baseline | Cần diễn tập với backup set mới | Chưa thiết kế |

Phân tích:

1. A bị loại vì không đáp ứng điều kiện bản sửa, dù công sức có vẻ nhỏ.
2. B là ứng viên ưu tiên để diễn tập; chưa được coi là sẵn sàng production cho đến khi các điều kiện còn mở được đóng.
3. C có thể là mục tiêu tương lai, nhưng cần giải quyết thay đổi database và các điểm chưa biết. Không có căn cứ chọn C chỉ vì nó mới hơn.
4. Nếu diễn tập B thất bại ở tiêu chí bắt buộc, phải sửa hoặc đánh giá lại ứng viên; không đổi điều kiện thành công để giữ lịch.

Giả sử ghi chú migration cho B thay đổi quyền của thao tác quản trị mà automation đang dùng. Hành động cần có gồm xác định thao tác thật sự cần, cấu hình quyền tối thiểu theo cơ chế đích và thử cả trường hợp được phép lẫn bị từ chối. Cấp mọi quyền quản trị để job chạy lại sẽ làm sai mục tiêu phân quyền.

## 10. Hồ sơ chốt phiên bản có thể kiểm tra lại

### 10.1. Mẫu quyết định

Mẫu dưới đây mô tả cấu trúc hồ sơ, không phải schema của Keycloak hay một file cấu hình để nạp vào server:

```yaml
decisionId: identity-upgrade-example
source:
  distribution: "<ban-phan-phoi-dang-dung>"
  release: "<release-nguon-da-xac-minh>"
  deploymentInventoryRef: "<tham-chieu-inventory>"
target:
  release: "<release-dich-cu-the>"
  artifactDigestRef: "<digest-da-chot>"
  configurationRevision: "<revision-cau-hinh>"
  customArtifactsRef: "<theme-provider-tuong-thich>"
reason:
  mandatoryFixRef: "<advisory-hoac-loi-can-xu-ly>"
  lifecycleEvidenceRef: "<nguon-chinh-sach-phu-hop>"
path:
  transitionPlanRef: "<duong-nguon-den-dich>"
  updateStrategyEvidenceRef: "<bang-chung-chien-luoc-cap-nhat>"
validation:
  migrationImpactMatrixRef: "<cac-thay-doi-va-hanh-dong>"
  rehearsalReportRef: "<bao-cao-dien-tap>"
  recoveryEvidenceRef: "<bang-chung-phuc-hoi>"
  unresolvedMandatoryItems: []
review:
  ownersRef: "<chu-so-huu-he-thong-va-tich-hop>"
  reviewedAt: "<thoi-diem-doi-chieu>"
  reconsiderWhen: "<dieu-kien-phai-xem-lai>"
```

Chỉ đặt danh sách vấn đề bắt buộc thành rỗng khi đã có bằng chứng đóng từng vấn đề. Trong giai đoạn chuẩn bị, việc để lộ điểm chưa biết giúp quyết định chính xác hơn một hồ sơ có mọi ô “PASS” nhưng không có báo cáo.

### 10.2. Điều kiện đủ để chuyển sang chuẩn bị triển khai

Một quyết định đích có thể chuyển sang bước tiếp theo khi:

- Nguồn thực tế và đích cụ thể đã được nhận diện.
- Lý do chọn đích đáp ứng yêu cầu bắt buộc.
- Đã đọc và phân loại thay đổi trong toàn khoảng nguồn–đích.
- Các thành phần phụ thuộc có căn cứ tương thích và chủ sở hữu.
- Đường chuyển đổi, chiến lược cập nhật và giới hạn phiên đã rõ.
- Có artifact cố định để dùng lại đúng bộ đã diễn tập.
- Có tiêu chí kiểm chứng và phương án phục hồi thực hiện được.
- Không còn điểm chưa biết bắt buộc bị che bằng giả định.

Điều này chưa đồng nghĩa đã được phép triển khai production: còn phải hoàn thành các bước kiểm chứng, điều phối và phê duyệt vận hành theo quy trình đang dùng. Nó có nghĩa lựa chọn phiên bản đã đủ cụ thể để xây dựng và đánh giá kế hoạch thực thi.

### 10.3. Khi nào phải mở lại quyết định?

Đánh giá lại khi thay release/digest, provider, feature flags, database, topology hoặc có advisory mới ảnh hưởng phạm vi lựa chọn. Nếu dữ liệu production tăng mạnh hoặc xuất hiện một nhóm client khác với nhóm đã diễn tập, cũng cần xem bằng chứng còn đại diện không.

Không cần làm lại mọi phân tích vì một thay đổi không liên quan. Cần chỉ ra điều kiện nào bị tác động, cập nhật bằng chứng tương ứng và biết phần nào vẫn còn giá trị.

## 11. Bài tập áp dụng

Nhóm vận hành đề nghị nâng từ S lên T bằng cách đổi image tag. Họ đã đọc release notes của T, thử login một tài khoản và thấy health xanh. Kế hoạch còn có các đặc điểm:

- Chưa đọc migration changes của những release giữa S và T.
- Database không nằm trong bảng đã được nhóm đối chiếu cho T.
- Theme login được chép nguyên từ nguồn và chưa thử reset mật khẩu/MFA.
- Automation dùng một tài khoản quản trị rộng để tránh lỗi quyền.
- Kubernetes sẽ rollout từng pod nên nhóm kết luận không có downtime.
- Chỉ giữ image cũ, chưa diễn tập restore database.
- Trong giờ triển khai sẽ dùng tag mới nhất có sẵn.

**Yêu cầu:** nêu những điều còn thiếu trước khi chốt T và biến chúng thành hành động có thể kiểm tra.

**Hướng phân tích:**

1. Xác minh baseline nguồn, pin ứng viên T và artifact cụ thể; không dùng tag biến động cho kết quả đã thử.
2. Đọc toàn khoảng migration, phân loại từng thay đổi và xác định điều kiện áp dụng.
3. Đối chiếu database theo tài liệu release; giải quyết điểm chưa phù hợp trước khi xác nhận đích.
4. Chuẩn bị artifact theme/provider tương thích và thử các flow có liên quan.
5. Điều chỉnh automation theo quyền tối thiểu và kiểm tra thao tác bị cấm.
6. Xác minh rolling theo cặp phiên bản, cấu hình và giới hạn; chọn recreate nếu đó là chiến lược phù hợp.
7. Chuẩn bị bộ phục hồi gồm dữ liệu, phần mềm/cấu hình và phụ thuộc cần thiết, rồi đo diễn tập.
8. Mở rộng phép thử tới token, refresh, logout, tenant isolation, federation và hành vi an ninh liên quan các ghi chú.

Kết quả cần nộp là một hồ sơ chọn đích có căn cứ, một ma trận ảnh hưởng và các điều kiện còn mở. Một số release chỉ trở thành lựa chọn phù hợp sau khi sửa tích hợp hoặc hạ tầng; việc nhận diện sớm những điều kiện đó chính là giá trị của bước chọn phiên bản và đọc hướng dẫn nâng cấp.