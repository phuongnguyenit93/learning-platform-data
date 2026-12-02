# Kiểm tra tính năng experimental, preview và deprecated

## Mục tiêu và phạm vi

Một hệ thống Keycloak có thể đang chạy ổn định nhưng vẫn phụ thuộc vào một tính năng preview, một phiên bản feature cũ hoặc một option đã deprecated. Rủi ro thường chỉ xuất hiện khi nâng cấp: tên cũ không còn được nhận, hành vi mặc định thay đổi, dữ liệu không có đường chuyển đổi phù hợp hoặc client vẫn gọi một khả năng đã bị tắt.

Kiểm tra các trạng thái này giúp trả lời ba câu hỏi: **hệ thống đang dựa vào điều gì, release đích còn bảo đảm điều gì, và cần chuyển đổi thế nào trước khi nâng cấp?** Kết quả cần là danh sách phụ thuộc và hành động có bằng chứng, thay vì một danh sách flag nhìn có vẻ sạch.

Sau bài học, bạn có thể:

- Phân biệt mức trưởng thành của tính năng, trạng thái deprecated và trạng thái bật/tắt.
- Tìm tính năng được bật rõ ràng, được bật mặc định hoặc đã nằm trong artifact build.
- Đối chiếu trạng thái theo đúng release nguồn và đích.
- Nhận diện rủi ro của feature không ghi phiên bản và nhóm bật toàn bộ preview.
- Thiết kế việc giữ, thay thế hoặc loại bỏ một phụ thuộc cùng tiêu chí kiểm chứng.
- Đánh giá tác động lên xác thực, phân quyền, phiên, nhiều tenant và phục hồi.

Nội dung thuộc chương **Sao lưu và nâng cấp**, áp dụng cho Keycloak làm nền tảng danh tính tập trung với realm, client, người dùng, role, group, OIDC/SAML, MFA và federation. Các ví dụ là về quản trị danh tính và vận hành chung, độc lập ngôn ngữ/framework ứng dụng.

## 1. Bốn thông tin cần tách riêng

### 1.1. Một nhãn không mô tả toàn bộ rủi ro

Khi kiểm kê một khả năng, ghi riêng:

| Trục thông tin | Câu hỏi | Ví dụ câu trả lời |
|---|---|---|
| Mức trưởng thành | Khả năng này được mô tả ở mức nào trong release đang xét? | Experimental, preview, supported |
| Vòng đời | Phiên bản/cách dùng này còn được duy trì hay đang được loại bỏ? | Đang duy trì, deprecated, removed |
| Cấu hình hiệu lực | Server có đưa khả năng đó vào hoạt động không? | Bật rõ ràng, bật mặc định, tắt |
| Mức sử dụng | Ai thực sự phụ thuộc vào nó? | Tenant, client, flow, automation hoặc chưa có người dùng |

Một tính năng supported có thể không được bật. Một phiên bản deprecated vẫn có thể đang được dùng. Một flag đã bật có thể chưa có client sử dụng, nhưng vẫn là phần cấu hình cần đánh giá.

Đặc biệt, “không thấy traffic hôm nay” không chứng minh không có phụ thuộc: có thể tính năng chỉ chạy khi người dùng khôi phục tài khoản, khi đồng bộ theo lịch hoặc trong một tình huống failover.

### 1.2. Phạm vi của trạng thái cũng phải rõ

Một nhãn có thể áp dụng cho:

- Cả một khả năng lớn.
- Một phiên bản feature, trong khi phiên bản khác có mức khác.
- Một API, option, chế độ triển khai hoặc thành phần tích hợp.
- Một cách dùng cụ thể của tính năng.

Vì vậy, câu “token exchange được hỗ trợ” hay “cơ chế phân quyền đó đã deprecated” chưa đủ nếu không xác định tên, phiên bản và phạm vi. Không gộp những thành phần có tên gần nhau thành cùng một hợp đồng tương thích.

Cũng không coi mọi deprecation đều có một flag để tắt. Một option cấu hình cũ, endpoint cũ hoặc chế độ giao thức cũ có thể được thông báo trong migration notes thay vì danh mục feature flags.

## 2. Hiểu ý nghĩa các trạng thái

### 2.1. Experimental, preview và supported

