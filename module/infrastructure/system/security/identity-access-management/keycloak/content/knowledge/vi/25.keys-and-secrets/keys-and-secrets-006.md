# Client secret rotation cùng khoảng chuyển tiếp

Client secret là credential để một confidential client xác thực với Keycloak. Khi secret bị thay đổi, mọi thành phần còn dùng giá trị cũ có thể mất khả năng gọi những endpoint yêu cầu client authentication. Trong một hệ thống có nhiều replica, job nền và nhiều vùng triển khai, thay secret vì vậy là một thay đổi cần phối hợp giữa máy chủ danh tính và tất cả bên sử dụng credential.

**Khoảng chuyển tiếp** là giai đoạn được kiểm soát mà secret mới đã dùng được trong khi secret cũ vẫn còn được chấp nhận theo chính sách. Mục tiêu là chuyển hết workload sang credential mới, sau đó chấm dứt rõ ràng khả năng sử dụng credential cũ.

Bài học thuộc chương **Khóa và bí mật**, áp dụng cho các confidential client của Keycloak như ứng dụng web chạy phía máy chủ, service account, gateway và dịch vụ nền. Nội dung không phụ thuộc ngôn ngữ lập trình hoặc một framework cụ thể.

Sau bài học, người học có thể:

- Phân biệt client secret với khóa ký realm và các token đã phát hành.
- Thiết kế quá trình thay secret có khoảng chuyển tiếp và tiêu chí kết thúc.
- Phối hợp chính sách Keycloak, secret manager và rollout workload.
- Nhận biết lỗi khi vẫn còn job, replica hoặc môi trường sử dụng secret cũ.
- Xử lý thay secret khẩn cấp khi secret đã bị lộ.

## 1. Client secret bảo vệ điều gì?

Client secret chứng minh danh tính của client tại các endpoint và phương thức xác thực được cấu hình để sử dụng nó. Secret không phải mật khẩu người dùng, không phải access token và không phải private key ký realm.

Ví dụ, một dịch vụ dùng `client_credentials` có thể gửi client ID và secret tới token endpoint. Sau khi xác thực client và kiểm tra các điều kiện liên quan, Keycloak phát hành access token chứa quyền được cấu hình cho client/service account.

```mermaid
sequenceDiagram
    participant APP as Dịch vụ nền
    participant SM as Secret manager
    participant KC as Keycloak
    participant API as API nghiệp vụ
    APP->>SM: Đọc phiên bản credential được cấp quyền
    SM-->>APP: Client secret
    APP->>KC: Token request + client authentication
    KC-->>APP: Access token
    APP->>API: Gọi API bằng access token
    Note over APP,KC: Rotation thay credential xác thực client
    Note over APP,API: Access token có vòng đời riêng
```

Đối với ứng dụng web dùng authorization code, client secret thường tham gia bước đổi authorization code lấy token. Người dùng có thể vẫn đang đăng nhập ở trình duyệt nhưng ứng dụng gặp lỗi khi cần thực hiện một lần đổi code hoặc làm mới token có yêu cầu xác thực client.

### Điều gì không tự xảy ra khi thay secret?

| Đối tượng | Tác động cần hiểu |
|---|---|
| Access token đã cấp | Không tự mất hiệu lực chỉ vì client secret thay đổi; phụ thuộc cách xác thực token, thời hạn và chính sách thu hồi |
| Refresh token | Khả năng sử dụng tiếp phụ thuộc refresh token, session, client và phương thức client authentication đang áp dụng |
| Phiên SSO của người dùng | Không đồng nghĩa với secret của ứng dụng; người dùng vẫn có thể có SSO session trong khi ứng dụng xác thực client thất bại |
| Khóa ký realm/JWKS | Không bị thay cùng client secret nếu không có thao tác riêng |
| Client ID, role, scope | Không cần đổi chỉ để cập nhật secret, nhưng quyền liên quan vẫn phải được rà soát nếu có sự cố |
| Bản sao credential trong workload | Không tự thay theo giá trị mới trong Keycloak hoặc secret manager |

Do đó, việc token mới bắt đầu thất bại có thể xuất hiện muộn hơn thời điểm đổi secret. Dịch vụ còn access token trong cache vẫn gọi API được, rồi mới gặp `invalid_client` khi cần xin token tiếp theo.

