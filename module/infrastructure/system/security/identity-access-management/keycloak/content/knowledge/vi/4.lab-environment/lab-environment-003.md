# Tạo tài khoản quản trị ban đầu và bảo vệ thông tin đăng nhập

Một hệ thống Keycloak mới cần một điểm khởi đầu để người vận hành vào Admin Console, tạo realm và thiết lập quyền quản trị lâu dài. Điểm khởi đầu này có quyền rất lớn, vì vậy bài thực hành phải bao gồm cả việc thu hồi nó sau khi đã có phương thức truy cập thường trực được bảo vệ.

Bài học thuộc chương **Môi trường thực hành**, hướng dẫn vòng đời từ bootstrap đến tài khoản quản trị cá nhân có MFA. Các nguyên tắc áp dụng cho hệ thống danh tính dùng chung, không phụ thuộc ngôn ngữ hay framework của ứng dụng tích hợp.

## 1. Kết quả thực hành cần đạt

Khi hoàn thành, người học có thể:

- Tạo tài khoản quản trị tạm cho một môi trường Keycloak mới.
- Nhập mật khẩu mà không ghi giá trị trực tiếp vào câu lệnh được lưu trong lịch sử shell.
- Đăng nhập đúng Admin Console và đúng realm quản trị.
- Tạo tài khoản quản trị thường trực, cấp quyền có chủ đích và cấu hình MFA.
- Kiểm chứng tài khoản mới trong một phiên trình duyệt độc lập.
- Thu hồi tài khoản tạm và loại bỏ cấu hình bootstrap không còn cần thiết.
- Phân biệt bootstrap lần đầu, đổi mật khẩu và khôi phục quyền quản trị bị mất.

Môi trường ví dụ là container Keycloak chạy cục bộ, chỉ công bố cổng trên loopback. Đây là lab; hệ thống production cần HTTPS, đường quản trị được kiểm soát, DB bền vững và quy trình quản lý secret tương ứng.

## 2. Hiểu đúng tài khoản bootstrap

### 2.1. Tài khoản tạm là cầu nối đến quản trị thường trực

Các phiên bản Keycloak có cơ chế bootstrap hiện hành hỗ trợ tạo **temporary admin account**. Tài khoản này dùng trong thời gian cần thiết để thiết lập quyền quản trị lâu dài, sau đó phải được người vận hành xóa; không mặc định nó tự hết hạn và tự biến mất.

