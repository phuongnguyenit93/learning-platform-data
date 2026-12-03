# Hierarchical trust là gì

## Mục tiêu học tập

Sau khi học bài này, bạn có thể:

- Giải thích **hierarchical trust** (tin cậy theo thứ bậc/chuỗi ủy thác) và vai trò của **trust anchor**, **trust relationship**, **delegation** và **trust boundary** trong thiết kế hệ thống an toàn.
- Phân biệt **xác minh danh tính**, **xác nhận tính toàn vẹn/nguồn gốc**, **cấp quyền**, **vai trò quản trị** và mức tin cậy đối với từng quyết định; tránh xem “đã đáng tin ở cấp trên” là quyền vô hạn.
- Minh họa cơ chế **chain of trust** trong PKI/chứng chỉ, chuỗi khởi động đáng tin và trong quan hệ giữa identity provider, service và workload.
- Mô tả vì sao một chuỗi chỉ có giá trị khi **mỗi bước ủy thác được kiểm chứng, đúng phạm vi, còn hiệu lực và xuất phát từ trust anchor phù hợp**.
- Xác định nguy cơ giả mạo, ủy thác vượt phạm vi, nhầm đối tượng, cấu hình anchor sai, quyền kế thừa quá rộng, khóa bị lộ và **trust transitivity** bị suy diễn không hợp lệ.
- Xây dựng threat model, tiêu chí kiểm thử âm và checklist review kiến trúc trước khi triển khai.

## 1. Khái niệm hierarchical trust

**Hierarchical trust** là cách tổ chức quan hệ tin cậy thành các **mức hoặc chuỗi xác nhận có điểm xuất phát được chỉ định**, trong đó một thành phần được chấp nhận vì có bằng chứng hợp lệ nối nó với một nguồn tin cậy được cấu hình trước.

Ví dụ quen thuộc là trình duyệt kết nối HTTPS đến máy chủ: trình duyệt có danh sách các **chứng thư gốc tin cậy** (trust anchors), kiểm tra một đường chứng chỉ từ máy chủ qua các tổ chức cấp chứng chỉ trung gian đến một anchor phù hợp, rồi xác minh những điều kiện khác như tên máy chủ, thời hạn và mục đích sử dụng. Khi kiểm tra thành công, trình duyệt có cơ sở xác thực **máy chủ trong ngữ cảnh phiên TLS**, chứ không phải chứng minh mọi nội dung hay thao tác của máy chủ đều an toàn.

Trong kiến trúc ứng dụng, quan hệ tương tự có thể xuất hiện ở nhiều tầng: root of trust trong phần cứng → thành phần khởi động được xác minh → hệ điều hành → workload; tổ chức quản trị danh tính → issuer được chấp nhận → token của người dùng → service; hoặc quyền quản trị cấp tổ chức → quyền giới hạn ở một dự án → quyền thực hiện một thao tác. Tuy nhiên, các hệ thống này **không dùng cùng một thuật toán hay đồng nhất về bản chất**. Điều chung là có **quan hệ tin cậy được chứng minh và giới hạn**.

> **Thông điệp quan trọng:** Tin cậy theo thứ bậc không phải “ai ở trên đều có quyền mọi thứ ở dưới”. Đó là cách **chứng minh nguồn gốc và giới hạn của một sự tin cậy**, sau đó vẫn phải xác minh **hành động, tài nguyên và ngữ cảnh** theo chính sách.

### Hình dung đơn giản

Giả sử hệ thống chỉ tin issuer I phát token cho ứng dụng quản lý hóa đơn:

1. Hệ thống cấu hình **issuer I** và các khóa công khai/chứng thư tương ứng làm nguồn xác minh được chấp nhận.
2. Issuer I phát token có chữ ký cho người dùng A với `subject=A`, `audience=billing-api` và thời hạn xác định.
3. Billing API xác minh **chữ ký, issuer, audience, thời hạn và các điều kiện bắt buộc**.
4. API lấy metadata hóa đơn X từ nguồn server kiểm soát và kiểm tra **A được phép đọc X không**.
5. Chỉ khi có quyết định quyền hợp lệ, API mới đọc nội dung hoặc tạo capability tải.

Như vậy, token hợp lệ chỉ chứng minh một số thông tin được issuer phát hành và chấp nhận **trong phạm vi kiểm tra**. Nó **không tự cấp** quyền đọc mọi hóa đơn, kể cả khi issuer được coi là “cấp cao” trong sơ đồ.

## 2. Các thành phần của một quan hệ tin cậy có thứ bậc

| Thành phần | Vai trò | Câu hỏi review |
| --- | --- | --- |
| **Trust anchor** | Nguồn tin cậy xuất phát mà hệ thống chấp nhận theo cấu hình hoặc cơ chế bảo vệ | Vì sao anchor này được chấp nhận? Ai được thay đổi? |
| **Subject / entity** | Thành phần cần được xác minh: server, workload, firmware, người dùng, khóa | Danh tính đang được khẳng định chính xác là gì? |
| **Issuer / attester / delegator** | Chủ thể ký, xác nhận hoặc ủy thác cho thành phần khác | Có bằng chứng chủ thể này được phép xác nhận loại thông tin ấy không? |
| **Credential / attestation** | Chứng chỉ, token, chữ ký, kết quả đo đạc, quyền được ủy quyền | Bằng chứng có toàn vẹn, còn hạn và đúng đối tượng không? |
| **Trust chain / path** | Chuỗi quan hệ được kiểm tra đến anchor được chấp nhận | Có mắt xích thiếu hoặc vượt phạm vi ủy thác không? |
| **Scope / constraints** | Giới hạn mục đích, danh tính, đối tượng, hành động, thời hạn | Có giới hạn được duy trì qua mọi bước không? |
| **Relying party** | Thành phần quyết định tin bằng chứng và hành động theo nó | Có kiểm tra đúng ngữ cảnh và chính sách cục bộ không? |
| **Trust boundary** | Nơi thông tin/đặc quyền đi từ vùng ít tin sang vùng đòi hỏi xác minh | Ai kiểm tra và dữ liệu nào không thể được tin chỉ vì đi qua boundary? |
| **Revocation / lifecycle** | Cách vô hiệu hóa hoặc thay đổi quan hệ tin cậy | Khóa/token/quyền bị thu hồi có tiếp tục được dùng không? |