## 2. Hai chế độ thay secret

### 2.1. Thay và chấm dứt secret cũ ngay

Keycloak chấp nhận secret mới, còn secret cũ không còn dùng được. Cách này có thể phù hợp với client có ít bên sử dụng hoặc tình huống cần chặn credential cũ khẩn cấp.

Rủi ro vận hành là các workload không được cập nhật đồng thời có thể gián đoạn. Khi dùng cách này, cần có kế hoạch phối hợp, kiểm soát thời điểm và chấp nhận rõ tác động dịch vụ.

### 2.2. Thay với khoảng chuyển tiếp

Trong các phiên bản và cấu hình Keycloak hỗ trợ chính sách client secret rotation tương ứng, có thể có secret hiện tại và secret trước đó còn hợp lệ trong một khoảng thời gian giới hạn. Khả năng này cần được cấu hình và kiểm chứng; không mặc định rằng mọi lần chọn thao tác tạo secret mới đều giữ secret cũ hoạt động.

Trong tài liệu và mô hình vận hành có thể gọi:

- **S0:** secret cũ đang được workload sử dụng.
- **S1:** secret mới được tạo để thay S0.
- **T0:** thời điểm S1 bắt đầu được chấp nhận.
- **Tend:** thời điểm S0 thực sự hết được chấp nhận theo cấu hình và thao tác thu hồi.

Trong cửa sổ từ T0 đến Tend, cả S0 và S1 có thể được dùng để xác thực cùng một client nếu cơ chế chuyển tiếp đã được bật đúng.

```mermaid
flowchart LR
    A[Chỉ S0 được dùng] --> B[Tạo S1 và xác nhận khoảng chuyển tiếp]
    B --> C[S0 và S1 cùng được chấp nhận]
    C --> D[Chuyển toàn bộ workload sang S1]
    D --> E[Vô hiệu hoặc chờ hết hạn S0 theo kế hoạch]
    E --> F[Chỉ S1 được chấp nhận]
```

Giữ hai secret có hiệu lực kéo dài thời gian chuyển đổi được hỗ trợ, đồng thời giữ lại một đường xác thực bằng S0. Khoảng chuyển tiếp phải đủ để triển khai an toàn nhưng có thời điểm kết thúc và có người chịu trách nhiệm xác nhận.

## 3. Chính sách Keycloak và những điểm cần xác minh

Keycloak có cơ chế client policies và thành phần thực thi chính sách liên quan đến secret rotation trong các phiên bản hỗ trợ. Các tùy chọn cụ thể và cách thao tác cần đối chiếu với phiên bản đang chạy.

Trước khi lên lịch rotation, phải trả lời được các câu hỏi sau trong môi trường thử nghiệm:

1. Client dùng phương thức xác thực nào? `client_secret_basic`, `client_secret_post`, hay một phương thức khác?
2. Client có thực sự thuộc phạm vi chính sách rotation không? Điều kiện chọn client có khớp chính xác không?
3. Thao tác nào thực sự tạo secret mới? Việc chỉnh policy hoặc đặt thời hạn không đồng nghĩa mọi workload tự có secret mới.
4. Secret cũ có được giữ làm rotated/previous secret hay bị vô hiệu ngay?
5. Secret hiện tại và secret đã xoay có thời hạn riêng như thế nào?
6. Thời điểm kết thúc chấp nhận S0 được tính ra sao theo cấu hình thực tế?
7. Có thao tác vô hiệu sớm secret đã xoay không, và đã kiểm thử thao tác đó chưa?
8. Nếu xoay tiếp khi lần trước chưa kết thúc, hệ thống giữ được bao nhiêu thế hệ secret?

Không giả định có thể tích lũy S0, S1, S2 và nhiều thế hệ cùng hợp lệ. Một cơ chế chỉ giữ secret hiện tại và một secret trước đó có thể làm một vòng rotation tiếp theo vô hiệu credential mà một workload vẫn đang dùng.

### Ba thời hạn dễ bị nhầm

