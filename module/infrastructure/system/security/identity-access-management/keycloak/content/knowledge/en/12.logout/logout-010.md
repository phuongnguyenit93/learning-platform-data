# Kiểm tra từ nhiều ứng dụng và nhiều thiết bị

Một nút Đăng xuất có thể hoạt động đúng trên tab vừa bấm nhưng để ứng dụng khác tiếp tục chấp nhận phiên cũ. Điều ngược lại cũng có thể xảy ra: thao tác chỉ định kết thúc một phiên lại làm người dùng mất phiên trên thiết bị khác. Cả hai đều khó phát hiện nếu chỉ kiểm tra bằng cách nhìn màn hình đổi sang trang đăng nhập.

Kiểm thử logout cần xác định **phạm vi phải bị tác động**, **phạm vi phải được giữ nguyên** và **thời hạn để từng thành phần ngừng chấp nhận phiên**. Với Keycloak làm nền tảng danh tính tập trung, các tiêu chí đó phải được kiểm tra ở cả ứng dụng, phiên SSO và đường truy cập API.

Bài học trình bày một phương pháp kiểm thử có thể tái lập cho nhiều client và nhiều phiên thiết bị. Các ví dụ dùng giao thức, phiên và hành vi quan sát được, áp dụng cho hệ thống ở nhiều ngôn ngữ lập trình.

## 1. Phân biệt thiết bị, hồ sơ trình duyệt, tab và phiên

“Đăng nhập ở hai nơi” là mô tả chưa đủ để thiết kế bài kiểm thử. Cần xác định hai nơi đó có chia sẻ cookie và phiên danh tính hay không.

| Đơn vị | Ý nghĩa trong bài kiểm thử |
|---|---|
| Thiết bị vật lý | Máy tính, điện thoại hoặc thiết bị khác |
| Hồ sơ trình duyệt | Vùng quản lý cookie và dữ liệu duyệt web tương đối độc lập |
| Tab | Một ngữ cảnh giao diện; các tab trong cùng hồ sơ thường chia sẻ cookie |
| Phiên SSO Keycloak | Trạng thái đăng nhập trung tâm được nhiều client sử dụng |
| Phiên ứng dụng | Trạng thái xác thực riêng do ứng dụng quản lý |
| Bộ token | Thông tin xác thực đã được cấp, có vòng đời và nơi lưu riêng |

Hai tab cùng hồ sơ không nên được coi ngay là hai phiên SSO độc lập. Ngược lại, cùng một máy tính có thể có nhiều phiên danh tính khi dùng các hồ sơ trình duyệt tách biệt.

Hai cửa sổ riêng tư cũng không mặc nhiên là hai vùng cookie độc lập; hành vi phụ thuộc trình duyệt và vòng đời của các cửa sổ riêng tư. Muốn một tiền điều kiện đáng tin cậy, hãy dùng các hồ sơ hoặc ngữ cảnh trình duyệt có cơ chế cách ly rõ ràng, rồi xác nhận phiên thực tế ở Keycloak.

Trong bài này, ký hiệu D1 và D2 là **hai ngữ cảnh đăng nhập độc lập đã được xác minh**, có thể nằm trên hai thiết bị thật hoặc hai hồ sơ thử nghiệm. Ký hiệu S1 và S2 là hai phiên SSO khác nhau. Không suy số lượng phiên chỉ từ số cửa sổ đang mở.

## 2. Định nghĩa thao tác logout trước khi đặt kỳ vọng

Ít nhất cần tách ba loại thao tác:

1. **Logout cục bộ ở ứng dụng A**: A hủy phiên của mình, không mặc định kết thúc SSO.
2. **Logout phiên SSO S1 tại Keycloak**: kết thúc phiên danh tính được chọn và truyền tín hiệu đến client theo tích hợp.
3. **Kết thúc nhiều phiên của một tài khoản trong realm**: phạm vi quản trị hoặc tài khoản rộng hơn một phiên hiện tại, nếu thao tác được hỗ trợ và được chọn đúng.