**Không nên nhầm quan hệ tin cậy với sơ đồ tổ chức.** Một quản trị viên cấp cao có thể sở hữu quyền quản trị tenant nhưng không mặc nhiên có quyền lấy khóa ký hoặc thay chính sách hạ tầng. Một CA được tin cậy để cấp chứng chỉ TLS không mặc nhiên có quyền phê duyệt chuyển tiền.

### “Trust” có nhiều nghĩa khác nhau

Cần ghi rõ **đang tin điều gì**:

- **Identity trust:** có bằng chứng đúng về danh tính của một chủ thể.
- **Integrity trust:** một thành phần hoặc dữ liệu không bị thay đổi trái phép so với giá trị được kỳ vọng.
- **Delegation trust:** chủ thể được phép cấp một loại quyền hoặc khẳng định trong phạm vi nhất định.
- **Operational trust:** có kỳ vọng vào cách một dịch vụ vận hành, nhưng cần kiểm tra và giám sát thay vì mặc nhiên coi là không thể bị lỗi.
- **Authorization decision:** hành động trên tài nguyên có được phép theo chính sách hay không.

Chỉ một mệnh đề “Service X đáng tin” là **quá mơ hồ** để dùng làm quyết định kiến trúc. Nên viết: “Chấp nhận token do issuer I ký, với audience là billing-api, thời hạn hợp lệ; quyền đọc hóa đơn vẫn phải được đánh giá tại API”.

## 3. Sơ đồ chain of trust và điểm giới hạn

Ví dụ một chuỗi chứng chỉ đơn giản:

```mermaid
flowchart TD
    A["Trust anchor: Root CA được cấu hình"] -->|"Cấp/ủy quyền có ràng buộc"| B["Intermediate CA"]
    B -->|"Ký chứng chỉ máy chủ"| C["Leaf certificate cho api.example.test"]
    C -->|"Máy chủ chứng minh sở hữu khóa riêng"| D["TLS endpoint"]
    D -->|"Ứng dụng vẫn phải xác thực/phân quyền"| E["Thao tác nghiệp vụ"]
    P["Relying party / client"] -->|"Kiểm chứng đường chứng chỉ + hostname + mục đích + thời hạn"| C
    P -.->|"Quy tắc bảo mật riêng"| E
```

Hình vẽ diễn tả một **đường chứng minh**, không có nghĩa rằng sự tin cậy được truyền vô điều kiện từ Root CA sang mọi hành động trong ứng dụng.

Để một đường tin cậy có ý nghĩa, hệ thống thường cần chứng minh:

1. **Anchor được chọn đúng:** không tin một CA/issuer bất kỳ do input không đáng tin chỉ định.
2. **Liên kết được xác thực:** chữ ký, quan hệ issuer–subject, khóa, thuật toán và các kiểm tra liên quan hợp lệ.
3. **Mỗi nút có thẩm quyền phù hợp:** trung gian được phép ký/chứng nhận loại đối tượng đó; giới hạn không bị vượt.
4. **Tên và mục đích khớp:** chứng chỉ cho máy chủ A không được tùy ý dùng làm danh tính máy chủ B.
5. **Đường còn hiệu lực:** thời hạn, thu hồi và chính sách cập nhật được xem xét theo yêu cầu.
6. **Đích tin cậy thực hiện đúng chính sách:** một chứng minh danh tính thành công chưa thay thế việc kiểm tra quyền trên tài nguyên.

Có thể diễn đạt nguyên tắc:

```text
Chấp nhận bằng chứng = anchor được chấp nhận
                      AND mọi liên kết được xác minh
                      AND đúng subject/mục đích/scope
                      AND đáp ứng điều kiện hiệu lực
                      AND phù hợp chính sách của bên xác minh

Cho phép thao tác = chấp nhận bằng chứng cần thiết
                    AND quyền trên đúng action/resource/context
                    AND trạng thái tài nguyên hợp lệ
```

Đây là công thức **khái niệm**, không phải thuật toán thay thế thư viện TLS hoặc bộ kiểm tra chứng chỉ được thẩm định.

## 4. Ví dụ 1: PKI, chứng chỉ và cấp tin cậy qua CA

**Public Key Infrastructure (PKI)** là ví dụ điển hình của trust hierarchy. Trong chuỗi chứng chỉ TLS thông dụng:

- **Root CA:** chứng chỉ gốc được relying party chấp nhận làm trust anchor qua kho tin cậy/chính sách.
- **Intermediate CA:** chứng chỉ trung gian được CA cấp trên ký, thường có ràng buộc cho phép ký chứng chỉ cấp dưới.
- **End-entity/leaf certificate:** chứng chỉ của máy chủ hoặc workload; thể hiện khóa công khai và danh tính được xác nhận trong giới hạn sử dụng.
- **Relying party:** trình duyệt, proxy hoặc dịch vụ cần xác minh chứng chỉ.

### Điều gì thực sự được xác minh?

Khi gọi `https://api.example.test`, client cần sử dụng **bộ kiểm tra TLS/chứng chỉ đáng tin cậy** và bảo đảm:

- Chứng chỉ máy chủ khớp tên được yêu cầu (ví dụ tên trong Subject Alternative Name).
- Chuỗi chứng chỉ có đường hợp lệ đến **trust anchor phù hợp**.
- Chữ ký, thuật toán, thời hạn, mục đích sử dụng và các ràng buộc của chứng chỉ được kiểm tra.
- Chính sách liên quan đến trạng thái thu hồi được áp dụng theo bối cảnh và khả năng hệ thống.
- Endpoint chứng minh sở hữu khóa riêng phù hợp trong quá trình TLS handshake.