| Thời hạn | Điều khiển điều gì? | Không thay thế cho điều gì? |
|---|---|---|
| Thời hạn secret hiện tại | Giới hạn sử dụng credential hiện tại theo chính sách được áp dụng | Thời gian rollout workload |
| Thời hạn secret trước đó | Giới hạn chấp nhận credential cũ trong chuyển tiếp | Thu hồi các access token đã phát hành |
| Vòng đời access token | Thời gian token có thể được chấp nhận theo các kiểm tra liên quan | Thời gian sống của client secret |

Thời điểm ghi trong secret manager có thể chỉ là metadata nội bộ. Nó không tự thay đổi trạng thái chấp nhận credential của Keycloak. Tương tự, đổi nhãn `current` tại secret manager không đồng nghĩa các process đang chạy đã đọc lại giá trị.

### Khi môi trường chưa hỗ trợ khoảng chuyển tiếp cần dùng

Có thể thực hiện một đợt thay credential được phối hợp với cửa sổ gián đoạn rõ ràng. Nếu cân nhắc dùng client thứ hai để chuyển dịch, cần đánh giá riêng danh tính client, service account, audience, role, scope, redirect URI và quyền của hai client.

Client thứ hai không phải bản sao trong suốt của client cũ. Việc chuyển client có thể làm thay đổi `azp`, `client_id`, subject của service account và các chính sách phía API. Không tự tạo client tạm chỉ để mô phỏng hai secret mà bỏ qua các khác biệt đó.

## 4. Thiết kế khoảng chuyển tiếp từ hành vi thật của workload

Một mốc “24 giờ” chỉ có ý nghĩa khi mọi bên sử dụng có thể hoàn tất chuyển đổi trong thời gian đó. Trước khi chọn khoảng chuyển tiếp, kiểm kê:

- Replica ứng dụng, vùng triển khai và nhóm máy chủ.
- Job theo lịch, worker xử lý hàng đợi, tác vụ chỉ chạy cuối ngày/cuối tuần.
- Công cụ vận hành và quy trình khôi phục thảm họa.
- Môi trường dự phòng có thể được bật khi hệ thống chính gặp sự cố.
- Đối tác hoặc đội khác cùng dùng client credential.
- Tệp cấu hình, biến môi trường, secret mount và cơ chế đọc lại credential.

Một process đọc secret lúc khởi động có thể giữ S0 trong bộ nhớ dù secret store đã chứa S1. Secret được mount thành file cũng không bảo đảm ứng dụng tự đọc lại hoặc thư viện xác thực tự thay credential.

### Ước lượng thời gian cần thiết

Có thể dùng mô hình kế hoạch sau:

```text
W_kế_hoạch >= T_phân_phối + T_rollout + T_kiểm_chứng + B_dự_phòng
```

Trong đó:

- `T_phân_phối`: thời gian đưa S1 tới đúng hệ thống quản lý secret và đúng vùng.
- `T_rollout`: thời gian cập nhật/reload/restart hết workload cần thiết.
- `T_kiểm_chứng`: thời gian buộc các đường sử dụng quan trọng thực hiện client authentication bằng S1.
- `B_dự_phòng`: phần dự trữ cho khắc phục lỗi triển khai đã được chấp thuận.

Đây là mô hình lập kế hoạch, không phải công thức Keycloak tự áp dụng. Hãy dùng thời điểm hết chấp nhận S0 được xác minh trên hệ thống làm giới hạn thực thi.

Với job chạy mỗi tuần, có hai lựa chọn rõ ràng: thử job có kiểm soát trong cửa sổ ngắn hơn, hoặc lên lịch khoảng chuyển tiếp đủ dài với rủi ro được chấp nhận. Không để credential cũ sống vô hạn chỉ vì chưa quan sát được một workload ít chạy.

## 5. Quản lý secret trong quá trình phân phối

Nên phân biệt **giá trị bí mật** với **phiên bản cấu hình không bí mật**. Ví dụ, một workload có thể báo rằng nó đã nạp phiên bản `credential-v42`, nhưng không ghi client secret vào log.

Một mô hình triển khai:

```text
Keycloak:         S0 = previous, S1 = current
Secret manager:   credential-v41 = S0, credential-v42 = S1
Deployment:       đích cần dùng = credential-v42
Workload health:  đã nạp credential-v42, đã xin token thành công
```