Chính sách phát hành upstream mô tả experimental dành cho đánh giá và có thể chưa đầy đủ chức năng; preview đã hoàn chỉnh về phạm vi chức năng nhưng chưa sẵn sàng cho production và không bảo đảm nâng cấp liền mạch; supported có các bảo đảm tương thích/migration theo chính sách của dự án. Xem [Keycloak Releases: Feature Lifecycle](https://github.com/keycloak/keycloak/blob/main/RELEASES.md#feature-lifecycle).

Về quản trị rủi ro, có thể đặt các câu hỏi sau:

| Trạng thái | Điều phải làm rõ trước khi phụ thuộc |
|---|---|
| Experimental | Mục tiêu đánh giá, môi trường thử, dữ liệu có thể bỏ và cách kết thúc thử nghiệm |
| Preview | Giới hạn được công bố, tác động khi đổi release, yêu cầu hỗ trợ và khả năng di chuyển dữ liệu |
| Supported | Phạm vi được hỗ trợ, điều kiện triển khai và các thay đổi trong khoảng nâng cấp |

Đây không phải thang điểm chất lượng bảo mật. Nhãn supported không chứng minh cấu hình của tổ chức đã an toàn; nhãn experimental cũng không tự mô tả một lỗ hổng cụ thể. Mỗi trường hợp vẫn cần đánh giá ranh giới tin cậy, cấu hình và phép thử phù hợp.

Tài liệu phát triển feature nêu experimental có thể thay đổi mà không cần cam kết tương thích hay hỗ trợ migration. Điều đó lý giải vì sao dữ liệu thử nghiệm không nên tự trở thành nguồn danh tính bắt buộc của production. Xem [Developing Features for Keycloak](https://github.com/keycloak/keycloak/blob/main/docs/features.md#experimental).

### 2.2. Preview không phải cam kết sẽ ổn định ở bản kế tiếp

Khi một preview được dùng để thử nghiệp vụ, nhóm phải chấp nhận khả năng thay đổi và có kế hoạch thay thế. Không đặt lịch production chỉ dựa trên kỳ vọng “chắc bản sau sẽ supported”.

Tài liệu vận hành [Enabling and disabling features](https://www.keycloak.org/server/features) nêu preview mặc định bị tắt và không được khuyến nghị dùng cho production. Nếu tổ chức dùng bản phân phối có chính sách khác, phải đối chiếu chính sách đúng sản phẩm và release; một ngoại lệ nội bộ không làm thay đổi trạng thái do nhà cung cấp công bố.

Một thử nghiệm có thể thành công về chức năng mà vẫn chưa đủ điều kiện trở thành phụ thuộc dài hạn. Cần biết ai xử lý nếu đường nâng cấp không giữ được dữ liệu hoặc hành vi cũ.

### 2.3. Deprecated là việc cần lên kế hoạch xử lý

Deprecated báo rằng một khả năng hoặc cách dùng đang đi tới loại bỏ. Cần tìm hướng thay thế và các mốc do release notes/migration guide công bố.

Không diễn giải deprecated thành “đã biến mất ngay”. Nhưng cũng không diễn giải việc vẫn chạy được thành “có thể giữ vô hạn”. Nếu tài liệu chưa có mốc loại bỏ cụ thể, ghi “chưa có mốc xác minh”, tiếp tục theo dõi và đặt thời hạn xử lý nội bộ phù hợp.

Trạng thái này thường tạo ra một khoản việc kỹ thuật: sửa cấu hình, nâng client, đổi flow, chuyển quyền hoặc xây lại một thành phần. Phải gắn nó với người phụ trách và tiêu chí hoàn tất.

### 2.4. Removed là điều kiện kỹ thuật phải giải quyết

Nếu đích đã loại bỏ thứ hệ thống đang dùng, không thể chỉ chép cấu hình cũ sang rồi bỏ qua cảnh báo. Cần có đường thay thế, bỏ phụ thuộc hoặc chọn lại kế hoạch nâng cấp.

Trường hợp một tên cũ bị đổi tên cần được phân biệt với việc chức năng bị loại bỏ. Tên mới chưa chắc nhận mọi giá trị, dữ liệu hoặc quyền cũ theo cách tương đương.

## 3. Đối chiếu trạng thái theo release

### 3.1. Không dùng một danh sách cố định cho mọi thời điểm

Một tính năng có thể chuyển trạng thái giữa các release. Tên feature, phiên bản mặc định và điều kiện sử dụng cũng có thể thay đổi. [Release Notes của Keycloak](https://www.keycloak.org/docs/latest/release_notes/index.html) ghi nhận những thay đổi như tính năng được nâng mức hỗ trợ hoặc có phiên bản mới.

Khi chuẩn bị nâng từ S lên T, lập hai cột trạng thái. Đọc thêm các thay đổi trong khoảng S–T để không bỏ qua việc đổi tên, migration hoặc loại bỏ ở một release trung gian.

```text
Tên khả năng và tên kỹ thuật:
Feature version nếu có:
Release nguồn S và trạng thái ở S:
Release đích T và trạng thái ở T:
Default ở mỗi phía:
Cách bật/tắt được hỗ trợ ở mỗi phía:
Migration notes liên quan:
Nguồn tài liệu, phiên bản tài liệu và ngày đối chiếu:
```

### 3.2. Phân biệt tài liệu release với tài liệu phát triển

Trang có `latest` hoặc nhánh `main` có thể cập nhật về sau. Một hướng dẫn phát triển giúp hiểu chủ đích lifecycle, nhưng quyết định triển khai còn phải dựa trên tài liệu vận hành và migration của release thực tế.

Nếu thấy cách diễn đạt về mức hỗ trợ khác nhau giữa nguồn tài liệu, không chọn câu thuận tiện nhất để hợp thức hóa kế hoạch. Xác định phạm vi sản phẩm, release, đối tượng tài liệu và nguồn hỗ trợ áp dụng. Khi chưa giải quyết được, ghi điểm chưa rõ và dùng phạm vi hạn chế hơn trong kế hoạch vận hành cho đến khi có căn cứ.

Ảnh chụp một bảng feature không đủ nếu không còn biết bảng đó thuộc release nào.

## 4. Lập inventory từ cấu hình có hiệu lực đến cách sử dụng

### 4.1. Tìm ở cả nguồn build và triển khai

Tính năng có thể được chọn khi tạo optimized build, từ tham số hoặc cấu hình được quy trình triển khai cấp. Chỉ tìm một biến environment trên pod hiện tại có thể bỏ sót lựa chọn đã đóng vào artifact.

Kiểm kê các nguồn tổ chức thực sự dùng:

- Build pipeline, Containerfile và các tham số build.
- Cấu hình server được quản lý bằng mã.
- Environment và CLI do deployment/entrypoint đưa vào.
- Helm values, Operator resource hoặc công cụ triển khai tương ứng nếu có.
- Các override theo môi trường, tenant hay đợt xử lý sự cố.
- Artifact đang chạy và metadata giúp truy về cấu hình build.

Tài liệu [Configuring Keycloak](https://www.keycloak.org/server/configuration) phân biệt build options với cấu hình lúc chạy và mô tả thứ tự nguồn cấu hình. Khi một option xuất hiện ở nhiều nơi, phải xác định giá trị có hiệu lực; nhìn thấy một dòng trong file chưa đủ chứng minh server đang dùng dòng đó.

Trong inventory, ghi tham chiếu tới secret khi cần. Không gom toàn bộ environment, token hoặc khóa vào báo cáo chỉ để tìm feature flags.

### 4.2. Tìm cả mặc định và những gì đã bị tắt

Không khai báo `features` không có nghĩa server không có tính năng hoạt động. Cần lấy tập mặc định của release và kết hợp với lựa chọn bật/tắt thực tế.

Những thứ bị tắt cũng đáng ghi: có thể tổ chức đã chủ động giảm bề mặt sử dụng hoặc tránh một hành vi. Nếu mất cấu hình tắt khi nâng cấp, thiết kế vận hành có thể đổi ngoài ý định.

Ví dụ inventory:

| Khả năng | Nguồn cấu hình | Hiệu lực đã xác minh | Phụ thuộc sử dụng | Chủ sở hữu |
|---|---|---|---|---|
| F1 phiên bản cũ | Build revision B | Đang bật | Automation quản trị client | Nhóm IAM |
| F2 preview | Environment do deployment cấp | Đang bật ở môi trường thử | Một dự án thử giao thức | Nhóm tích hợp |
| F3 mặc định | Tài liệu release và artifact | Đang hoạt động | Flow đăng nhập đại diện | Nhóm nền tảng |
| F4 đã tắt | Cấu hình triển khai | Không được đưa vào sử dụng | Chưa có phụ thuộc được phê duyệt | Nhóm bảo mật |

F1–F4 là ký hiệu giả định. Không dùng bảng ví dụ này như danh mục feature thật của một release.

### 4.3. Từ “được bật” tới “được dùng”

Tìm bằng chứng ở realm/client configuration, authentication flow, permission policy, automation, tài liệu tích hợp và traffic/log được phép quan sát. Kết hợp nhiều nguồn vì mỗi nguồn có điểm mù.

Cần nhận diện cả các luồng ít chạy:

| Luồng ít xuất hiện | Vì sao dễ bỏ sót |
|---|---|
| Đăng ký hoặc khôi phục MFA | Người dùng thường ngày đã có credential |
| First broker login | Chỉ xảy ra khi liên kết tài khoản lần đầu |
| Provisioning client mới | Automation không chạy liên tục |
| Offline access | Chu kỳ sử dụng có thể dài hơn cửa sổ quan sát |
| Thao tác quản trị ủy quyền | Chỉ một số tenant hoặc người quản trị dùng |
| Failover và phục hồi | Môi trường ổn định không phát sinh thường xuyên |

Nếu chưa xác minh được chủ sở hữu một phụ thuộc, đánh dấu chưa rõ. Tắt nó ngay để “xem có ai báo lỗi” không phải phương pháp kiểm kê phù hợp với nền tảng danh tính.

## 5. Kiểm tra feature flags và feature version

### 5.1. Đọc cú pháp từ đúng binary/release

Tài liệu feature mô tả lựa chọn theo danh sách `--features`, danh sách tắt `--features-disabled` và, ở các release có hỗ trợ, option riêng `--feature-<name>`. Không đặt cùng một feature vào cả danh sách bật và tắt. Xem [Enabling and disabling features](https://www.keycloak.org/server/features).

Các mẫu sau chỉ biểu diễn cú pháp; phần trong dấu `<...>` phải được thay bằng tên/version có thật trong release đang dùng:

```text
bin/kc.sh build --features="<feature>:<version>"
bin/kc.sh build --features-disabled="<feature>"
```

Trên Windows dùng script tương ứng và quy tắc quoting của shell. Xác minh lựa chọn có trong trợ giúp/tài liệu release trước khi biến mẫu thành bước triển khai.

Việc một tên không còn hợp lệ là tín hiệu phải đọc thay đổi, không phải lý do chuyển sang một option gần giống cho đến khi process chạy.

### 5.2. Tên không kèm phiên bản có thể chọn khác sau nâng cấp

Với feature có nhiều phiên bản, tên có hậu tố phiên bản yêu cầu đúng phiên bản còn tồn tại trong runtime. Tên không có hậu tố có thể chọn phiên bản khác theo quy tắc ưu tiên của release. Xem phần [Versioning](https://www.keycloak.org/server/features#_versioning).

Hệ quả cần kiểm tra:

- Cùng chuỗi cấu hình cũ có thể dẫn đến lựa chọn hiệu lực khác khi binary thay đổi.
- Ghim một phiên bản giúp nêu rõ ý định, nhưng không giữ được phiên bản đã bị loại bỏ.
- Giữ nguyên phiên bản cũ có thể kéo dài phụ thuộc deprecated.
- Chuyển sang phiên bản mới cần xem dữ liệu, quyền và tích hợp, không chỉ thay hậu tố.

Không có quy tắc “luôn bỏ version để tự nâng” hoặc “ghim mãi version cũ” phù hợp mọi trường hợp. Cần chọn theo hợp đồng tương thích và kế hoạch chuyển đổi đã kiểm chứng.

### 5.3. Nhóm `preview` có thể mở rộng phạm vi

Tùy chọn `--features="preview"` được tài liệu mô tả là bật toàn bộ preview. Với nền tảng danh tính, cần biết chính xác tập khả năng mà nhóm này đưa vào artifact ở release đang xét.

Nếu chỉ cần đánh giá một khả năng, dùng lựa chọn cụ thể phù hợp tài liệu giúp phạm vi rõ hơn. Khi nâng release, đối chiếu lại tập hiệu lực thay vì cho rằng chuỗi `preview` giữ nguyên có nghĩa tập tính năng giữ nguyên.

Không coi nhóm này là danh sách cố định do tổ chức sở hữu. Nếu thay nhóm bằng danh sách chọn lọc, vẫn phải xác minh các tính năng thực sự cần và quan hệ phụ thuộc của chúng.

### 5.4. Tính năng được bật ở build cần artifact tương ứng

Với optimized image, build options được lưu trong artifact; thay một biến lúc chạy không phải cách chung để sửa build đã tạo. Tài liệu cấu hình mô tả việc build lại khi cần đổi giá trị build option, còn [Running Keycloak in a container](https://www.keycloak.org/server/containers) hướng dẫn đưa bước build vào quá trình tạo image.

Kế hoạch thay đổi feature phải chỉ rõ artifact mới, revision cấu hình và cách xác nhận hiệu lực. Không xây một image rồi dùng nhiều cấu hình mâu thuẫn để giả định có các tập feature khác nhau trong cùng artifact.

Nếu thay đổi feature ảnh hưởng khả năng các node cũ/mới cùng tồn tại, còn phải xác minh chiến lược cập nhật; không suy chỉ từ số release giữ nguyên rằng luôn rolling được.

## 6. Lập bản đồ chuyển trạng thái

### 6.1. Không chỉ tìm ba từ trong danh sách

Các tình huống cần đánh giá gồm:

| Từ nguồn sang đích | Câu hỏi bắt buộc |
|---|---|
| Experimental → experimental/preview | API, dữ liệu và cấu hình thử có thay đổi không? |
| Preview → supported | Tên, phiên bản, default và dữ liệu có cần chuyển đổi không? |
| Supported phiên bản cũ → deprecated | Có phiên bản thay thế nào và còn phụ thuộc gì vào bản cũ? |
| Deprecated → removed | Đã bỏ hoặc chuyển mọi phụ thuộc trước đích chưa? |
| Tên cũ → tên mới | Đây là rename, thay thế một phần hay cơ chế khác? |
| Mặc định tắt → mặc định bật | Bề mặt hành vi mới có phù hợp ý định triển khai không? |
| Cấu hình bật → cấu hình tắt | Client/flow/data hiện có phản ứng thế nào? |

Đây là ma trận câu hỏi, không khẳng định mọi chuyển trạng thái đều xảy ra hoặc đều có công cụ tự động.

### 6.2. Preview thành supported không chứng minh dữ liệu cũ đã được chuyển

Việc trưởng thành về sản phẩm và việc chuyển một hệ thống cụ thể là hai công việc khác nhau. Bản supported có thể dùng tên, representation hoặc phiên bản khác. Phải tìm hướng dẫn áp dụng cho dữ liệu và cấu hình đang có.

Cần làm rõ:

```text
Đọc được dữ liệu cũ hay cần migration?
Migration tự động hay có bước thủ công?
Có thể giữ hai cách dùng cùng lúc không?
Quyền, trust relationship và endpoint có đổi không?
Client nào phải đổi trước/sau server?
Dữ liệu mới có còn dùng được nếu quay lại không?
```

Nếu không có thông tin migration được xác nhận, không dùng suy luận “cùng chức năng nên chắc tương thích” để nối hai phía.

### 6.3. Deprecated cần kế hoạch thoát phụ thuộc

Một kế hoạch đủ cụ thể gồm:

1. Khả năng/phiên bản/cách dùng sẽ bỏ.
2. Chủ sở hữu từng client, tenant hoặc flow phụ thuộc.
3. Cơ chế thay thế và mức đáp ứng nghiệp vụ.
4. Thứ tự chuyển cấu hình, dữ liệu và ứng dụng.
5. Phép thử hợp lệ, phép thử bị từ chối và dấu hiệu quan sát.
6. Điều kiện kết thúc và thời hạn xem lại.

Khi có một phiên bản mới, đừng mặc định chỉ thay tên trong flag là hoàn tất. Đặc biệt với phân quyền quản trị, mô hình quyền cũ và mới cần được đối chiếu bằng thao tác cụ thể.

## 7. Tắt feature không phải xóa dữ liệu hay thu hồi mọi quyền

### 7.1. Tách cấu hình server khỏi trạng thái realm/client

Một server feature cung cấp khả năng ở cấp triển khai. Realm/client/flow có thể chứa cấu hình đang sử dụng khả năng đó. Khi tắt, các tham chiếu có thể cần xử lý theo hướng dẫn, thay vì tự biến mất đúng cách.

Không giả định tắt flag sẽ:

- Xóa mọi dữ liệu cũ hoặc cấu hình liên quan.
- Chuyển policy sang cơ chế thay thế.
- Xóa role/grant đã cấp ở mọi hệ thống.
- Thu hồi token đang được API xác minh độc lập.
- Dừng mọi tác vụ ở hệ thống ngoài.

Các kết quả này phải được đánh giá và thử riêng theo cơ chế thực tế.

### 7.2. Kiểm tra cả luồng cũ và luồng mới

Giả sử tắt một cơ chế cấp token cũ. Cần xác định endpoint/client nào còn gọi, token đã cấp còn được bên nhận chấp nhận đến khi nào, có refresh/offline grant liên quan không và cơ chế mới có giới hạn quyền tương đương hay chặt hơn không.

Ví dụ khác: chuyển cơ chế phân quyền quản trị. Thử đọc realm thành công chưa đủ. Cần thử tạo/sửa đối tượng thuộc phạm vi được phép, từ chối thao tác ngoài phạm vi và kiểm tra hành vi ở tenant khác.

Nếu một phép thử bị lỗi quyền, việc cấp quyền toàn cục để job chạy lại có thể che sai lệch chuyển đổi. Phải giải thích quyền nào là cần thiết trước khi thay đổi.

### 7.3. Trạng thái feature không thay kiểm soát truy cập

Bật một khả năng không có nghĩa mọi client nên được sử dụng nó. Tắt một khả năng cũng không thay thế thiết kế phân quyền trong phần còn lại của hệ thống.

Với mỗi phụ thuộc quan trọng, ghi rõ ai được gọi, điều kiện nào phải đúng, tài nguyên/tenant nào bị giới hạn và bằng chứng từ chối truy cập sai. Nhờ vậy việc kiểm tra lifecycle luôn gắn với chức năng an ninh thực tế.

## 8. Kiểm chứng trong môi trường phù hợp

### 8.1. Chuẩn bị một baseline so sánh được

Trước khi thay feature, ghi trạng thái hiệu lực và tập phép thử ở nguồn. Sau đó dùng đúng artifact/cấu hình dự kiến cho đích trong môi trường cách ly phù hợp.

Với dữ liệu production dùng để diễn tập, bảo vệ credential, thông tin cá nhân và quan hệ tin cậy. Kiểm soát egress và các luồng có thể gửi email hoặc ghi về directory thật. Một thử nghiệm chức năng có thể gây tác động bên ngoài nếu chỉ cách ly giao diện truy cập.

Không thực hiện thay đổi đầu tiên trực tiếp trên production để tìm xem tenant nào đang dùng tính năng.

### 8.2. Ma trận kiểm chứng theo mức ảnh hưởng

| Khu vực | Phép thử cần có nếu liên quan |
|---|---|
| Đăng nhập | Local login, broker login, first login và các flow tùy chỉnh |
| MFA | Enrollment, challenge, recovery, điều kiện bắt buộc theo policy |
| OIDC | Authorization, token/refresh, scope, audience, claim và logout |
| SAML | Login/logout, metadata, chữ ký/trust và ánh xạ danh tính |
| Phân quyền | Role/group, policy quản trị, thao tác bị cấm và tenant isolation |
| Provisioning | Tạo mới, cập nhật và xóa theo API/automation cần dùng |
| Phiên | Session cũ/mới, refresh, offline access và hành vi khi chuyển node |
| Vận hành | Startup, cảnh báo, health, audit và failover theo topology |
| Dữ liệu | Đối tượng trước migration và đối tượng tạo sau migration |
| Phục hồi | Hành vi sau restore với artifact/feature set phù hợp |

Không cần chạy mọi phép thử trong bảng cho một feature không liên quan. Cần giải thích phạm vi đã chọn dựa trên dependency inventory, rồi thực hiện đủ các trường hợp có tác động.

### 8.3. Cảnh báo là bằng chứng cần phân loại

Log có thể cho biết preview đang dùng, cấu hình deprecated hoặc tên không hợp lệ. Tuy nhiên, không có warning không chứng minh không có phụ thuộc: nó có thể chỉ xuất hiện ở build, chỉ xuất hiện khi gọi luồng hiếm hoặc không được log theo cách nhóm đang thu thập.

Khi gặp cảnh báo, ghi nguồn phát sinh, release, thành phần, hành động và điều kiện đóng. Không lọc bỏ thông báo chỉ để dashboard sạch trước khi biết ý nghĩa của nó.

Không đưa access token, OTP, client secret hoặc khóa vào báo cáo kiểm chứng. Lưu tham chiếu và kết quả đã giảm dữ liệu nhạy cảm phù hợp nhu cầu phân tích.

## 9. Backup và phục hồi khi đổi feature

### 9.1. Giữ bộ phần mềm, cấu hình và dữ liệu tương thích

Tài liệu [Keycloak Upgrading Guide](https://www.keycloak.org/docs/latest/upgrading/index.html) nêu giới hạn quay lại schema cũ sau nâng cấp và yêu cầu chuẩn bị backup phù hợp. Điều đó cũng quan trọng khi feature mới tạo hoặc thay đổi trạng thái dữ liệu.

Bộ phục hồi cần xác định:

- Release và artifact với tập feature đã build.
- Cấu hình có hiệu lực, provider/theme và phụ thuộc ngoài.
- Điểm dữ liệu trước chuyển đổi và cách restore đã kiểm chứng.
- Khóa/secret/trust relationship cần có hoặc cần cấp lại.
- Dữ liệu và quyết định an ninh phát sinh sau điểm backup.

Chỉ đổi lại flag cũ không phải phương án quay lại chung cho dữ liệu đã migration. Chỉ giữ image cũ cũng không đủ nếu database hoặc trạng thái bên ngoài đã đổi.

### 9.2. Đánh giá những gì có thể bị hồi sinh

Khi restore điểm cũ, quyền đã thu hồi, tài khoản đã vô hiệu hóa hoặc cấu hình trust đã đổi có thể trở lại trạng thái trước đó nếu nằm trong bộ dữ liệu khôi phục. Cần đối chiếu các thay đổi nhạy cảm trước khi mở dịch vụ.

Nếu thử nghiệm đã phát hành credential hoặc token ra ngoài, xóa môi trường thử không tự thu hồi chúng ở bên nhận. Kế hoạch kết thúc thử nghiệm phải xét thời hạn, revoke/rotation và quyền ở các hệ thống liên quan.

### 9.3. Thay đổi feature có thể ảnh hưởng chiến lược cập nhật

Các node của một cluster cần bộ cấu hình tương thích trong giai đoạn chuyển đổi. Dùng tài liệu release và công cụ kiểm tra phù hợp để đánh giá rolling/recreate khi thay feature set; không chỉ nhìn số phiên bản server.

Nếu không được hỗ trợ chạy trộn cấu hình, phải tổ chức chuyển đổi theo chiến lược được hỗ trợ. Không dùng một tenant production làm canary bằng cách đưa request của họ tới node có cấu hình không tương thích trong cùng cluster.

## 10. Quyết định cho từng phụ thuộc

### 10.1. Bốn kết quả có thể hành động

| Quyết định | Điều kiện để quyết định có giá trị |
|---|---|
| Giữ ở phạm vi đã chấp nhận | Có lý do, trạng thái xác minh, chủ sở hữu và thời điểm xem lại |
| Thay thế/chuyển phiên bản | Có đường chuyển, artifact, thứ tự và phép thử |
| Loại bỏ | Đã chứng minh không còn phụ thuộc và xử lý trạng thái còn lại |
| Tạm dừng nâng cấp liên quan | Có điểm bắt buộc chưa giải quyết, người xử lý và điều kiện mở lại |

Không cần coi mọi deprecated là sự cố khẩn cấp cùng mức. Ưu tiên theo thời điểm loại bỏ, phạm vi danh tính, đường migration, mức phơi bày và hậu quả gián đoạn. Nhưng mọi mục còn giữ đều cần một quyết định có chủ sở hữu.

### 10.2. Mẫu hồ sơ feature

Đây là mẫu tài liệu quản lý của nhóm, không phải schema cấu hình Keycloak:

```yaml
capabilityId: example-auth-capability
identity:
  technicalName: "<ten-chinh-xac>"
  featureVersion: "<phien-ban-hoac-khong-ap-dung>"
source:
  keycloakRelease: "<release-nguon>"
  documentedStatus: "<trang-thai-da-doi-chieu>"
  effectiveStateEvidenceRef: "<artifact-va-cau-hinh>"
target:
  keycloakRelease: "<release-dich>"
  documentedStatus: "<trang-thai-o-dich>"
  migrationNotesRef: "<muc-tai-lieu-lien-quan>"
usage:
  dependentClientsRef: "<inventory-client-tenant-flow>"
  ownerRef: "<chu-so-huu>"
decision:
  action: "<giu-thay-the-loai-bo-hoac-cho-xu-ly>"
  replacementRef: "<co-che-thay-the-neu-co>"
  deadlineOrReviewRef: "<moc-xu-ly>"
validation:
  positiveAndNegativeTestsRef: "<bao-cao-kiem-chung>"
  recoveryEvidenceRef: "<ke-hoach-va-ket-qua-phuc-hoi>"
  unresolvedItemsRef: "<cac-diem-chua-ro>"
```

Tránh điền “không sử dụng” chỉ vì chưa tìm thấy request. Ghi bằng chứng đã khảo sát và khoảng quan sát để người đọc hiểu giới hạn kết luận.

## 11. Ví dụ chuyển đổi trước nâng cấp

Một tổ chức có ba realm cho ba tenant. Build pipeline dùng nhóm preview từ một thử nghiệm cũ. Trong đó, tenant A đã dùng một khả năng F để automation; tenant B không dùng F nhưng có flow MFA riêng; tenant C chưa được khảo sát. Release đích có cơ chế F mới được hỗ trợ, còn cách dùng cũ được thông báo deprecated.

F là ký hiệu giả định. Bài toán không giả định F mới tự đọc được dữ liệu F cũ.

Quy trình xử lý:

1. Xác định release/digest và feature set nguồn; tìm tập được nhóm preview bật ở đúng release đó.
2. Đối chiếu tập hiệu lực đích, không chỉ so sánh chuỗi cấu hình.
3. Kiểm kê cách dùng F ở cả ba tenant, kể cả provisioning và thao tác quản trị hiếm.
4. Tìm hướng dẫn chuyển F cũ sang F mới; xác định dữ liệu, quyền và automation phải đổi.
5. Tạo artifact đích với lựa chọn có chủ ý, giữ revision cấu hình và kế hoạch phục hồi.
6. Diễn tập dữ liệu cũ, tạo đối tượng mới và thử quyền được phép/bị cấm ở từng tenant.
7. Thử MFA của tenant B để phát hiện tác động gián tiếp từ các feature khác thay đổi trong build.
8. Đóng việc khảo sát tenant C trước khi kết luận toàn hệ thống sẵn sàng.
9. Sau chuyển đổi, chứng minh không còn phụ thuộc F cũ và cập nhật inventory/runbook.

Kết quả tốt không phải chỉ là mất warning deprecated. Kết quả cần chứng minh tính năng nghiệp vụ còn đúng, quyền được giới hạn đúng và cấu hình cũ không còn là điều kiện bí mật để hệ thống hoạt động.

## 12. Bài tập áp dụng

Bạn nhận một hồ sơ nâng cấp với các kết luận:

- Không có `KC_FEATURES` trên pod nên không dùng feature tùy chọn.
- Một tính năng từng preview nay supported nên chỉ cần bỏ flag cũ.
- Một option deprecated vẫn chạy nên có thể bỏ qua trong mọi đợt nâng cấp tới.
- Tắt feature là đã thu hồi toàn bộ token và xóa dữ liệu thử.
- Build ở môi trường thử dùng `preview`; production sẽ dùng image khác nhưng giữ nguyên kết quả kiểm chứng.
- Một realm login thành công nên mọi tenant đã sẵn sàng.

**Yêu cầu:** sửa từng kết luận thành một việc kiểm tra có bằng chứng.

**Hướng phân tích:**

1. Kiểm tra cả artifact build, default và các nguồn cấu hình có hiệu lực; không chỉ environment của pod.
2. Đối chiếu tên/version, migration và dữ liệu của hai cơ chế, thử client cũ lẫn mới.
3. Tìm thông báo loại bỏ/thay thế, gắn chủ sở hữu và thời hạn xử lý; không tự bịa mốc chưa công bố.
4. Đánh giá riêng dữ liệu còn lại, grant/token, bên nhận và hệ thống ngoài.
5. Dùng đúng artifact/cấu hình dự kiến hoặc xác định lại phần kiểm chứng bị thay đổi.
6. Thử các tenant/flow khác nhau theo inventory và các trường hợp truy cập phải bị từ chối.

Một lần kiểm tra lifecycle đạt yêu cầu phải nối được **trạng thái do release công bố**, **cấu hình có hiệu lực**, **phụ thuộc sử dụng** và **bằng chứng chuyển đổi**. Khi bốn phần này rõ ràng, experimental/preview trở thành phạm vi thử nghiệm có kiểm soát, còn deprecated trở thành công việc có kế hoạch trước khi nó chặn một đợt nâng cấp cần thiết.