Một thao tác quản trị “mọi phiên trong realm” còn rộng hơn việc kết thúc các phiên của một người dùng. Không dùng các tên gọi ấy thay thế cho nhau trong kịch bản thử nghiệm.

Keycloak cho phép quan sát phiên theo người dùng và theo client; mỗi phiên người dùng có thể liên quan đến nhiều client đã truy cập. Đây là nguồn bằng chứng hữu ích để kiểm tra tiền điều kiện và phạm vi sau logout. [Quản lý phiên trong Keycloak](https://www.keycloak.org/docs/latest/server_admin/).

### Ma trận kỳ vọng cơ bản

Giả sử người dùng U đã có:

- D1 dùng S1 và đã đăng nhập vào A, B.
- D2 dùng S2 và đã đăng nhập vào A, B.
- Một người dùng V là đối chứng độc lập.

| Thao tác | A trên D1 | B trên D1 | A, B trên D2 | Người dùng V |
|---|---|---|---|---|
| Logout cục bộ A trên D1 | Phiên cục bộ đích mất hiệu lực | Theo chính sách, thông thường giữ nguyên | Giữ nguyên | Giữ nguyên |
| Logout SSO S1 | Phiên liên quan phải kết thúc theo tích hợp | Phiên liên quan phải kết thúc theo tích hợp | Giữ nguyên nếu S2 ngoài phạm vi | Giữ nguyên |
| Kết thúc mọi phiên U trong realm đã chọn | Mất hiệu lực theo phạm vi thao tác | Mất hiệu lực theo phạm vi thao tác | Mất hiệu lực theo phạm vi thao tác | Giữ nguyên |

“Mất hiệu lực” trong bảng là tiêu chí với phiên cũ và đường truy cập được bảo vệ. Nó không có nghĩa mọi giao diện phải biến mất cùng một thời điểm. Với mỗi ứng dụng, phải ghi thêm cơ chế phát hiện và thời hạn chấp nhận được.

Nếu chính sách sản phẩm khác ma trận mẫu, hãy thay kỳ vọng trước khi chạy. Không sửa kỳ vọng sau khi quan sát kết quả chỉ để coi ca thử là thành công.

## 3. Xây một môi trường thử nghiệm nhỏ nhưng đủ phân biệt

Có thể bắt đầu với mô hình sau:

```mermaid
flowchart TB
    KC[Keycloak\nRealm academy]
    D1[D1: hồ sơ độc lập\nPhiên SSO S1]
    D2[D2: hồ sơ độc lập\nPhiên SSO S2]
    A[Ứng dụng A\nOIDC, phiên backend]
    B[Ứng dụng B\nOIDC, SPA hoặc kiểu phiên khác]
    API[API được bảo vệ]
    D1 --> A
    D1 --> B
    D2 --> A
    D2 --> B
    A --> KC
    B --> KC
    A --> API
    B --> API
```

Ứng dụng A và B nên đại diện cho ít nhất hai kiểu quản lý trạng thái đang có trong sản phẩm. Nếu hệ thống thực tế có cả OIDC và SAML, bổ sung client SAML và tiêu chí riêng theo giao thức đó.

Không cần tạo hàng chục ứng dụng ngay từ đầu. Một mô hình gồm hai client, hai phiên độc lập và một tài khoản đối chứng đã có thể phát hiện nhiều lỗi về phạm vi. Sau khi mô hình nền rõ ràng, mới mở rộng theo kiến trúc thực tế.

### Ghi nhận cấu hình có ảnh hưởng

Trước lượt chạy, lưu một bản mô tả đã làm sạch gồm:

- Phiên bản Keycloak, phiên bản thư viện OIDC/SAML và bản triển khai ứng dụng.
- Issuer, realm, client và loại giao thức của từng ứng dụng.
- Cách ứng dụng quản lý phiên, token và cache phiên.
- Front-channel, back-channel hoặc cơ chế phát hiện SSO logout đang dùng.
- Thời hạn access token, phiên SSO, phiên client và giới hạn cache liên quan.
- Trình duyệt, chế độ bảo vệ theo dõi và chính sách cookie.
- Số instance ứng dụng, reverse proxy và tuyến mạng có liên quan.
- Có IdP bên ngoài, quyền offline hoặc luồng refresh nền hay không.

Không ghi client secret, cookie hoặc token thô vào bản mô tả. Mục tiêu là tái lập điều kiện, không tạo thêm nơi lưu thông tin xác thực.

## 4. Chuẩn bị tiền điều kiện bằng phiên thực tế

Một lượt chạy nên bắt đầu từ trạng thái có thể giải thích được:

1. Tạo tài khoản thử U và tài khoản đối chứng V theo cơ chế của môi trường lab.
2. Trên D1, đăng nhập A bằng U, sau đó mở B qua SSO.
3. Trên D2 độc lập, đăng nhập A và B bằng U.
4. Tạo phiên của V trong một ngữ cảnh độc lập khác.
5. Xác nhận S1 khác S2, đồng thời xác nhận A và B đã thực sự tham gia phiên tương ứng.
6. Kiểm tra một yêu cầu đến tài nguyên được bảo vệ của từng ứng dụng đều thành công trước logout.
7. Ghi thời điểm, định danh phiên dùng cho đối chiếu và số phiên đang hoạt động.

Bước 6 tránh một lỗi kết luận phổ biến: ứng dụng B vốn đã hết phiên từ trước, nhưng được tính là logout thành công do thao tác vừa thực hiện.

### Định danh nên dùng

Để đối chiếu, có thể ghi nhận các định danh đã làm mờ hoặc băm theo chính sách lab:

| Định danh | Dùng để trả lời |
|---|---|
| Issuer và client ID | Đây là phạm vi danh tính và ứng dụng nào? |
| Định danh phiên SSO có thể đối chiếu | Đây là S1 hay S2? |
| Sid OIDC, nếu ứng dụng hỗ trợ và đã lưu | Thông báo logout gắn với phiên giao thức nào? |
| Định danh phiên cục bộ | Backend có hủy phiên cũ hay vừa tạo phiên mới? |
| Mã lượt chạy | Những log nào thuộc cùng kịch bản? |
| Mốc phát hành và hết hạn của token thử nghiệm | Việc API từ chối do logout hay do token tự hết hạn? |

Không dùng email làm khóa duy nhất khi đối chiếu nhiều realm hoặc nhiều tenant. Cùng một chuỗi email không chứng minh đó là cùng subject, cùng issuer hoặc cùng phạm vi phiên.

## 5. Quan sát bốn lớp kết quả riêng

### 5.1. Trạng thái giao diện

Tên người dùng còn hiển thị hay đã mất? Chức năng riêng tư còn có thể bấm không? Cache giao diện có còn dữ liệu tài khoản cũ không?

Đây là phần quan trọng đối với người dùng nhưng chưa chứng minh backend đã kết thúc phiên. Một ứng dụng có thể ẩn menu rồi vẫn chấp nhận cookie cũ.

### 5.2. Phiên và cookie ứng dụng

Dùng phiên cũ gửi yêu cầu mới đến tài nguyên được bảo vệ. Ứng dụng cần xử lý như chưa đăng nhập theo hợp đồng của nó: API có thể trả lỗi xác thực, ứng dụng web có thể chuyển hướng sang xác thực.

Không gắn mọi ca kiểm thử với một mã HTTP duy nhất. Mã 403 có thể là người dùng đã xác thực nhưng thiếu quyền; chuyển hướng có thể tạo phiên mới. Cần phân loại theo hợp đồng và quan sát cả chuỗi điều hướng khi có.

### 5.3. Phiên SSO và khả năng tiếp tục cấp token

Kiểm tra phiên mục tiêu còn được Keycloak sử dụng không và refresh gắn với phiên đó có tiếp tục được không. Phải phân biệt refresh thông thường gắn phiên với thông tin xác thực offline nếu hệ thống có dùng.

Không lấy một lần refresh thất bại do lỗi mạng làm bằng chứng phiên đã bị thu hồi. Ghi nhận loại lỗi, trạng thái phía Keycloak và điều kiện kết nối.

### 5.4. Access token đã phát hành và API

Đánh giá token cũ theo chính sách API. Nếu API chỉ xác minh JWT cục bộ, việc token còn được chấp nhận trong thời gian còn hạn có thể phù hợp thiết kế hiện tại; nếu yêu cầu sản phẩm là chặn sớm hơn, đó là khoảng trống cần xử lý.

Tài liệu Keycloak lưu ý thao tác sign out mọi phiên không tự thu hồi ngay các access token đang lưu hành. Không dùng việc phiên biến mất trong màn hình quản trị làm bằng chứng mọi API đã từ chối token cũ. [Giới hạn của sign out phiên Keycloak](https://www.keycloak.org/docs/latest/server_admin/).

## 6. Kịch bản 1: logout cục bộ tại A trên D1

Mục tiêu là xác nhận tác động hẹp đúng như thiết kế.

### Trình tự

1. Hoàn thành tiền điều kiện, xác nhận A và B trên cả D1, D2 đang dùng được.
2. Gọi hành động được định nghĩa rõ là logout cục bộ tại A trên D1.
3. Ghi mốc thời gian backend A đã hủy phiên, nếu có bằng chứng đó.
4. Dùng định danh phiên A cũ kiểm tra tài nguyên được bảo vệ.
5. Kiểm tra B trên D1 và cả A, B trên D2.
6. Quan sát S1, S2 tại Keycloak mà chưa chủ động đăng nhập lại ở A.
7. Sau khi thu đủ kết quả phiên cũ, bắt đầu một lần đăng nhập mới ở A để kiểm tra trải nghiệm SSO.

### Kết quả cần phân biệt

Nếu cookie cũ của A vẫn được chấp nhận, việc hủy phiên có vấn đề. Nếu cookie cũ bị từ chối nhưng A tự điều hướng qua Keycloak và tạo phiên mới nhờ SSO còn hiệu lực, đó là hai sự kiện khác nhau.

Vì vậy, cần so sánh định danh phiên A trước và sau, không chỉ quan sát “trang vẫn đăng nhập”. Bài kiểm thử nên ghi rõ sự kiện tạo phiên mới để tránh quy kết sai.

Ở kịch bản này, B và D2 đóng vai trò đối chứng phạm vi. Nếu chúng bị logout ngoài kỳ vọng, cần xem thao tác thực tế có vô tình gọi logout SSO hoặc dùng truy vấn hủy mọi phiên của subject hay không.

## 7. Kịch bản 2: kết thúc SSO S1 từ D1

Mục tiêu là xác nhận logout lan đến các client trong S1 và không lan sang S2 ngoài phạm vi.

### Trình tự

1. Khôi phục trạng thái nền bằng một lượt đăng nhập mới có định danh rõ ràng.
2. Xác nhận S1 và S2 độc lập, cả A và B đều có phiên hoạt động liên quan.
3. Thực hiện luồng logout SSO của S1 từ A trên D1.
4. Ghi nhận kết quả ở Keycloak và thông báo logout mà A, B nhận được theo cơ chế tích hợp.
5. Kiểm tra yêu cầu bằng phiên cũ trên A và B ở D1.
6. Kiểm tra phiên đối chứng trên D2 và của V.
7. Theo dõi token cũ ở API theo cửa sổ thời gian đã định.
8. Chỉ sau đó mới kiểm tra một lần đăng nhập mới để xác nhận trải nghiệm quay lại.

Nếu B dùng back-channel, cần đối chiếu thông báo đã được xác minh với việc hủy phiên thực tế. Một log “HTTP 200” từ endpoint B chưa cho biết B có tìm đúng sid hay đã vô hiệu hóa kho phiên trên mọi instance.

Nếu B dùng front-channel, thử thêm việc đóng tab hoặc chặn điều kiện trình duyệt liên quan. Không mặc định logout của một phiên đã được mọi ứng dụng nhận chỉ vì trang logout trung tâm hiển thị thành công.

Keycloak mô tả back-channel là đường liên lạc trực tiếp đến client, trong khi front-channel phụ thuộc trình duyệt của phiên liên quan. Do đó cần kiểm thử cả logout từ trình duyệt và logout khởi tạo từ quản trị theo cơ chế thực tế. [OIDC logout trong Keycloak](https://www.keycloak.org/docs/26.8.0/server_admin/).

## 8. Kịch bản 3: kết thúc nhiều phiên của U

Mục tiêu là kiểm tra chức năng mà sản phẩm mô tả như “đăng xuất trên các thiết bị” hoặc thao tác quản trị tương đương.

Trước khi chạy, chuyển mô tả thành phạm vi cụ thể:

```text
Tài khoản: U
Issuer/realm: academy
Phạm vi: các phiên đang hoạt động của U trong realm này
Ngoài phạm vi: người dùng V, realm khác, các thông tin xác thực
             hoặc phiên bên ngoài chưa được chức năng cam kết xử lý
```

Trong môi trường thử nghiệm, chọn đúng thao tác áp dụng cho U. Một chức năng kết thúc mọi phiên của realm có thể ảnh hưởng cả V và không phù hợp để chứng minh hành vi chỉ dành cho U.

### Các điểm cần kiểm tra

- Cả S1 và S2 có được kết thúc theo phạm vi đã chọn không?
- A và B trên D1, D2 có ngừng chấp nhận phiên cũ trong thời hạn cam kết không?
- Các client có loại giao thức khác nhau được xử lý ra sao?
- V có còn dùng được phiên hợp lệ không?
- Phiên của U tại realm khác có giữ nguyên nếu nằm ngoài phạm vi không?
- Token và thông tin xác thực offline được xử lý đúng chính sách riêng không?

Tên thiết bị hiển thị trong giao diện không luôn là định danh đủ chính xác cho bài kiểm thử. Hãy đối chiếu với phiên thực tế, thời điểm đăng nhập, client và dữ liệu quan sát được phù hợp.

## 9. Đo độ trễ mà không làm thay đổi đối tượng thử nghiệm

Một hệ thống có thể cam kết hủy phiên ứng dụng trong vài giây nhưng chỉ ngừng chấp nhận access token ở API khi token hết hạn. Hãy đo từng mốc riêng:

```text
t_request        Người dùng hoặc quản trị viên gửi yêu cầu logout
t_sso_ended      Có bằng chứng phiên SSO đã kết thúc
t_notice_seen    Ứng dụng nhận thông báo liên quan
t_local_invalid  Phiên cục bộ không còn được chấp nhận
t_ui_updated     Giao diện phản ánh trạng thái đã logout
t_api_rejects    API bắt đầu từ chối thông tin xác thực cũ
```

Không phải triển khai nào cũng quan sát được mọi mốc. Nếu thiếu bằng chứng, ghi “không quan sát được” thay vì điền thời điểm suy đoán.

Ví dụ số liệu tự tạo cho một lượt thử:

| Mốc | Thời gian tương đối |
|---|---:|
| Gửi yêu cầu logout | 0,0 giây |
| SSO kết thúc được ghi nhận | 0,4 giây |
| B nhận thông báo | 0,6 giây |
| Yêu cầu dùng phiên B cũ bị từ chối | 0,8 giây |
| Giao diện B cập nhật | 2,1 giây |
| JWT cũ bị API từ chối do hết hạn | 180,0 giây |

Số liệu này không phải đặc tính mặc định của Keycloak. Nó minh họa vì sao một nhãn “logout mất 180 giây” là chưa đủ: phiên B đã bị hủy sớm, nhưng đường API còn một cửa sổ khác.

### Lấy mẫu và độ chính xác

Nếu kiểm tra mỗi hai giây, chỉ có thể kết luận thời điểm thay đổi nằm trong khoảng giữa hai lần kiểm tra liên tiếp. Không báo độ chính xác mili giây từ một bộ kiểm tra có chu kỳ vài giây.

Các đồng hồ ở Keycloak, ứng dụng và thiết bị đo cần được đối chiếu đủ tốt để giải thích thứ tự. Cần tính cả độ lệch đồng hồ và độ trễ thu thập log khi so sánh mốc từ nhiều máy.

### Tránh làm mới trạng thái trong lúc đo

Bộ kiểm tra có thể vô tình:

- Tự refresh token trước mỗi request, khiến không còn đang thử token cũ.
- Tự chạy luồng đăng nhập và tạo phiên SSO mới.
- Tự đi theo redirect, biến kết quả chưa đăng nhập thành một lượt xác thực thành công.
- Gửi hoạt động nền làm thay đổi thời gian idle của phiên đối chứng.

Đối với phép đo phiên cũ, cố định thông tin xác thực hoặc ngữ cảnh cần thử, tắt hoặc tách các hành vi tự phục hồi theo thiết kế lab. Đối với phép đo trải nghiệm người dùng, lại cần giữ hành vi thật. Hai mục tiêu nên được chạy thành hai phần riêng có ranh giới rõ ràng.

## 10. Ma trận mở rộng theo điều kiện thực tế

Không cần thử mọi tổ hợp ngay lập tức. Ưu tiên tổ hợp có thể làm thay đổi cơ chế logout hoặc phạm vi phiên.

| Trục kiểm thử | Các giá trị tiêu biểu |
|---|---|
| Loại client | Backend có kho phiên, SPA, ứng dụng di động, SAML service provider |
| Khởi tạo logout | Người dùng ở A, Account Console, quản trị viên |
| Cơ chế thông báo | Back-channel, front-channel, phát hiện phiên theo cơ chế client |
| Ngữ cảnh trình duyệt | Cùng hồ sơ, hồ sơ độc lập, hạn chế cookie bên thứ ba |
| Hoạt động của ứng dụng | Tab đang mở, tab ngủ, ứng dụng nền, ứng dụng đã đóng |
| Kết nối | Bình thường, client nhận thông báo tạm ngắt mạng, thiết bị offline |
| Triển khai | Một instance, nhiều instance, nhiều tuyến qua load balancer |
| Danh tính | Mật khẩu trực tiếp, IdP bên ngoài, nhiều realm/tenant |
| Thời điểm cạnh tranh | Đang refresh, đang gọi API, đang đăng nhập lại |

Tài liệu JavaScript adapter Keycloak lưu ý rằng khi cookie bên thứ ba bị chặn, Session Status iframe có thể không hoạt động và client có thể chỉ phát hiện logout khi refresh access token. Vì vậy, kết quả một trình duyệt không đại diện cho mọi chính sách trình duyệt khác. [Giới hạn trình duyệt của JavaScript adapter](https://www.keycloak.org/securing-apps/javascript-adapter).

Với thiết bị offline, không đòi hỏi giao diện nhận thông báo tức thời qua mạng đã mất. Tiêu chí cần xác định là khi thiết bị kết nối lại, khi gọi API mới hoặc khi cần refresh, phiên cũ có tiếp tục được chấp nhận hay không, và dữ liệu offline cục bộ được xử lý theo chính sách nào.

Với IdP bên ngoài, Keycloak logout xong nhưng IdP còn phiên có thể làm lần đăng nhập mới diễn ra rất nhanh. Đó là vấn đề cần ghi nhận riêng, không đủ để kết luận phiên Keycloak cũ vẫn tồn tại.

## 11. Ghi kết quả theo kỳ vọng và bằng chứng

Một bản ghi lượt thử nên đủ để người khác hiểu kết luận mà không cần xem lại toàn bộ video hoặc log thô:

```yaml
runId: logout-scope-017
scenario: logout SSO S1 từ ứng dụng A trên D1
subjectAlias: user-U
realmAlias: academy
baseline:
  D1: S1, A và B hoạt động
  D2: S2, A và B hoạt động
  control: user-V hoạt động
expectation:
  target: S1 và phiên ứng dụng liên quan
  preserved: S2 và user-V
  localSessionDeadlineSeconds: 5
observation:
  A_D1: phiên cũ bị từ chối
  B_D1: phiên cũ bị từ chối sau 0.8 giây
  A_D2: tiếp tục hoạt động
  B_D2: tiếp tục hoạt động
  control: tiếp tục hoạt động
  apiOldToken: còn hiệu lực đến mốc hết hạn đã ghi
result: đánh giá theo từng tiêu chí đã thống nhất
```

Đây là mẫu mô tả, không phải file cấu hình của Keycloak. Các thời hạn và kết quả phải đến từ yêu cầu sản phẩm và lượt chạy thật.

Không kết luận toàn bộ lượt thử PASS nếu một phần chưa được kiểm chứng. Có thể ghi riêng:

- Phạm vi SSO: đạt.
- Hủy phiên cục bộ: đạt.
- Không tác động D2: đạt.
- Từ chối token cũ trước thời hạn nghiệp vụ: chưa đạt.
- Dọn dữ liệu giao diện khi tab thức lại: chưa kiểm tra.

Cách báo cáo này giúp nhóm biết cần sửa ở đâu, thay vì tranh luận một nút logout có “hoạt động” hay không.

## 12. Chẩn đoán từ tổ hợp kết quả

| Kết quả quan sát | Hướng điều tra |
|---|---|
| A đã logout, B còn phiên, S1 vẫn tồn tại | Thao tác có thể chỉ là logout cục bộ hoặc bước kết thúc SSO chưa hoàn tất |
| S1 không còn, B vẫn chấp nhận cookie cũ | Cơ chế thông báo, xác minh, ánh xạ phiên hoặc cache B |
| B có log nhận thông báo nhưng không phiên nào thay đổi | Dữ liệu sid/sub và ánh xạ issuer/client |
| Chỉ request qua một số instance còn thành công | Kho phiên và cache giữa các instance |
| D2 bị logout khi chỉ nhắm S1 | Truy vấn hủy phiên quá rộng hoặc chọn nhầm thao tác quản trị |
| V cũng bị logout | Phạm vi thao tác có thể là realm hoặc logic hủy phiên dùng chung sai |
| Giao diện logout nhưng API còn chấp nhận JWT | Phân biệt trạng thái UI, phiên ứng dụng và chính sách token của API |
| API từ chối nhưng giao diện còn dữ liệu riêng | Vòng đời giao diện, cache và xử lý tab hoạt động lại |
| Đăng nhập lại ngay sau logout | Kiểm tra có phiên mới, SSO còn, IdP ngoài còn hoặc route tự login |
| Kết quả thay đổi theo trình duyệt | Kiểm tra cookie, iframe, CSP và cơ chế client thực tế |

Không thay đổi nhiều cấu hình cùng lúc khi chẩn đoán. Ví dụ, nếu vừa giảm hạn token, vừa bật back-channel, vừa xóa cache, khó biết thay đổi nào thực sự khắc phục lỗi. Tạo một giả thuyết, thay đổi yếu tố liên quan trong lab rồi chạy lại ca nhỏ nhất có thể phân biệt giả thuyết đó.

Một lượt logout có thể được đánh giá chính xác khi biết phiên nào đã tồn tại trước đó, thao tác nhắm phạm vi nào, thông tin xác thực cũ bị từ chối ở đâu và phiên ngoài phạm vi có còn hoạt động hay không. Kiểm thử nhiều ứng dụng và nhiều thiết bị là cách biến những cam kết ấy thành bằng chứng quan sát được.