**Chứng chỉ hợp lệ không chứng minh API có phân quyền đúng.** Kẻ tấn công sở hữu một máy chủ hợp lệ được cấp chứng chỉ cho domain riêng vẫn không vì thế trở thành backend hợp lệ của tổ chức khác.

### Các sai lầm thường gặp

| Sai lầm | Hậu quả | Cách nghĩ đúng |
| --- | --- | --- |
| Tắt xác minh chứng chỉ vì “mạng nội bộ” | Có thể kết nối tới endpoint giả mạo | Xác minh danh tính dịch vụ trong môi trường nội bộ phù hợp |
| Chấp nhận chứng chỉ bất kỳ do client gửi làm root | Đổi trust anchor theo input không đáng tin | Chỉ dùng trust store/chính sách được quản trị |
| Có chứng chỉ từ CA được tin thì tự động là admin | Nhầm identity trust với authorization | Kiểm tra action/resource/role độc lập |
| Không kiểm tra hostname hoặc mục đích | Chứng chỉ đúng chữ ký nhưng sai đối tượng | Kiểm tra tên/usage theo giao thức |
| Cho intermediate quyền quá rộng | Một khóa bị lộ có thể cấp nhiều danh tính ngoài dự kiến | Giới hạn thẩm quyền, vòng đời và cấp phát |
| Không có kế hoạch thay/thu hồi khóa | Tiếp tục tin credential đã bị lộ/hết hạn | Quản lý rotation, revocation và diễn tập thay thế |

PKI có thể là một **đồ thị các đường chứng chỉ**, không phải lúc nào cũng là cây duy nhất; nhiều trust anchor, cross-signing và các quy tắc path building có thể tồn tại. Khi học nguyên tắc, ta thường dùng mô hình root → intermediate → leaf để dễ giải thích, nhưng không được suy ra mọi deployment thực tế bắt buộc có đúng một gốc hay một đường duy nhất.

## 5. Ví dụ 2: Root of trust và chuỗi khởi động có xác minh

Trong bảo mật nền tảng, **root of trust** có thể là khóa, mã khởi đầu hoặc chức năng được bảo vệ bởi phần cứng/firmware và dùng để tạo cơ sở xác minh các thành phần tiếp theo.

Một mô hình *verified boot*:

```mermaid
flowchart TD
    H["Root of trust: phần cứng/firmware và key được bảo vệ"] --> F{"Xác minh firmware bước kế tiếp"}
    F -->|"Hợp lệ"| B["Bootloader được chấp nhận"]
    F -->|"Không hợp lệ"| X["Dừng hoặc chuyển chế độ phục hồi có kiểm soát"]
    B --> K{"Xác minh kernel / boot components"}
    K -->|"Hợp lệ"| OS["OS khởi động với thành phần được chấp nhận"]
    K -->|"Không hợp lệ"| X
    OS --> W["Workload / dịch vụ"]
    W -.->|"Vẫn phải có"| A["Runtime authn/authz, isolation, update"]
```

Trong mô hình này, **mỗi bước có trách nhiệm xác minh bước tiếp theo** theo chính sách. Tuy nhiên:

- **Secure Boot/verified boot** có thể ngăn thành phần khởi động không được chấp nhận theo một tập quy tắc, nhưng không đảm bảo mọi ứng dụng chạy sau đó không có lỗ hổng.
- **Measured boot** thu thập bằng chứng đo đạc; một số kiến trúc dùng chúng cho **attestation**, không nhất thiết chủ động chặn mọi thành phần lúc khởi động.
- **Remote attestation** chỉ đáng tin khi bên xác minh kiểm tra bằng chứng đến từ nguồn phù hợp, trạng thái/measurement được chấp nhận, độ mới và các giới hạn liên quan.
- Một root of trust bị thay sai hoặc chính sách chấp nhận quá rộng có thể làm suy yếu cả chuỗi.

**Bài học kiến trúc:** anchor càng có sức ảnh hưởng, việc bảo vệ khóa, chính sách cập nhật, recovery và quyền quản trị anchor càng quan trọng. Một mắt xích yếu có thể khiến kết quả tin cậy ở các tầng sau không còn ý nghĩa.

## 6. Ví dụ 3: Danh tính và ủy thác trong microservices

Một hệ thống SaaS có thể sử dụng identity provider (IdP), API, policy service, worker và storage. Đường đi tin cậy gồm nhiều loại bằng chứng và **không phải một chuỗi “service A tin service B nên tất cả tin nhau”**.

```mermaid
sequenceDiagram
    actor U as Người dùng A
    participant IDP as Identity Provider
    participant API as Billing API
    participant PDP as Policy Service
    participant DB as Metadata DB
    participant S as Private Storage
    U->>IDP: Đăng nhập
    IDP-->>U: Token có issuer/audience/expiry
    U->>API: GET /invoices/B1 + token
    API->>API: Xác minh token và danh tính
    API->>DB: Đọc tenant/owner/state của B1
    DB-->>API: B1 thuộc tenant B
    API->>PDP: authorize(A, invoice:read, B1, tenant B)
    PDP-->>API: DENY
    API-->>U: Không trả bytes hoặc link tải
    Note over API,S: Storage không được dùng để cấp dữ liệu B1
```

Trong ví dụ, **IdP chỉ là nguồn xác nhận danh tính/claims theo hợp đồng**. Billing API là bên nhận bằng chứng và quyết định gọi policy. Policy service là nguồn quyết định quyền theo quy tắc đã triển khai. Storage có thể tin danh tính máy của API để nhận lệnh trong phạm vi IAM, nhưng không được hiểu quyền máy là quyền vô hạn của người dùng cuối.

### Những ranh giới phải xác định rõ