Mô hình trên chỉ là nhãn quản trị. Nhãn phải được liên kết chính xác với giá trị đã tạo và với client/realm đúng, tránh trường hợp gắn nhãn mới nhưng vẫn triển khai S0.

### Nguyên tắc phân phối

- Lưu S1 trong secret manager phù hợp, cấp quyền đọc theo workload và môi trường.
- Không đưa secret vào Git, image, manifest công khai, ticket hoặc ảnh chụp màn hình.
- Giới hạn bên có quyền tạo, đọc và vô hiệu secret; ghi audit cho các thao tác này.
- Chuyển credential bằng kênh đã được kiểm soát thay vì sao chép vào chat.
- Theo dõi những bản sao cũ trong pipeline, bản cấu hình dự phòng và quy trình phục hồi.

Nếu secret được truyền bằng biến môi trường, cần hiểu khả năng đọc của người quản trị, crash dump và công cụ chẩn đoán. Tránh in toàn bộ environment khi thu thập thông tin về lỗi rotation.

### Bản sao lưu và rollback triển khai

Một bản rollback ứng dụng có thể mang theo tham chiếu S0. Nếu rollback sau Tend, phiên bản ứng dụng cũ sẽ mất khả năng xác thực client.

Thiết kế tốt hơn là phiên bản ứng dụng và phiên bản credential có thể được lựa chọn độc lập khi phù hợp. Ít nhất, quy trình rollback phải xác nhận nó tiếp tục dùng S1, thay vì phục hồi nguyên cấu hình chứa S0.

## 6. Quy trình rotation có khoảng chuyển tiếp

### Bước 1: Chuẩn bị bản kê và tiêu chí thành công

Ghi rõ realm, client ID, phương thức client authentication, chủ sở hữu, các workload liên quan và khoảng thời gian dự kiến.

Ví dụ bản kê:

| Thành phần | Cách đọc secret | Cách cập nhật | Bằng chứng cần có |
|---|---|---|---|
| Web backend, 6 replica | Đọc lúc khởi động | Rolling restart | Mọi replica nạp phiên bản mới; đổi code lấy token thành công |
| Worker, 3 replica | Đọc từ secret agent | Reload theo cơ chế đã kiểm thử | Xin token mới bằng S1 thành công |
| Job tổng hợp mỗi đêm | Đọc khi job khởi động | Cập nhật tham chiếu secret | Chạy thử có kiểm soát với S1 |
| Cụm dự phòng | Cấu hình triển khai | Đồng bộ và kiểm thử | Không còn tham chiếu S0 ở cấu hình kích hoạt |

Tiêu chí thành công phải bao gồm xác nhận S0 bị từ chối sau chuyển đổi. “Chưa có người dùng phàn nàn” không phải bằng chứng đủ.

### Bước 2: Xác nhận cơ chế chuyển tiếp trước khi tạo secret

Trong môi trường thử nghiệm, xác nhận cùng loại client và chính sách có thể:

1. Xác thực bằng S0 trước rotation.
2. Tạo S1 theo đúng thao tác đã chọn.
3. Xác thực bằng S1 sau rotation.
4. Tiếp tục xác thực bằng S0 trong khoảng chuyển tiếp đã cấu hình.
5. Từ chối S0 khi secret trước đó hết hiệu lực hoặc bị vô hiệu chủ động.

Nếu bước 4 thất bại, không triển khai theo giả định có grace period. Phải sửa kế hoạch trước khi thực hiện trên môi trường vận hành.

### Bước 3: Tạo S1 và ghi nhận thời điểm

Tạo secret mới bằng cơ chế được Keycloak hỗ trợ và chính sách đã kiểm chứng. Ghi nhận thời điểm bắt đầu chấp nhận S1, thời điểm S0 dự kiến hết được chấp nhận và người thực hiện.

Không in giá trị S0/S1 vào log tự động hóa. Nếu API quản trị trả về secret trong response, response đó phải được xử lý như dữ liệu nhạy cảm, có quyền truy cập và thời gian lưu phù hợp.

### Bước 4: Phân phối S1 và triển khai theo nhóm