Bootstrap tại startup dùng cho lần khởi tạo khi `master` realm chưa tồn tại. Nếu cần phục hồi một hệ thống đã có realm và đã mất quyền quản trị, phải dùng quy trình phục hồi được hỗ trợ, thay vì cứ sửa biến bootstrap rồi restart. [Hướng dẫn bootstrap và khôi phục quản trị](https://www.keycloak.org/server/bootstrap-admin-recovery).

Không chuyển đổi tài khoản bootstrap thành tài khoản dùng chung của cả đội. Mỗi người quản trị cần danh tính có thể truy vết; tác vụ tự động hóa cần một chủ thể và credential riêng phù hợp với tác vụ.

### 2.2. Hai nghĩa khác nhau của “temporary”

| Khái niệm | Ý nghĩa | Cách xử lý |
|---|---|---|
| Temporary admin account | Tài khoản được tạo để bootstrap hoặc phục hồi | Hoàn tất công việc rồi xóa tài khoản tạm |
| Mật khẩu có cờ Temporary | Credential buộc người dùng đổi ở lần đăng nhập tiếp theo | Chọn theo quy trình giao mật khẩu ban đầu |

Tắt cờ `Temporary` của một password không đồng nghĩa đã biến tài khoản bootstrap thành tài khoản quản trị thường trực. Ngược lại, một tài khoản thường trực vẫn có thể được cấp mật khẩu tạm trong lần giao tài khoản đầu tiên.

### 2.3. Tạo người dùng và cấp quyền là hai bước

Một user có thể đăng nhập realm nhưng chưa có quyền quản trị. Quyền phải đến từ role hoặc cơ chế phân quyền đã cấu hình, và được máy chủ kiểm tra khi gọi chức năng quản trị.

Ví dụ, user `phuong.platform-admin` được tạo trong `master` chưa chắc được phép quản lý mọi realm. Không lấy việc “đăng nhập thành công” làm bằng chứng quyền đã được cấp đúng.

## 3. Chuẩn bị lab và thông tin không được ghi vào báo cáo

Cần có:

- Container runtime đang hoạt động trên máy thực hành.
- Một phiên bản Keycloak đã chọn và kiểm thử; thay placeholder trong lệnh bằng tag hoặc digest thật.
- Cổng `8080` trên loopback chưa bị dịch vụ khác sử dụng.
- Trình quản lý mật khẩu hoặc cơ chế tương đương để tạo và lưu credential riêng cho lab.
- Ứng dụng tạo OTP hoặc phương thức MFA tương thích với chính sách được chọn.

Tên tài nguyên dùng xuyên suốt:

```text
Container: keycloak-admin-lab
Volume dữ liệu lab: keycloak-admin-lab-data
User bootstrap: bootstrap-lab
User quản trị thường trực: phuong.platform-admin
URL lab: http://localhost:8080
Realm quản trị trong bài: master
```

Các tên trên chỉ là ví dụ. Nếu đã có container hoặc volume cùng tên, kiểm tra chúng thuộc bài lab này trước khi thao tác; không xóa tài nguyên cũ để làm mất lỗi trùng tên.

Có thể ghi trong báo cáo: phiên bản image, URL, username, thời điểm cấp/thu hồi quyền và kết quả kiểm chứng. Không ghi mật khẩu, mã OTP, QR đăng ký MFA, seed OTP, cookie phiên hoặc token quản trị.

## 4. Bước 1 — Tạo credential bootstrap riêng

Tạo một mật khẩu dài, khó đoán, duy nhất cho lab và lưu trong trình quản lý mật khẩu. Không dùng lại mật khẩu tài khoản cá nhân, tài khoản quản trị thường trực hoặc một chuỗi mẫu phổ biến.

Tránh viết giá trị thật trong lệnh như sau:

```text
--env KC_BOOTSTRAP_ADMIN_PASSWORD=<mat-khau-viet-truc-tiep>
```

Một giá trị literal có thể xuất hiện trong lịch sử shell, ảnh chụp màn hình, tài liệu hướng dẫn hoặc log của công cụ chạy lệnh. Mục tiêu của bước tiếp theo là tránh để giá trị đó nằm trực tiếp trong câu lệnh nhập vào shell; điều này không khiến biến môi trường trở thành kho bí mật tuyệt đối.

Không gửi mật khẩu qua chat để “xác nhận đã tạo đúng”. Kiểm tra bằng việc đăng nhập và kiểm chứng quyền, không bằng việc công khai credential.

## 5. Bước 2 — Khởi động Keycloak mới bằng biến bootstrap

Keycloak hỗ trợ `KC_BOOTSTRAP_ADMIN_USERNAME` và `KC_BOOTSTRAP_ADMIN_PASSWORD` cho việc cung cấp credential ban đầu. Với container, đây là một cách tránh phụ thuộc giao diện tạo admin chỉ được cho phép trong điều kiện truy cập cục bộ của máy chủ. [Hướng dẫn cấu hình quản trị ban đầu](https://www.keycloak.org/server/configuration), [hướng dẫn container](https://www.keycloak.org/server/containers).

### 5.1. Ví dụ PowerShell

Đoạn lệnh dưới đây giả định hai biến môi trường bootstrap chưa được dùng cho một công việc khác trong shell hiện tại. Thay `<VERSION_DA_KIEM_THU>` bằng phiên bản thật trước khi chạy.

```powershell
$bootstrapSecure = Read-Host 'Nhap mat khau bootstrap lab' -AsSecureString

try {
    $env:KC_BOOTSTRAP_ADMIN_USERNAME = 'bootstrap-lab'
    $env:KC_BOOTSTRAP_ADMIN_PASSWORD = [System.Net.NetworkCredential]::new(
        '', $bootstrapSecure
    ).Password

    docker run --detach --name keycloak-admin-lab `
        --publish 127.0.0.1:8080:8080 `
        --mount type=volume,source=keycloak-admin-lab-data,target=/opt/keycloak/data `
        --env KC_BOOTSTRAP_ADMIN_USERNAME `
        --env KC_BOOTSTRAP_ADMIN_PASSWORD `
        quay.io/keycloak/keycloak:<VERSION_DA_KIEM_THU> start-dev

    if ($LASTEXITCODE -ne 0) {
        throw 'Khong khoi tao duoc container Keycloak lab'
    }
}
finally {
    Remove-Item Env:\KC_BOOTSTRAP_ADMIN_USERNAME -ErrorAction SilentlyContinue
    Remove-Item Env:\KC_BOOTSTRAP_ADMIN_PASSWORD -ErrorAction SilentlyContinue
    Remove-Variable bootstrapSecure -ErrorAction SilentlyContinue
}
```

Cách đọc ví dụ:

- `Read-Host -AsSecureString` không hiển thị nội dung nhập như văn bản thường trên terminal.
- Docker nhận biến có sẵn bằng tên; mật khẩu không được viết literal vào tham số shell.
- Để truyền qua biến môi trường, giá trị vẫn được chuyển thành chuỗi rõ trong tiến trình. Đây không phải bảo đảm xóa sạch mọi bản sao khỏi bộ nhớ.
- `finally` loại bỏ biến khỏi shell sau thao tác, kể cả khi có lỗi.
- `127.0.0.1:8080:8080` giới hạn cổng lab trên loopback máy chạy container.
- Volume có tên giữ dữ liệu lab qua việc thay container; nó không biến DB development thành thiết kế production.

### 5.2. Biến đã xóa khỏi shell chưa có nghĩa secret biến mất

Biến môi trường của container đã tạo vẫn có thể nằm trong cấu hình mà container runtime quản lý. Người có quyền quản trị runtime có thể đọc dữ liệu nhạy cảm qua cơ chế kiểm tra container hoặc truy cập host.

Vì vậy:

- Không đưa đầu ra `docker inspect` nguyên vẹn vào báo cáo.
- Không cho người không cần thiết quyền quản trị Docker hoặc host.
- Sau bootstrap, thay container bằng cấu hình không chứa credential bootstrap nếu cần tiếp tục dùng môi trường.
- Thu hồi tài khoản tạm ở Keycloak; xóa một biến không tự thu hồi tài khoản đã tồn tại trong DB.

Với production, dùng cơ chế cấp secret của nền tảng triển khai và kiểm soát quyền đọc tương ứng. Không đưa secret vào image, repository hoặc file Compose chia sẻ.

### 5.3. Xác nhận khởi động mà không lộ thông tin

Có thể kiểm tra trạng thái và log của đúng container lab:

```powershell
docker ps --filter name=keycloak-admin-lab
docker logs --tail 100 keycloak-admin-lab
```

Không cần bật dump toàn bộ môi trường để xem server đã lên chưa. Khi đọc log, kiểm tra lỗi DB, quyền ghi thư mục dữ liệu hoặc cấu hình; không kỳ vọng log sẽ in mật khẩu để đối chiếu.

Nếu volume đã chứa `master` realm từ lần chạy trước, đây không còn là lần bootstrap mới. Không suy ra rằng đổi hai biến môi trường sẽ đổi password của admin hiện có.

## 6. Bước 3 — Đăng nhập đúng Admin Console

Mở:

```text
http://localhost:8080/admin/
```

Đăng nhập bằng user bootstrap và mật khẩu vừa nhập. Xác nhận:

1. URL thuộc đúng lab trên máy của bạn.
2. Giao diện đang ở ngữ cảnh `master` realm như dự kiến.
3. User đang sử dụng là tài khoản bootstrap.
4. Nếu phiên bản có banner/nhãn tài khoản tạm, đọc đúng ý nghĩa và tiếp tục kế hoạch thay thế.

`master` là realm quản trị quan trọng trong mô hình này. Các realm nghiệp vụ nên được tạo và quản lý theo phạm vi riêng; không đặt toàn bộ học viên và ứng dụng học tập vào `master` chỉ để tiện thao tác. [Hướng dẫn quản trị và master realm](https://www.keycloak.org/docs/latest/server_admin/).

Tên và vị trí nút trên console có thể khác theo phiên bản. Khi giao diện đổi, bám vào tài nguyên cần quản lý: user trong realm nào, credential nào và role mapping nào; không bấm theo một ảnh chụp cũ mà bỏ qua ngữ cảnh.

## 7. Bước 4 — Tạo quản trị viên thường trực

Bài lab cần một tài khoản thường trực có quyền quản trị toàn hệ thống để thay thế bootstrap. Đây là mục đích cụ thể của tài khoản này; không phải quy tắc cấp cùng mức quyền cho mọi người vận hành.

### 7.1. Tạo user trong realm quản trị

Trong `master` realm:

1. Mở danh sách người dùng và tạo user mới.
2. Đặt username mang danh tính cá nhân, ví dụ `phuong.platform-admin`.
3. Điền thông tin cần thiết theo chính sách lab.
4. Bật tài khoản và lưu.
5. Kiểm tra lại ID, username và realm của user vừa tạo trước khi cấp quyền.

Không dùng một tài khoản chung tên `admin` cho tất cả thành viên trong nhóm. Khi mọi người dùng cùng credential, việc truy vết thao tác và thu hồi quyền của một cá nhân trở nên khó chính xác.

### 7.2. Thiết lập credential ban đầu

Trong phần credential của user mới, thiết lập mật khẩu bằng quy trình được hỗ trợ. Có hai tình huống khác nhau:

- Tự tạo tài khoản cho mình trong lab: có thể đặt mật khẩu thường trực đã tạo và lưu riêng.
- Cấp tài khoản cho người khác: áp dụng quy trình bàn giao và yêu cầu đổi mật khẩu phù hợp; không dùng mật khẩu dùng chung cho cả nhóm.

Mật khẩu của user thường trực phải khác mật khẩu bootstrap. Nếu tài khoản dùng IdP hoặc phương thức passwordless theo thiết kế khác, phải kiểm chứng đường đăng nhập đó và đường phục hồi tương ứng; không giả định luôn cần thêm một password cục bộ.

### 7.3. Gán quyền đúng phạm vi

Để tạo quản trị viên toàn hệ thống trong mô hình `master` của lab, gán realm role `admin` của `master` cho user đã chọn. Vai trò này mang quyền rất rộng; tài liệu Keycloak mô tả người có role `admin` là superuser có quyền quản lý mọi realm. [Quyền quản trị trong master realm](https://www.keycloak.org/docs/26.4.7/server_admin/index.html).

Khi thao tác role mapping:

- Xác nhận đang sửa đúng user.
- Phân biệt realm role với client role.
- Không chọn một role cùng tên thuộc một client khác chỉ vì kết quả tìm kiếm giống nhau.
- Kiểm tra lại role đã gán và hiểu phạm vi quyền hiệu lực của nó.

Ở hệ thống thực tế, người chỉ quản lý user của một realm nên nhận quyền tương ứng với nhiệm vụ và phạm vi đó. Tài khoản có quyền toàn hệ thống không nên là lựa chọn mặc định cho công việc hỗ trợ thường ngày.

## 8. Bước 5 — Đăng ký và kiểm chứng MFA

Mật khẩu mạnh vẫn có thể bị lộ qua phishing, thiết bị bị xâm nhập hoặc thao tác chia sẻ nhầm. Quản trị danh tính cần yếu tố xác thực bổ sung hoặc phương thức mạnh phù hợp với rủi ro.

### 8.1. Chuẩn bị chính sách trước khi đăng ký

Xác định phương thức mà môi trường hỗ trợ, ví dụ OTP hoặc WebAuthn. Với OTP, quy trình thường bao gồm yêu cầu cấu hình OTP cho user và hoàn tất đăng ký bằng ứng dụng xác thực.

Có thể dùng required action phù hợp, chẳng hạn `Configure OTP`, để yêu cầu người dùng đăng ký. Tuy nhiên, **đã có credential MFA** và **luồng đăng nhập thật sự bắt buộc dùng MFA** là hai điều cần kiểm tra riêng.

Một flow khác hoặc một đường broker khác có thể có hành vi khác. Không chỉ thấy QR đã quét thành công rồi kết luận mọi đường đăng nhập quản trị đã được bảo vệ.

### 8.2. Đăng ký bằng tài khoản mới

Thực hiện trên phiên đăng nhập của chính quản trị viên thường trực:

1. Đi qua bước yêu cầu đăng ký phương thức đã chọn.
2. Với OTP, thêm tài khoản vào ứng dụng xác thực và xác nhận bằng mã hợp lệ.
3. Đặt tên thiết bị nếu giao diện hỗ trợ để dễ quản lý sau này.
4. Hoàn tất bước đăng ký và lưu thông tin phục hồi theo chính sách.

QR hoặc seed OTP cho phép tạo mã trong tương lai; chúng là secret dài hạn. Không đưa ảnh QR lên bài báo cáo, hệ thống ticket hoặc nơi chia sẻ tài liệu học tập.

Mã OTP đang hiển thị cũng không được gửi cho người hỗ trợ. Việc kiểm tra thành công phải diễn ra tại màn hình của hệ thống đúng URL, không phải bằng cách nhờ người khác nhập mã hộ.

### 8.3. Kiểm tra lại bằng phiên độc lập

Giữ phiên bootstrap đang mở cho đến khi tài khoản mới đã được kiểm chứng. Sau đó mở cửa sổ riêng tư hoặc hồ sơ trình duyệt khác:

1. Truy cập Admin Console của đúng lab.
2. Đăng nhập bằng `phuong.platform-admin`.
3. Xác nhận luồng yêu cầu yếu tố bổ sung theo chính sách.
4. Xác nhận có thể thực hiện một thao tác đọc quản trị phù hợp.
5. Kiểm tra user hiển thị trong phiên là tài khoản mới, không phải bootstrap được SSO tự đăng nhập lại.

Không dùng một tab mới trong cùng phiên trình duyệt làm bằng chứng duy nhất, vì cookie SSO có thể được tái sử dụng. Cũng không cần sửa dữ liệu quan trọng để chứng minh quyền; một thao tác đọc đúng phạm vi thường đủ cho bước kiểm tra ban đầu.

## 9. Bước 6 — Thu hồi tài khoản bootstrap

Chỉ thực hiện sau khi tài khoản thường trực và MFA đã được kiểm chứng độc lập.

Từ phiên của quản trị viên thường trực:

1. Tìm đúng user bootstrap trong `master`.
2. Đối chiếu username và thông tin tài khoản để tránh xóa nhầm.
3. Kết thúc các phiên của tài khoản tạm theo khả năng được hỗ trợ.
4. Xóa tài khoản bootstrap theo quy trình của môi trường.
5. Kiểm tra lại danh sách user và thử một lần đăng nhập mới của bootstrap trong phiên riêng.

Kết quả mong đợi là tài khoản tạm không thể tạo phiên đăng nhập quản trị mới. Không cam kết một thao tác thu hồi sẽ làm mọi bản token đã phát hành ở mọi nơi mất tác dụng tức thời; quản lý phiên và vòng đời token vẫn phải được hiểu theo chính sách.

### 9.1. Làm sạch cấu hình container giữ credential bootstrap

Ví dụ lab dùng volume riêng để có thể thay container mà giữ dữ liệu. Sau khi xác nhận đúng tên tài nguyên và tài khoản thường trực hoạt động, có thể dừng rồi xóa **đúng container lab**, giữ nguyên volume dữ liệu:

```powershell
docker stop keycloak-admin-lab
docker rm keycloak-admin-lab
```

Sau đó tạo lại container cùng image và cùng volume nhưng không truyền biến bootstrap:

```powershell
docker run --detach --name keycloak-admin-lab `
    --publish 127.0.0.1:8080:8080 `
    --mount type=volume,source=keycloak-admin-lab-data,target=/opt/keycloak/data `
    quay.io/keycloak/keycloak:<VERSION_DA_KIEM_THU> start-dev
```

Đây là thao tác có gián đoạn trong lab một instance. Không chạy nguyên quy trình đó vào production; ở production cần kế hoạch thay workload và cấu hình có kiểm soát.

Sau khi tạo lại, đăng nhập bằng tài khoản thường trực và xác nhận dữ liệu còn nguyên. Nếu tài khoản biến mất, kiểm tra có mount đúng volume và dùng đúng DB không; không khởi tạo lại tài khoản hàng loạt để che vấn đề dữ liệu.

Không dùng lệnh dọn toàn bộ container hoặc xóa toàn bộ volume của máy. Volume chứa dữ liệu lab hiện tại cần được giữ cho đến khi bạn chủ động kết thúc và không còn cần dữ liệu.

### 9.2. Bốn việc khác nhau khi kết thúc bootstrap

```mermaid
flowchart TD
    B[Bootstrap đã tạo quyền ban đầu] --> P[Tạo quản trị thường trực]
    P --> M[Đăng ký và kiểm chứng MFA]
    M --> V[Thử đăng nhập bằng phiên độc lập]
    V --> A[Thu hồi tài khoản và phiên bootstrap]
    A --> C[Loại bỏ secret bootstrap khỏi cấu hình triển khai]
    C --> R[Ghi bằng chứng không chứa secret]
```

Không bỏ qua bước thu hồi tài khoản chỉ vì đã xóa biến môi trường. Cũng không bỏ qua bước dọn cấu hình chỉ vì user đã bị xóa.

## 10. Bảo vệ credential sau khi hoàn thành lab

### 10.1. Tách chủ thể theo mục đích

| Chủ thể | Mục đích | Nguyên tắc |
|---|---|---|
| Bootstrap tạm | Thiết lập ban đầu | Thu hồi sau khi hoàn tất |
| Quản trị viên cá nhân | Công việc của một người | Danh tính riêng, MFA và quyền phù hợp |
| Tài khoản tự động hóa | Một tác vụ quản trị cụ thể | Credential và quyền riêng, có vòng đời rõ |
| Tài khoản phục hồi khẩn cấp | Khôi phục khi đường thông thường lỗi | Kiểm soát truy cập và kiểm thử theo quy trình |

Không cho script dùng password của quản trị viên cá nhân. Script không nên phải phụ thuộc việc một người có thay mật khẩu hoặc thiết bị MFA hay không.

### 10.2. Nơi lưu và nơi không nên xuất hiện

Credential cần được giữ trong trình quản lý secret hoặc mật khẩu phù hợp, giới hạn người truy cập và có quy trình thay thế khi nghi lộ.

Tránh những đường rò rỉ thường gặp:

- Giá trị thật trong `.env`, Compose hoặc manifest đã commit.
- Password trong tham số của script được hệ thống CI ghi lại.
- Ảnh chụp tab credential, QR OTP hoặc clipboard đang chứa secret.
- Đầu ra kiểm tra môi trường/container không được làm sạch.
- File cấu hình công cụ quản trị có chứa token còn hiệu lực.

Token và cookie phiên quản trị cũng là thông tin xác thực. Không chỉ che password rồi để nguyên header `Authorization` trong log chia sẻ.

### 10.3. Quyền mạng và HTTPS

Lab cục bộ dùng HTTP trên loopback để giới hạn phạm vi. Khi có người dùng hoặc quản trị viên truy cập qua mạng, cần HTTPS và đường quản trị được kiểm soát phù hợp.

Một hostname quản trị riêng chỉ là một phần cấu hình URL. Phải kiểm tra quy tắc mạng và reverse proxy cho cả console lẫn Admin REST API. Cũng cần đảm bảo máy chủ chỉ tin header proxy từ đường được kiểm soát, tránh để client vượt proxy rồi gửi header giả.

## 11. Khi quên mật khẩu hoặc mất quyền quản trị

### 11.1. Còn một quản trị viên hợp lệ

Nếu vẫn có tài khoản quản trị đủ quyền, dùng quy trình quản trị hoặc phục hồi credential được cho phép. Trước khi đặt lại MFA cho người khác, xác minh danh tính theo chính sách; không xem một tin nhắn tự xưng là chủ tài khoản là đủ.

Khôi phục có thể bao gồm đặt lại credential hoặc yêu cầu đăng ký lại yếu tố. Sau đó kiểm tra phiên và các dấu hiệu sử dụng bất thường nếu có nghi vấn tài khoản đã bị xâm nhập.

### 11.2. Không còn đường quản trị hoạt động

Keycloak có lệnh chuyên biệt `bootstrap-admin` để tạo tài khoản tạm phục hồi. Quy trình yêu cầu dừng tất cả node Keycloak trước khi chạy và dùng cấu hình, đặc biệt DB, tương ứng với hệ thống cần khôi phục. [Quy trình bootstrap và recovery chính thức](https://www.keycloak.org/server/bootstrap-admin-recovery).

Dạng lệnh tương tác để nhận diện công cụ, chưa phải hướng dẫn áp dụng trực tiếp cho mọi triển khai:

```text
bin/kc.sh bootstrap-admin user
```

Trên bản phân phối Windows, dùng script `.bat` tương ứng. Với container hoặc Kubernetes, phải đưa việc dừng các instance và chạy công cụ với đúng image/configuration vào kế hoạch vận hành.

Nếu realm bắt buộc cơ chế xác thực mà tài khoản tạm dạng user không đáp ứng được, tài liệu chính thức còn mô tả phương án service account tạm. Cần chọn theo trạng thái thực tế, không tắt MFA của toàn realm chỉ để thử cho nhanh.

Sau phục hồi, thiết lập lại đường quản trị thường trực, kiểm chứng và xóa chủ thể tạm. Không sửa trực tiếp bảng DB để tự tạo user hoặc bỏ kiểm tra credential khi đã có cơ chế khôi phục được hỗ trợ.

## 12. Những lỗi thường gặp và cách khoanh vùng

| Hiện tượng | Điều cần kiểm tra |
|---|---|
| Bootstrap password mới không đăng nhập được | DB/volume có dữ liệu cũ và `master` đã tồn tại không? |
| Vẫn đăng nhập thành bootstrap khi mở tab mới | Cookie SSO còn được dùng; thử hồ sơ trình duyệt độc lập |
| User mới đăng nhập được nhưng không có quyền | Đúng realm và role mapping hiệu lực chưa? |
| Đã quét OTP nhưng đăng nhập không hỏi OTP | Flow quản trị có yêu cầu yếu tố đó và phiên cũ có được tái sử dụng không? |
| Mã OTP luôn bị từ chối | Đúng seed/tài khoản, đồng hồ thiết bị và chính sách OTP có khớp không? |
| Tạo lại container mất user thường trực | Đúng volume hoặc DB đích chưa? |
| Xóa biến shell nhưng kiểm tra container vẫn thấy bootstrap env | Biến đã được lưu trong cấu hình container lúc tạo |
| Xóa tài khoản tạm xong không còn ai quản trị | Bước kiểm chứng quyền của tài khoản thường trực đã bị bỏ qua |
| Tài khoản có tên `admin` nhưng không quản trị được | Tên user không cấp quyền; kiểm tra role và phạm vi |

Không thử mật khẩu liên tục để đoán. Việc đó có thể kích hoạt chính sách chống brute force và làm khó phân biệt lỗi credential với trạng thái tài khoản bị hạn chế.

Khi nhờ hỗ trợ, cung cấp phiên bản, realm, URL đã làm sạch, loại lỗi và thời điểm xảy ra. Không gửi password, mã OTP hoặc token để người hỗ trợ thử hộ.

## 13. Tiêu chí hoàn thành và bằng chứng

Bài lab được xem là hoàn tất khi có đủ bằng chứng không chứa secret:

| Tiêu chí | Bằng chứng phù hợp |
|---|---|
| Đúng môi trường và phiên bản | Tag/digest image và URL loopback |
| Bootstrap đã sử dụng đúng mục đích | Tên tài khoản tạm, thời điểm tạo và thu hồi |
| Quản trị viên thường trực hoạt động | Username và kết quả đăng nhập bằng phiên riêng |
| Quyền được cấp có chủ đích | Realm, role được gán và phạm vi dự kiến |
| MFA được sử dụng thực tế | Kết quả kiểm tra yêu cầu yếu tố, không chứa seed hoặc mã |
| Bootstrap bị thu hồi | Không còn user tạm và không thể đăng nhập mới |
| Cấu hình không còn credential bootstrap | Kiểm tra có/không của tên biến, không in giá trị |
| Dữ liệu tồn tại khi thay container | Tài khoản thường trực còn hoạt động với cùng volume |

Nếu chỉ tạo được admin rồi dừng ở đó, lab mới hoàn thành bước mở cửa. Phần bảo vệ thông tin đăng nhập đòi hỏi kiểm chứng tài khoản lâu dài, thu hồi cầu nối tạm và kiểm soát các bản sao credential trong môi trường triển khai.

## 14. Câu hỏi tự kiểm tra

1. Vì sao đổi `KC_BOOTSTRAP_ADMIN_PASSWORD` không phải cách đặt lại password của mọi admin hiện có?
2. Temporary admin account khác mật khẩu có cờ Temporary ở điểm nào?
3. Tại sao xóa biến môi trường trong shell không xóa secret khỏi container đã được tạo?
4. Vì sao phải thử tài khoản thường trực trong phiên trình duyệt độc lập trước khi thu hồi bootstrap?
5. Đăng ký OTP thành công còn thiếu kiểm chứng nào để kết luận luồng quản trị bắt buộc MFA?
6. Một user đăng nhập được vào `master` có tự động có quyền quản lý mọi realm không?
7. Khi mất quyền quản trị, vì sao phải dừng tất cả node và dùng đúng DB trước khi chạy công cụ phục hồi?
8. Những dữ liệu nào cần được che ngoài password khi chia sẻ log hoặc ảnh thực hành?