1. **Client → API:** mọi header, body, `tenantId` hoặc `role` do client tự khai là dữ liệu chưa đáng tin; token phải được xác minh đúng ngữ cảnh.
2. **API → IdP/JWKS:** nguồn khóa và thông tin issuer phải được cấu hình tin cậy; không lấy endpoint khóa từ input thiếu kiểm soát.
3. **API → Policy:** quyết định `ALLOW` phải gắn với request và resource cụ thể; timeout/giá trị lạ không được trở thành quyền.
4. **API → Metadata:** tenant, owner, trạng thái phải có nguồn server có thẩm quyền; không dùng object metadata do client tự điền làm bằng chứng quyền.
5. **API/Worker → Storage:** workload identity có quyền nhỏ nhất, tách quyền khi cần; file/URL phát ra phải đúng scope.
6. **Queue → Worker:** event là dữ liệu đầu vào; job scope và quyền phải có bằng chứng/nguồn tin cậy, không tin cờ `approved=true` bất kỳ.

### Không nhầm “service tin được” với “request tin được”

Một service đã xác thực bằng mTLS chỉ chứng minh danh tính workload trong ngữ cảnh kết nối. Nếu service đó chuyển tiếp yêu cầu từ người dùng, bên nhận còn phải biết **ai là người yêu cầu, hành động nào được ủy nhiệm, dữ liệu nào đã được kiểm tra**. Không được mặc định mọi request từ service đã biết là có đầy đủ quyền người dùng.

## 7. Trust hierarchy không đồng nghĩa cấp bậc đặc quyền

Những cụm từ “cấp trên”, “trusted”, “root”, “admin” dễ dẫn tới suy diễn sai. Cần tách bạch:

- **Tin nguồn xác nhận:** IdP I có thẩm quyền phát token cho ứng dụng.
- **Tin danh tính workload:** service A đã được xác thực với danh tính `invoice-exporter`.
- **Tin chính sách:** policy P là nguồn quyết định hành động trên tài liệu trong tenant xác định.
- **Cho phép thao tác:** quyền `invoice:export` trên đúng hóa đơn và trạng thái hiệu lực.
- **Quyền quản trị:** khả năng cấu hình policy, quản lý khóa hoặc xử lý sự cố, thường cần phê duyệt và audit riêng.

Không có quy tắc tổng quát rằng một “admin ở cấp cao hơn” được đọc mọi bí mật. Trong một số hệ thống, **quản trị hạ tầng và quyền đọc dữ liệu khách hàng được tách biệt có chủ đích**; cơ chế break-glass có thể là ngoại lệ được giám sát, không phải quyền thường trực.

### Ví dụ giới hạn ủy thác

Một tenant admin có thể được phép:

- Mời người dùng vào tenant A.
- Cấp vai trò xem hóa đơn **của tenant A** trong phạm vi chính sách.
- Thu hồi quyền đã cấp trong tenant A.

Họ **không nên tự động**:

- Cấp quyền đọc hóa đơn của tenant B.
- Tự tạo một policy mới cho phép mọi người đọc storage toàn hệ thống.
- Truy cập khóa ký của identity provider hoặc thay trust anchor của production.
- Cấp cho người khác một quyền vượt quá phạm vi họ được phép ủy thác.

**Quyền được ủy thác phải có biên**: ai ủy thác, quyền gì, tài sản nào, thời hạn nào và người nhận có được ủy thác tiếp không.

## 8. Nguyên tắc không suy diễn tính bắc cầu của trust

Trong toán học, một quan hệ có tính bắc cầu khi A liên hệ với B, B liên hệ với C thì A liên hệ với C. **Quan hệ tin cậy bảo mật không được giả định có tính bắc cầu chung**, trừ khi giao thức/chính sách định nghĩa rõ điều đó và mọi điều kiện được xác minh.

Ví dụ:

- API **tin** IdP về chữ ký token.
- IdP **tin** người dùng A đã đăng nhập.
- Không suy ra API phải **cho phép** A truy cập mọi hóa đơn.

Tương tự:

- API tin worker có danh tính máy hợp lệ.
- Worker tin event do queue chuyển đến.
- Không suy ra mọi `documentId` nằm trong event đều được phép đọc.

### Quy tắc giảm tin cậy ngầm

```text
Sự kiện: A xác minh được B là workload hợp lệ.
KHÔNG suy ra: B có quyền thực hiện mọi action trên mọi resource.

Sự kiện: B có thể phát một assertion đã ký về người dùng C.
KHÔNG suy ra: C được phép làm mọi việc tại relying party A.

Sự kiện: một request đã được kiểm tra ở gateway.
KHÔNG suy ra: worker/storage ở đường khác được bỏ guard.
```

Để kết luận một hành động hợp lệ, phải kiểm tra **đủ bằng chứng và chính sách của chính hành động đó**. Đây là điểm nối giữa hierarchical trust với **complete mediation** và **non-bypassability**.

## 9. Các mô hình phân cấp tin cậy trong thiết kế hệ thống

| Mô hình | Trust anchor / nguồn thẩm quyền | Mắt xích cần xác minh | Rủi ro đặc trưng |
| --- | --- | --- | --- |
| PKI TLS | Root/intermediate trust policy của relying party | Chữ ký, CA path, hostname, purpose, expiry, revocation | CA/khóa bị lộ, tên sai, trust store bị sửa |
| Verified boot | Root of trust và chính sách boot | Firmware/bootloader/kernel đúng phiên bản, chữ ký/measurement | Firmware hoặc recovery path bị yếu |
| Workload identity | Issuer/CA/attestation được cấu hình | Service identity, audience, scope, kênh và hiệu lực | Token replay, danh tính máy quá rộng |
| Token delegation | Issuer và chính sách ủy thác | Actor, subject, audience, action, resource, expiry | Delegation không giới hạn hoặc nhầm chủ thể |
| Tổ chức/tenant | Policy phân quyền của tổ chức | Quyền tenant admin, phạm vi cấp quyền cho user | Cross-tenant privilege escalation |
| Artifact supply chain | Key/identity của signer, nguồn provenance được chọn | Artifact digest, chữ ký, nguồn build, policy accept | Tin artifact chỉ vì có chữ ký bất kỳ |
| Service-to-service | Danh tính và policy của từng dịch vụ | Caller identity và quyền request | Confused deputy, tin nguồn nội bộ vô điều kiện |