Đưa S1 vào secret manager, sau đó triển khai từng nhóm workload. Bắt đầu từ một nhóm đại diện để phát hiện lỗi sai client, sai realm, sai phương thức xác thực hoặc lỗi đọc secret.

Sau khi nhóm đầu thành công, tiếp tục các replica, vùng triển khai, job và cụm dự phòng. Nếu cần restart để đọc lại secret, phải thực hiện thao tác đó thay vì chỉ sửa secret store.

Không dùng cơ chế thử S1 rồi âm thầm fallback về S0 vô thời hạn. Fallback như vậy có thể che giấu việc S1 bị triển khai sai và khiến hệ thống chỉ hỏng khi S0 hết hiệu lực. Nếu có fallback tạm thời, phải có quan sát rõ, điều kiện loại bỏ và thời hạn.

### Bước 5: Buộc kiểm chứng đường lấy token mới

Quan sát API nghiệp vụ trả `200` chưa chắc chứng minh S1 đúng vì ứng dụng có thể đang dùng access token đã cache.

Cần kiểm chứng bằng một thao tác thực sự yêu cầu client authentication mới, phù hợp với flow của client:

- Với `client_credentials`, thực hiện token request mới bằng S1 từ workload đại diện.
- Với ứng dụng web, kiểm thử đổi authorization code theo một phiên đăng nhập mới.
- Với refresh flow, kiểm thử việc làm mới token với credential mới theo cấu hình client.
- Với endpoint khác yêu cầu client authentication, kiểm thử chính đường sử dụng đó nếu nằm trong phạm vi.

Không đổi production grant hay cấp thêm quyền chỉ để tạo một phép thử thuận tiện. Chọn kiểm thử tương ứng với cấu hình thực tế.

### Bước 6: Kết thúc S0

Khi toàn bộ thành phần đã có bằng chứng chuyển sang S1, vô hiệu secret trước đó theo cơ chế được hỗ trợ hoặc để nó hết hạn đúng mốc đã kiểm chứng, tùy kế hoạch.

Sau thời điểm này, kiểm tra:

- S1 vẫn xác thực thành công.
- S0 bị từ chối tại token endpoint và các đường client authentication liên quan.
- Tất cả node/vùng phục vụ yêu cầu đều có hành vi nhất quán.
- Các workload ít chạy đã được kiểm chứng hoặc đã được chặn không sử dụng S0.

Sau đó loại bỏ bản sao S0 khỏi các nơi không còn cần giữ theo chính sách. Xóa một phiên bản secret trong secret manager không tự vô hiệu giá trị đang được Keycloak chấp nhận; hai thao tác có mục đích khác nhau.

### Bước 7: Theo dõi qua một chu kỳ hoạt động phù hợp

Tiếp tục theo dõi lỗi xác thực client, lỗi đổi code, lỗi refresh và job thất bại. Chu kỳ theo dõi nên bao phủ hành vi quan trọng đã kiểm kê, thay vì chỉ vài phút lưu lượng tương tác.

Nếu một workload vẫn dùng S0 sau khi kết thúc, cập nhật nó sang S1 và tìm nguyên nhân bị bỏ sót. Không tự kéo dài hoặc phục hồi secret cũ mà bỏ qua đánh giá rủi ro và trạng thái sự cố.

## 7. Kiểm thử mà không làm lộ credential

Ví dụ dưới đây là mã giả, dùng các hàm trừu tượng để tránh đưa secret lên command line hay in response chứa token:

```text
s1 = secret_manager.read(client_secret_version_new)

result_new = token_endpoint.authenticate(
    issuer = expected_issuer,
    client_id = expected_client_id,
    client_secret = s1,
    flow = configured_client_flow
)

assert result_new.is_success
record("new_credential_authentication", "PASS", workload_id)

# Chỉ chạy phép thử credential cũ trong phạm vi được phép.
# Sau khi kết thúc chuyển tiếp, kết quả phải là thất bại xác thực client.
s0 = restricted_incident_store.read(previous_secret_reference)
result_old = token_endpoint.authenticate(
    issuer = expected_issuer,
    client_id = expected_client_id,
    client_secret = s0,
    flow = configured_client_flow
)

assert result_old.is_client_authentication_failure
record("previous_credential_rejected", "PASS", verifier_endpoint)

# Không ghi s0, s1, Authorization header, access token hoặc refresh token.
```