Một kiến trúc thường chứa **nhiều chuỗi tin cậy đan xen**, không phải một cây chung duy nhất. Ví dụ user token hợp lệ, workload certificate hợp lệ và storage IAM hợp lệ là **ba bằng chứng với mục tiêu khác nhau**.

## 10. Các mối đe dọa thường gặp

### 10.1. Trust anchor bị thay đổi ngoài ý muốn

Nếu client đọc danh sách root CA hoặc JWKS issuer từ cấu hình do attacker kiểm soát, chữ ký “hợp lệ” có thể chỉ là chữ ký của chính attacker. Cần bảo vệ nguồn cấu hình, đường cập nhật, quyền quản trị và xác thực danh tính của nguồn khóa.

### 10.2. Ủy thác vượt phạm vi

Intermediate CA hoặc tenant admin được cấp quyền rộng hơn nhu cầu; một khóa hoặc account bị chiếm có thể phát những quyền/khẳng định không phù hợp. Cần giới hạn `scope`, đối tượng, mục đích, thời gian và quyền ủy thác tiếp.

### 10.3. Nhầm đối tượng/audience

Token ký hợp lệ cho service A được đem dùng tại service B. Nếu B chỉ kiểm tra chữ ký mà bỏ `audience` hoặc issuer phù hợp, token có thể bị chấp nhận sai mục đích.

### 10.4. Tin kết quả quá hạn

Một credential đã hết hạn hoặc role bị thu hồi nhưng cache vẫn giữ `ALLOW`. Cần định nghĩa hiệu lực, TTL/invalidation, thủ tục thay khóa và xử lý thu hồi phù hợp mức rủi ro.

### 10.5. Đường đi vòng qua điểm kiểm soát

Gateway xác minh token, nhưng GraphQL resolver hoặc worker có thể truy cập storage trực tiếp. Dù “chain of trust” tại gateway đúng, hệ thống vẫn thất bại ở **complete mediation** vì đường khác không thực thi quyền tương đương.

### 10.6. Confused deputy qua workload được tin

Một user không có quyền trên tài liệu B gửi job có `documentId=B` cho một worker có quyền máy toàn hệ thống. Worker là workload hợp lệ, nhưng **nguồn yêu cầu và phạm vi hành động chưa hợp lệ**. Việc tin workload không có nghĩa tin mọi request mà nó nhận.

### 10.7. Điểm cấp cao có blast radius lớn

Một root signing key, policy admin hoặc service account toàn quyền có thể tác động nhiều chủ thể. Khi thiết kế phân cấp, cần giảm quyền, tách nhiệm vụ, bảo vệ thay đổi, xoay khóa và giám sát những điểm có sức ảnh hưởng rộng.

## 11. Thiết kế trust boundary theo bước

Với một luồng nhạy cảm, hãy đi qua các câu hỏi:

1. **Ai đang yêu cầu?** Đâu là danh tính đã xác minh; đâu chỉ là dữ liệu người gọi tự khai?
2. **Ai được phép xác nhận danh tính đó?** Chỉ issuer/CA/anchor nào được chấp nhận và qua kênh nào?
3. **Bằng chứng khớp ngữ cảnh không?** Subject, audience, purpose, scope, TTL, môi trường và tenant có phù hợp?
4. **Ai có thẩm quyền quyết định quyền?** Policy source và metadata tài nguyên do thành phần nào quản lý?
5. **Quyền cụ thể nào đang được yêu cầu?** Tách read, export, write, share, delete, admin.
6. **Đường nào thi hành quyết định?** REST, GraphQL, signed URL, worker, queue hoặc admin API.
7. **Nếu kiểm chứng lỗi thì sao?** Có nhánh fail open, fallback bỏ bảo mật hoặc dùng ALLOW cũ?
8. **Khi quyền thay đổi thì sao?** Token/URL/job đã cấp sống bao lâu và điều kiện thu hồi là gì?
9. **Điểm chung bị chiếm có hậu quả gì?** Một khóa, issuer, worker hoặc admin role tác động tới bao nhiêu tenant?
10. **Bằng chứng kiểm thử là gì?** Có test âm cho sai issuer, audience, scope, tenant và đường bypass không?

### ADR mẫu cho trust boundary

```yaml
# Tài liệu quyết định minh họa, không phải file cấu hình chạy thật.
decision_id: ADR-TRUST-001
title: verify-token-and-object-authorization
status: proposed
trust_anchor:
  - approved-identity-issuer
accepted_evidence:
  - verified-signature
  - expected-issuer
  - expected-audience
  - valid-time-window
authorization:
  - require-object-level-policy-for-each-sensitive-action
  - bind-request-to-server-controlled-tenant-and-resource
failure_mode:
  - reject-or-temporarily-fail-when-verification-unavailable
delegation:
  - no-implicit-admin-or-cross-tenant-delegation
verification:
  - invalid-issuer-rejected
  - wrong-audience-rejected
  - cross-tenant-read-rejected
  - policy-timeout-produces-no-content
residual_risk:
  - issuer-key-compromise-and-revocation-handling
owner: identity-and-billing-teams
```

ADR giúp một reviewer độc lập biết **điều được tin, lý do, phạm vi và cách chứng minh**. Nó không thay thế code, cấu hình và kiểm thử thực tế.

## 12. Mã giả: xác minh bằng chứng rồi mới cấp quyền