Cần phân biệt “credential bị từ chối” với “request lỗi vì nguyên nhân khác”. Một request sai grant, sai redirect URI hoặc lỗi kết nối không chứng minh S0 đã mất hiệu lực. Phép thử phải đúng cú pháp, đúng endpoint và đúng flow để kết quả có ý nghĩa.

Nếu kiểm thử rotation theo vòng đời, có thể lưu bảng kết quả sau:

| Giai đoạn | S0 | S1 | Điều cần chứng minh |
|---|---|---|---|
| Trước tạo S1 | Thành công | Chưa tồn tại | Baseline đúng client và đúng flow |
| Trong chuyển tiếp | Thành công | Thành công | Cơ chế chấp nhận hai credential hoạt động |
| Sau kết thúc | Thất bại xác thực | Thành công | Credential cũ đã bị loại bỏ, dịch vụ vẫn hoạt động |

Tùy chính sách, khoảng chuyển tiếp có thể kết thúc sớm. Khi đó kết quả mong đợi cũng phải bám vào trạng thái thực tế đã chọn, không tiếp tục kỳ vọng S0 còn dùng được.

## 8. Quan sát và chẩn đoán lỗi

Nên theo dõi cả phía Keycloak và phía workload:

- Số yêu cầu token thành công/thất bại theo client và môi trường.
- Lỗi client authentication, lỗi refresh và lỗi đổi authorization code.
- Replica/job đang chạy phiên bản cấu hình nào.
- Thời điểm lần cuối xác thực thành công bằng credential mới tại từng nhóm.
- Các hoạt động quản trị tạo/vô hiệu secret và thay đổi client policy.

Không mặc định log Keycloak sẽ luôn cho biết rõ request sử dụng secret hiện tại hay secret trước đó. Khả năng quan sát phụ thuộc phiên bản, loại sự kiện và cấu hình. Kết hợp metadata phiên bản ở workload với các phép thử chủ động; không bổ sung secret vào log để phân biệt.

| Triệu chứng | Nguyên nhân có thể có | Cách khoanh vùng |
|---|---|---|
| Một số replica có `invalid_client` | Chưa đọc S1, tham chiếu sai secret hoặc rollout chưa hoàn tất | Kiểm tra phiên bản credential không nhạy cảm và lần khởi động/reload |
| Mọi replica lỗi ngay sau tạo S1 | S0 bị vô hiệu ngay hoặc S1 phân phối sai | Xác minh chính sách chuyển tiếp và thử có kiểm soát bằng S1 |
| API vẫn hoạt động rồi lỗi sau vài phút | Access token cũ trong cache đã hết hạn | Kiểm tra lần xin token mới, không chỉ request API |
| Web chỉ lỗi khi đăng nhập mới | Đường đổi authorization code dùng credential cũ | Kiểm tra cấu hình backend xử lý callback |
| Job ban đêm thất bại dù web bình thường | Job dùng bản sao S0 hoặc môi trường secret khác | Đối chiếu inventory và secret reference của job |
| S0 vẫn xác thực sau Tend dự kiến | Sai chính sách, sai client/realm, chưa vô hiệu hoặc thời điểm tính sai | Đọc trạng thái thực tế và kiểm tra các node/endpoint liên quan |
| S1 thành công trên môi trường thử nhưng lỗi production | Khác client policy, phương thức xác thực hoặc nội dung secret | So khớp cấu hình liên quan mà không in giá trị bí mật |

Lỗi `invalid_client` cần được diễn giải trong ngữ cảnh response và log máy chủ. Không suy ra mọi lỗi ở token endpoint đều do secret sai.

## 9. Rollback trong và sau khoảng chuyển tiếp

Rollback không chỉ là đưa ứng dụng về phiên bản trước. Nó phải giữ một tổ hợp ứng dụng, cấu hình và credential được Keycloak chấp nhận.

### Trong khoảng chuyển tiếp, secret cũ chưa bị coi là lộ