Không nên tự viết thuật toán kiểm tra chữ ký hoặc X.509/JWT trong production. Ví dụ dưới đây cố ý dùng một **verifier đã được thẩm định** như một dependency và chỉ minh họa cách nối kết quả với phân quyền nghiệp vụ.

```python
from dataclasses import dataclass
from enum import Enum


class Decision(Enum):
    ALLOW = "allow"
    DENY = "deny"
    INDETERMINATE = "indeterminate"


@dataclass(frozen=True)
class VerifiedIdentity:
    subject: str
    issuer: str
    audience: str


def read_invoice(raw_token, invoice_id, verifier, repo, authorizer, storage):
    # Verifier chịu trách nhiệm xác minh chữ ký, issuer, audience,
    # thời hạn và các điều kiện cần thiết từ trust configuration.
    # Không tin claims chưa xác minh.
    try:
        identity = verifier.verify(
            raw_token,
            expected_issuer="approved-idp",
            expected_audience="billing-api",
        )
    except VerificationError:
        raise Unauthorized()
    except VerificationUnavailable:
        raise SecurityDependencyUnavailable()

    if not isinstance(identity, VerifiedIdentity):
        raise Unauthorized()

    invoice = repo.get_authoritative_metadata(invoice_id)
    if invoice is None:
        raise NotFoundOrForbidden()

    try:
        decision = authorizer.evaluate(
            principal=identity.subject,
            action="invoice:read",
            resource=invoice.id,
            tenant=invoice.tenant_id,
        )
    except AuthorizationUnavailable:
        raise SecurityDependencyUnavailable()

    if decision is Decision.DENY:
        raise NotFoundOrForbidden()
    if decision is not Decision.ALLOW:
        raise SecurityDependencyUnavailable()

    # Storage identity vẫn cần được giới hạn theo nhiệm vụ.
    # Production phải xử lý nhất quán/TOCTOU giữa check và read.
    return storage.read_scoped(invoice.storage_key, invoice.version)
```

**Lưu ý:** `VerificationError`, `VerificationUnavailable`, `AuthorizationUnavailable` và các phương thức là giả định để diễn giải ý tưởng. Mã chưa đủ cho production, chưa xử lý mọi exception, truyền thông tin audit, giới hạn response hoặc consistency. **Chỉ sự kiện xác minh thành công không mở quyền đọc**; bước authorizer còn kiểm tra đối tượng của hành động.

### Phản ví dụ: suy diễn tin cậy sai

```python
# PHẢN VÍ DỤ: KHÔNG dùng trong hệ thống thật.
def unsafe_download(request, storage):
    # Sai: client có thể tự đưa tenant hoặc role vào request.
    # Sai: "đã qua gateway" bị xem là quyền đọc mọi object.
    if request.headers.get("X-From-Trusted-Gateway") == "yes":
        return storage.read(request.query["invoice_id"])
    raise Forbidden()
```

Nếu origin có đường khác tới backend hoặc gateway chỉ xác thực nhưng không phân quyền, một chủ thể có thể đọc tài nguyên trái quyền. Kể cả gateway thực sự đã xác thực, **header “trusted” không gắn với quyền theo hóa đơn và hành động**. Cần một danh tính được xác minh tại ranh giới phù hợp và object-level authorization.

## 13. Mối quan hệ với zero trust và những nguyên tắc secure design khác

“Hierarchical trust” đôi khi bị hiểu nhầm là “càng ở mạng nội bộ/cấp cao càng được tin vô điều kiện”. Điều này **không phù hợp** với tư duy **zero trust**, trong đó vị trí mạng hoặc một lần kiểm tra trước đó không tự động là bằng chứng cho mọi hành động tiếp theo.

Hai cách tiếp cận có thể bổ trợ nhau:

- **Hierarchical trust:** chỉ rõ nguồn/chứng cứ nào được chấp nhận và cách kiểm tra một chuỗi ủy thác.
- **Zero trust:** mỗi yêu cầu truy cập phải được đánh giá dựa trên danh tính, quyền, ngữ cảnh và chính sách áp dụng; không có quyền mặc định chỉ vì vị trí.
- **Least privilege:** ngay cả thành phần được tin cậy cũng chỉ có quyền tối thiểu theo nhiệm vụ.
- **Complete mediation:** mọi đường thao tác nhạy cảm đều được kiểm soát, không chỉ điểm đầu chuỗi.
- **Non-bypassability:** đường alternate route không được né kiểm soát vì sử dụng một thành phần “trusted”.
- **Defense in depth:** ngoài xác minh nguồn gốc còn có IAM, network isolation, ranh giới dữ liệu và audit.
- **Fail secure:** khi mắt xích tin cậy hoặc kiểm chứng lỗi, không tự chuyển thành ALLOW.
- **Open design:** có thể mô tả rõ chuỗi tin cậy để người độc lập review; bí mật cần giữ là khóa/credential thực, không phải cơ chế xác minh.

**Ví dụ dễ nhớ:** “Token do issuer tin cậy ký” giải quyết một phần **xác thực**; “A có quyền đọc hóa đơn B không” là bài toán **phân quyền**; “worker xuất ZIP có thể bỏ qua kiểm tra không” là **non-bypassability**; “nếu worker bị chiếm có đọc toàn bucket không” là **least privilege/defense in depth**.

## 14. Kiểm thử chuỗi tin cậy và các giả định

Một ma trận kiểm thử nên bắt đầu với **bằng chứng cần kiểm tra**, sau đó thử các điều kiện làm bằng chứng không còn hợp lệ.

| Mã | Điều kiện kiểm thử | Kết quả mong đợi | Lớp bằng chứng |
| --- | --- | --- | --- |
| T01 | Chứng chỉ/token hợp lệ, đúng issuer và audience | Xác minh danh tính theo hợp đồng | Verifier integration |
| T02 | Token sai chữ ký hoặc issuer không được cấu hình | Không tạo verified identity | Verifier + API |
| T03 | Token hợp lệ nhưng sai audience | Bị từ chối ở service hiện tại | API + auth trace |
| T04 | Token hết hạn, chưa tới hạn hoặc bị thu hồi theo chính sách | Không tiếp tục quyền đã hết hiệu lực | Verifier + lifecycle |
| T05 | Chuỗi chứng chỉ thiếu intermediate/hỏng chữ ký | TLS/path validation thất bại theo cấu hình | TLS client test |
| T06 | Chứng chỉ hợp lệ nhưng hostname không khớp | Không chấp nhận endpoint sai tên | TLS hostname validation |
| T07 | Token của tenant A đúng chữ ký nhưng yêu cầu hóa đơn B | Không trả bytes/URL của B | API + storage |
| T08 | Admin A cố ủy thác quyền trên tenant B | Không tạo grant vượt phạm vi | Policy/ACL + audit |
| T09 | Worker nhận job sai scope hoặc cờ approved không nguồn tin cậy | Không thực thi thao tác trái quyền | Job store + worker + storage |
| T10 | Issuer/JWKS không sẵn sàng | Không chấp nhận token chưa được xác minh bằng fallback không an toàn | Fault injection |
| T11 | Policy service timeout | Không tạo ALLOW mới hay artifact trái quyền | API + queue + storage |
| T12 | Thu hồi role khi job đang chờ | Tuân chính sách hiệu lực được định nghĩa | Job + policy + artifact |
| T13 | Đổi trust anchor hoặc key rotation | Key được chọn đúng và key cũ hết hiệu lực theo quy trình | Config + integration |
| T14 | Direct origin hoặc GraphQL route thiếu guard | Bị chặn hoặc có enforcement tương đương | Alternate-route test |

Không phải ứng dụng nào cũng có PKI riêng hoặc verified boot; chỉ chọn những hàng **liên quan kiến trúc thật**. Với trường hợp chưa thử, ghi `UNKNOWN` thay vì coi “có thư viện” hoặc “có root CA” là bằng chứng đủ.

### Given–When–Then minh họa

```text
Given: Billing API chỉ chấp nhận issuer I và audience billing-api.
When: Client gửi token có chữ ký hợp lệ nhưng audience là service khác.
Then: API không chấp nhận token làm danh tính cho yêu cầu này.

Given: A thuộc tenant A có token hợp lệ.
And: Hóa đơn B1 thuộc tenant B, A không có quyền đọc.
When: A gọi GET /invoices/B1.
Then: Không trả nội dung hoặc URL ký có hiệu lực của B1.

Given: Worker nhận một event từ queue có document ID ngoài scope job.
When: Worker kiểm tra trạng thái và phạm vi job.
Then: Không dùng machine identity để đọc tài liệu ngoài phạm vi.

Given: Policy service không phản hồi.
When: API xử lý yêu cầu nhạy cảm.
Then: Không mặc định ALLOW và không sinh artifact có thể tải.
```

## 15. Quy trình thiết kế và review trust hierarchy

### Bước 1 — Xác định chủ thể và tài sản

Liệt kê người dùng, workload, service quản trị, CA/issuer, key, token, dữ liệu khách hàng và chức năng nhạy cảm. Ghi cụ thể **ai cần tin điều gì** và **tại sao**.

### Bước 2 — Chọn nguồn thẩm quyền đáng tin

Trust anchor nào được chấp nhận, ai quản trị nó, cập nhật khóa như thế nào và kiểm soát nào ngăn thay anchor trái phép? Không để endpoint, issuer hoặc key do client tự khai quyết định nguồn tin.

### Bước 3 — Vẽ chuỗi và ranh giới

Vẽ đường bằng chứng từ anchor đến subject và đường thực hiện từ client đến tài sản. Đánh dấu **nơi xác minh** và **nơi dữ liệu trở thành có thẩm quyền**, không chỉ vẽ quan hệ service gọi nhau.

### Bước 4 — Xác định giới hạn tại mỗi bước

Ghi issuer, audience, subject, action, resource, tenant, scope, thời hạn và điều kiện ủy thác tiếp. Nếu một bước không truyền đủ thông tin, không tự suy ra quyền ở bước sau.

### Bước 5 — Thiết kế nhánh từ chối và lỗi

Khi chữ ký không hợp lệ, chain không xác minh được, key thiếu, token sai audience hoặc policy service timeout, hành động phải dừng ở điểm kiểm soát phù hợp. Tránh `skip_verify=true` hoặc `allow_on_error` trong môi trường production.

### Bước 6 — Giới hạn các điểm đặc quyền lớn

Tách nhiệm vụ của root/admin/issuer, bảo vệ khóa và thay đổi cấu hình, giới hạn quyền của service account, audit các thao tác ảnh hưởng nhiều tenant. Lên phương án rotation, revocation và khôi phục an toàn.

### Bước 7 — Viết test âm và kiểm tra tác dụng phụ

Test không chỉ phản hồi HTTP mà cả quyền IAM, DB, queue, URL ký và dữ liệu được trả ở storage. Nếu API trả lỗi nhưng worker đã tạo bản xuất trái quyền, kiến trúc vẫn thất bại.

### Bước 8 — Ghi giả định và rủi ro còn lại

Ví dụ: “token có TTL tối đa X, thu hồi có độ trễ theo chính sách, mọi export job kiểm tra quyền lại lúc chạy; kịch bản quyền đổi giữa check và read cần được kiểm chứng bằng version binding”. Không viết “mọi thành phần trong nội bộ đều trusted”.

## 16. Bài thực hành: phân tích chuỗi tin cậy cho SaaS hóa đơn

**Bối cảnh:** Hệ thống quản lý hóa đơn có Identity Provider I, Billing API, Export Worker, Policy Service và Object Storage. API chấp nhận token JWT của I. Khi người dùng đã đăng nhập, API chỉ kiểm tra chữ ký token và cho tải hóa đơn theo ID. Export Worker nhận message có `tenantId` và `approved=true`, dùng service account đọc được toàn bộ bucket. Một đội đề xuất giải pháp: “I là IdP cấp cao nên mọi service phía dưới phải tin toàn bộ claims của token, không cần kiểm tra nữa”.