Nếu bản ứng dụng mới có lỗi, có thể rollback mã ứng dụng nhưng vẫn giữ S1 trong cấu hình, miễn phiên bản ứng dụng cũ hỗ trợ cùng phương thức xác thực. Nếu cần dùng lại S0 tạm thời, phải xác nhận S0 còn hiệu lực và mốc Tend vẫn cho phép hoàn thành lại rollout.

Không tạo thêm S2 một cách phản xạ khi S1 chưa được phân phối đúng. Vòng rotation tiếp theo có thể thay đổi trạng thái secret trước đó và làm mất khả năng sử dụng S0 sớm hơn dự kiến.

### Sau khi S0 đã bị vô hiệu

Cách xử lý ưu tiên là sửa tham chiếu credential, reload/restart workload hoặc khắc phục cấu hình để dùng S1. Không giả định secret cũ có thể được phục hồi hoặc thao tác “generate” sẽ quay lại giá trị cũ.

Nếu cần một credential tiếp theo, hãy xem đó là một vòng rotation mới với kế hoạch riêng. Trước khi tạo S2, đánh giá tác động tới workload còn dùng S1 và cơ chế giữ secret trước đó.

### Khi S0 đã bị lộ

Không dùng S0 làm đường rollback để phục hồi dịch vụ. Chọn triển khai lại ứng dụng với credential an toàn, chuyển lưu lượng, giảm chức năng tạm thời hoặc phương án khôi phục đã được đánh giá.

Vận hành cần phân biệt rõ lỗi của bản ứng dụng với lỗi quản lý credential. Một lỗi nghiệp vụ trong phiên bản mới không tự tạo lý do để tin lại một bí mật đã bị lộ.

## 10. Rotation định kỳ và rotation khẩn cấp có ưu tiên khác nhau

| Khía cạnh | Rotation định kỳ | Secret đã bị lộ hoặc có dấu hiệu bị lạm dụng |
|---|---|---|
| Mục tiêu tức thời | Giảm tuổi credential, duy trì hoạt động | Chặn khả năng mạo danh client càng sớm càng tốt |
| Khoảng chuyển tiếp | Theo thời gian rollout được đo và giới hạn rõ | Rút ngắn hoặc bỏ nếu rủi ro yêu cầu |
| Chấp nhận S0 | Tạm thời theo kế hoạch | Mỗi phút chấp nhận S0 còn giữ đường khai thác |
| Kiểm tra quyền | Rà soát định kỳ | Kiểm tra ngay quyền/grant có thể bị lạm dụng |
| Token đã cấp | Theo chính sách thông thường | Phải đánh giá token, session và hoạt động đã phát sinh |
| Điều tra | Audit thay đổi | Thêm phạm vi truy cập, nguồn yêu cầu và tác động nghiệp vụ |

Khi S0 bị lộ, chỉ thay secret không bảo đảm chấm dứt mọi truy cập. Kẻ tấn công có thể đã lấy được access token còn hiệu lực, refresh token trong flow phù hợp, hoặc tạo ra thay đổi nghiệp vụ và credential khác.

Cần đánh giá tối thiểu:

- Những grant và quyền service account mà client có thể sử dụng.
- Token và phiên liên quan có thể cần thu hồi theo khả năng của hệ thống.
- API xác thực access token cục bộ có biết việc thu hồi hay không.
- Hoạt động đặc quyền, truy cập dữ liệu hoặc thay cấu hình trong cửa sổ lộ secret.
- Nguồn rò rỉ có còn cho phép đọc S1 sau khi được tạo không.

Nếu nguyên nhân là pipeline hoặc secret store bị chiếm quyền, đưa S1 vào cùng đường phân phối chưa được khôi phục có thể khiến secret mới cũng bị lộ.

## 11. Ví dụ triển khai với thời gian cụ thể

Một nền tảng học tập có client `grade-sync` dùng service account để đồng bộ điểm. Client được sử dụng bởi bốn worker và một job tổng hợp lúc 23:00.

Kế hoạch rotation định kỳ:

| Thời điểm | Hoạt động | Bằng chứng |
|---|---|---|
| 09:00 | Tạo S1; xác nhận S0 còn được chấp nhận trong chuyển tiếp | Hai phép thử client authentication đều thành công |
| 09:10 | Lưu S1 thành phiên bản mới tại secret manager | Audit lưu phiên bản và quyền đọc đúng |
| 09:20 | Cập nhật một worker đại diện | Token request mới bằng S1 thành công |
| 09:40 | Hoàn thành bốn worker | Mọi worker báo phiên bản credential mới và có lần xin token mới thành công |
| 10:00 | Chạy thử job tổng hợp trong phạm vi kiểm soát | Job nạp S1 và xác thực được |
| 10:30 | Vô hiệu S0 sau khi đủ tiêu chí | S0 thất bại xác thực; S1 tiếp tục thành công |
| Sau đó | Theo dõi qua lịch chạy bình thường | Không có lỗi xác thực do bản sao S0 bị bỏ sót |

Điểm quyết định là chạy thử job thay vì giữ S0 đến đêm chỉ vì job chưa chạy. Nếu không thể kiểm thử job an toàn, cần chọn lại thời gian và cửa sổ theo yêu cầu vận hành, đồng thời ghi nhận rủi ro giữ S0 lâu hơn.

Trong một lần khác, nếu S0 xuất hiện trên kho mã công khai lúc 09:00, lịch trên không được dùng máy móc. Đội xử lý phải ưu tiên chặn S0 và nguồn rò rỉ, phối hợp rollout nhanh, chấp nhận gián đoạn cần thiết và đánh giá token/hoạt động mà kẻ tấn công có thể đã thực hiện.

## 12. Những lỗi thiết kế thường gặp

### Cho rằng đặt expiration là đã tự động rotation toàn hệ thống

Expiration chỉ có tác dụng theo cơ chế đã cấu hình. Không có việc ứng dụng tự biết S1 nếu chưa có quá trình tạo, phân phối và cập nhật credential.

### Giữ secret cũ vô hạn để phòng rollback

Điều này biến khoảng chuyển tiếp thành trạng thái thường trực. Hệ thống phải tiếp tục bảo vệ cả hai credential, còn các workload lỗi cấu hình có thể không bao giờ được phát hiện.

### Chỉ kiểm thử đăng nhập người dùng hoặc API đang có token cache

Các thao tác đó có thể không đi qua client authentication mới. Phải kiểm thử đúng điểm sử dụng secret.

### Xoay nhiều lần vì nghi ngờ lần trước chưa thành công

Một lần tạo secret mới nữa có thể làm thay đổi credential nào được giữ là previous. Cần đọc trạng thái và xác định lỗi trước khi tạo thêm thế hệ secret.

### Chia sẻ một client credential cho quá nhiều dịch vụ

Số bên cần phối hợp tăng lên, quyền và phạm vi sự cố cũng khó phân tách. Nên xác định danh tính client theo ranh giới phù hợp để mỗi credential có chủ sở hữu và tập quyền rõ ràng.

### Xóa S0 ở secret manager rồi coi như đã thu hồi

Workload có thể đã giữ S0 trong bộ nhớ, còn Keycloak vẫn chấp nhận nó. Muốn chấm dứt sử dụng credential cũ phải thực hiện ở bên xác thực, sau đó dọn các bản sao phân phối.

## 13. Tiêu chí hoàn thành một vòng rotation

Một vòng rotation có khoảng chuyển tiếp chỉ hoàn tất khi:

- S1 được tạo bằng cơ chế đã kiểm chứng và được lưu/phân phối an toàn.
- Tất cả workload trong phạm vi, bao gồm job và cụm dự phòng, đã chuyển sang S1.
- Có bằng chứng xác thực client mới thành công, không chỉ bằng chứng gọi API bằng token cũ.
- S0 đã hết được chấp nhận và đã có phép thử đúng để xác nhận.
- Quy trình rollback không vô tình phục hồi cấu hình S0.
- Các bản sao S0 không còn cần thiết đã được loại bỏ theo chính sách.
- Giám sát và audit đủ để phát hiện thành phần bị bỏ sót.

Khoảng chuyển tiếp hữu ích vì cho phép triển khai có thứ tự. Giá trị bảo mật của rotation chỉ được hiện thực hóa khi việc sử dụng secret cũ thực sự kết thúc và mọi bên sử dụng đã chuyển sang credential mới.