### Yêu cầu

1. **Vẽ đồ thị trust** phân biệt đường bằng chứng danh tính (I → token → API) với đường phân quyền tài nguyên (API → policy/metadata → storage).
2. **Nêu ít nhất năm vấn đề:** chỉ kiểm tra chữ ký, thiếu audience, tin tenant do client gửi, không kiểm tra object, message worker tự khai approved, quyền máy quá rộng và không có quy tắc thu hồi.
3. **Thiết kế trust boundary rõ:** thứ gì được tin từ IdP, thứ gì phải xác minh ở API, worker, policy service và storage.
4. **Đề xuất mô hình ủy thác:** tenant admin được cấp quyền nào, không được cấp quyền nào; job export cần actor, action, scope, expiry/phiên bản ra sao.
5. **Viết sáu kiểm thử âm:** token sai issuer, token sai audience, A đọc hóa đơn B, A tạo job chứa B, worker nhận message giả và timeout policy.
6. **Đề xuất biện pháp giảm blast radius:** quyền IAM storage hạn chế, kiểm soát job có thẩm quyền, tách admin khỏi quyền đọc dữ liệu và audit.
7. **Viết ADR ngắn:** trust anchors, quyết định quyền ở đâu, điều kiện lỗi và rủi ro còn lại.

### Gợi ý lời giải

IdP I chỉ chứng minh claims mà nó có thẩm quyền phát và API **đã xác minh theo đúng audience/issuer/expiry/chữ ký**. Điều đó không chứng minh người dùng được đọc hóa đơn bất kỳ. API phải dùng metadata có thẩm quyền và policy cấp đối tượng để quyết định `invoice:read`/`invoice:export`. Worker lấy job từ nguồn đáng tin, kiểm tra scope và hiệu lực theo chính sách, không dựa vào `approved=true` từ payload. Storage dùng danh tính máy có phạm vi tối thiểu; không cấp quyền toàn bucket chỉ vì worker ở mạng nội bộ.

**Rủi ro còn lại** có thể gồm khóa IdP bị lộ, cấu hình trust store bị sửa, cache quyền stale, TOCTOU, credential worker bị chiếm hoặc cơ chế thu hồi không đáp ứng yêu cầu nghiệp vụ. Cần giải quyết qua kiểm soát vận hành, kiểm thử và review kiến trúc.

## 17. Checklist hierarchical trust trước triển khai

- [ ] Đã mô tả rõ **tin cái gì**, ở ngữ cảnh nào; không dùng nhãn “trusted” mơ hồ thay cho chính sách.
- [ ] Trust anchor/issuer/CA/root of trust được chọn từ cấu hình được quản trị; nguồn input không đáng tin không thể tự thay anchor.
- [ ] Có bằng chứng đầy đủ cho từng liên kết trong chain; không suy diễn trust bắc cầu vô điều kiện.
- [ ] Xác minh subject, issuer, audience, purpose, scope, expiry và revocation phù hợp loại credential.
- [ ] Với PKI/TLS, sử dụng bộ kiểm tra tiêu chuẩn và xác minh hostname/path/usage theo bối cảnh; không tắt verify để thuận tiện.
- [ ] Với secure/verified boot hoặc attestation, xác định chính xác thứ được xác nhận và những đảm bảo nằm ngoài phạm vi.
- [ ] Không xem token/chứng chỉ hợp lệ là quyền tự động trên mọi tài nguyên.
- [ ] Delegation giới hạn actor, action, resource, tenant, thời hạn và khả năng ủy thác tiếp.
- [ ] Admin/issuer/service identity có quyền nhỏ nhất và được tách nhiệm vụ khi cần.
- [ ] Mọi đường truy cập nhạy cảm có enforcement, kể cả GraphQL, worker, job, signed URL và admin path nếu liên quan.
- [ ] Chỉ quyết định `ALLOW` hợp lệ cho đúng context mới tiếp tục; timeout, sai scope, thiếu key hoặc giá trị không xác định không tự cấp quyền.
- [ ] Key rotation, revocation, thay đổi trust store và khôi phục sau sự cố có owner, thử nghiệm và audit.
- [ ] Kiểm tra tác dụng phụ thực tế: bytes, URL ký, job, DB và IAM không thay đổi trái quyền sau request bị từ chối.
- [ ] Phân tích hậu quả khi một anchor, issuer, admin hoặc service account bị chiếm; có phòng vệ chiều sâu phù hợp.
- [ ] Có test âm cho sai issuer/audience, cross-tenant, delegation sai scope, job giả, quyền bị thu hồi và nhánh lỗi.
- [ ] Giả định và rủi ro chưa xác minh được ghi rõ, có người chịu trách nhiệm và điều kiện review lại.

## Kết luận

**Hierarchical trust** là cách tổ chức và kiểm chứng quan hệ tin cậy dựa trên **nguồn thẩm quyền, chuỗi bằng chứng và giới hạn ủy thác**. Nó hữu ích khi xác minh chứng chỉ PKI, chuỗi khởi động, danh tính workload hay quan hệ giữa issuer, API và policy service. Nhưng **tin được nguồn gốc không đồng nghĩa có quyền làm mọi việc**: thiết kế an toàn vẫn phải xác thực đúng ngữ cảnh, kiểm tra action/resource/tenant, giảm đặc quyền và không suy diễn tính bắc cầu ngoài phạm vi được chứng minh. Kết hợp trust hierarchy với **least privilege, secure defaults, fail secure, complete mediation, non-bypassability, open design và defense in depth** giúp thiết kế ranh giới tin cậy rõ ràng và đánh giá quyết định kiến trúc có căn cứ trước khi triển khai.
