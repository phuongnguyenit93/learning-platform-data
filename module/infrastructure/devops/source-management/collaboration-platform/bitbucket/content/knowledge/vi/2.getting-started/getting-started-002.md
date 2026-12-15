# Đăng nhập Bitbucket Cloud và thiết lập hồ sơ cá nhân

## 1. Mục tiêu bài học

Bitbucket Cloud là nền tảng cộng tác phát triển phần mềm của Atlassian, nơi nhóm lưu trữ repository Git, phân quyền truy cập, tạo branch, mở pull request, review mã nguồn và kết nối quy trình CI/CD. Trước khi tham gia một workspace hoặc đóng góp vào repository, mỗi thành viên cần đăng nhập đúng tài khoản, thiết lập danh tính dễ nhận biết và bảo vệ tài khoản của mình.

Sau bài học, bạn có thể:

- Truy cập **Bitbucket Cloud** bằng tài khoản **Atlassian**, nhận biết các cách đăng nhập phổ biến và hoàn tất bước xác minh.
- Phân biệt **hồ sơ Atlassian**, **cài đặt Bitbucket cá nhân**, **workspace** và **danh tính tác giả commit Git**.
- Cập nhật tên, ảnh đại diện, thông tin hồ sơ và quyền hiển thị phù hợp với môi trường làm việc nhóm.
- Thiết lập xác minh hai bước (2SV), quản lý khóa khôi phục và xử lý một số lỗi đăng nhập thường gặp.
- Tự kiểm tra rằng mình đang dùng đúng tài khoản và truy cập đúng workspace được cấp quyền.

> **Phạm vi:** Hướng dẫn này dành cho **Bitbucket Cloud** tại `https://bitbucket.org`. Bitbucket Data Center có màn hình quản trị và cơ chế đăng nhập khác. Tên nút hoặc vị trí menu trong Cloud có thể thay đổi theo phiên bản giao diện và chính sách của tổ chức.

## 2. Hiểu các lớp danh tính trước khi đăng nhập

| Thành phần | Vai trò | Ví dụ hoặc lưu ý |
| --- | --- | --- |
| **Atlassian account** | Tài khoản dùng để xác thực trên trình duyệt khi vào Bitbucket Cloud và các ứng dụng Atlassian khác. | Thường gắn với email công việc; có thể đăng nhập bằng mật khẩu, nhà cung cấp danh tính hoặc SSO. |
| **Atlassian profile** | Tên, ảnh đại diện, thông tin cá nhân và mức hiển thị. | Tên/ảnh có thể xuất hiện bên cạnh bình luận pull request. |
| **Bitbucket personal settings** | Các tùy chọn riêng của Bitbucket như username, ngôn ngữ và tùy chọn sử dụng. | Không phải trang quản trị workspace. |
| **Workspace** | Không gian cộng tác chứa project/repository và thành viên; quyền truy cập do tổ chức hoặc quản trị viên quyết định. | Một tài khoản có thể tham gia nhiều workspace. |
| **Git commit identity** | Tên và email mà Git ghi vào metadata của commit ở máy làm việc. | Được cấu hình trong Git; không tự thay đổi khi sửa tên hiển thị Atlassian. |

Sơ đồ ngắn về quy trình:

```text
Trình duyệt → bitbucket.org → xác thực bằng Atlassian account
                                    │
                          (SSO/2SV nếu được yêu cầu)
                                    ↓
                         Bitbucket Cloud đã đăng nhập
                                    ├── Hồ sơ & bảo mật Atlassian
                                    ├── Personal Bitbucket settings
                                    └── Các workspace có quyền truy cập
```

**Lưu ý quan trọng:** Đăng nhập thành công không đồng nghĩa với việc có quyền vào mọi repository. Quyền đọc, ghi hoặc quản trị được cấp riêng theo workspace/project/repository.

## 3. Chuẩn bị tài khoản

Bạn cần có trình duyệt được hỗ trợ, kết nối Internet, một địa chỉ email còn sử dụng được và quyền truy cập phương thức xác thực của mình (mật khẩu, tài khoản đăng nhập liên kết hoặc hệ thống SSO của công ty).

### Trường hợp A: Đã có tài khoản Atlassian

Nếu đã dùng Jira Cloud, Confluence Cloud hoặc Bitbucket Cloud bằng cùng một Atlassian account, bạn có thể dùng tài khoản đó. Với tổ chức sử dụng SSO, nên đăng nhập bằng **email công ty đã được cấp quyền**, sau đó làm theo màn hình chuyển hướng đến nhà cung cấp danh tính của tổ chức.

### Trường hợp B: Chưa có tài khoản

1. Truy cập [Atlassian account](https://id.atlassian.com/) hoặc bắt đầu từ [Bitbucket Cloud](https://bitbucket.org/).
2. Chọn phương án tạo tài khoản/đăng ký theo hướng dẫn trên màn hình.
3. Nhập email bạn sẽ sử dụng trong nhóm. Nếu đây là công việc của doanh nghiệp, hãy xác nhận trước với người quản trị nên dùng email nào.
4. Mở thư xác minh từ Atlassian và làm theo liên kết hoặc mã xác nhận được gửi đến email.
5. Quay lại trang đăng nhập sau khi tài khoản được kích hoạt.

**Tài khoản do tổ chức quản lý:** Người quản trị có thể tạo tài khoản và buộc dùng SSO. Bạn có thể không được tự đổi email, mật khẩu hoặc một số trường hồ sơ. Khi đó, thực hiện theo hướng dẫn của tổ chức và liên hệ quản trị viên thay vì tự tạo tài khoản trùng bằng email khác.

## 4. Đăng nhập Bitbucket Cloud trên trình duyệt

1. Mở `https://bitbucket.org` bằng trình duyệt; chọn **Log in** nếu chưa được chuyển đến màn hình đăng nhập.
2. Nhập email của tài khoản Atlassian và chọn **Continue** (nếu giao diện yêu cầu).
3. Hoàn tất phương thức đăng nhập khả dụng:
   - **Email và mật khẩu:** nhập mật khẩu Atlassian; có thể có bước xác minh danh tính bổ sung qua email.
   - **Tài khoản liên kết:** chọn nhà cung cấp được hỗ trợ, chẳng hạn Google hoặc Microsoft, nếu cách này đã được liên kết và được tổ chức cho phép.
   - **SSO:** làm theo trang đăng nhập do tổ chức quản lý; một số lựa chọn đăng nhập khác có thể bị hạn chế.
4. Nếu màn hình yêu cầu **two-step verification (2SV)**, nhập mã từ ứng dụng xác thực, sử dụng khóa bảo mật hoặc phương thức được phép.
5. Sau khi vào Bitbucket, kiểm tra ảnh đại diện hoặc menu tài khoản để xác nhận bạn đang đăng nhập bằng **đúng email/tài khoản**.

Bạn cũng có thể bắt đầu từ `https://id.atlassian.com/login`; khi đã xác thực, quay về Bitbucket Cloud. Trên máy dùng chung, không nên lưu phiên đăng nhập hoặc chọn tính năng ghi nhớ tài khoản nếu không cần thiết.

### Kiểm tra workspace sau khi đăng nhập

Chọn **ảnh đại diện** ở thanh điều hướng trên cùng để xem các workspace gần đây, hoặc chọn **All workspaces** để mở danh sách workspace mà tài khoản hiện tại là thành viên. Chọn workspace được nhóm giao, rồi tìm project/repository tương ứng.

Nếu không thấy workspace mong đợi, hãy kiểm tra email đăng nhập trước. Sau đó liên hệ người quản trị để kiểm tra lời mời tham gia và quyền thành viên. **Không thấy repository riêng tư** thường là vấn đề quyền truy cập, không nhất thiết là lỗi mật khẩu hay lỗi hồ sơ.

## 5. Cập nhật hồ sơ Atlassian

Thông tin hồ sơ giúp đồng nghiệp nhận ra ai đang bình luận, xem xét pull request hoặc trao đổi về thay đổi mã nguồn.

### 5.1. Mở trang quản lý hồ sơ

Từ Bitbucket Cloud, mở biểu tượng **Settings (hình bánh răng)** và chọn **Personal Bitbucket settings**. Trong phần cài đặt tài khoản, mở liên kết đến **Atlassian account**. Cách truy cập trực tiếp là:

**[Atlassian — Profile and visibility](https://id.atlassian.com/manage-profile/profile-and-visibility)**

Trang này là nơi quản lý thông tin cá nhân và mức hiển thị của từng trường. Nếu một trường bị khóa, có thể tổ chức đang quản lý trường đó.

### 5.2. Thiết lập thông tin nhận diện

| Trường | Khuyến nghị thực hành |
| --- | --- |
| **Full name** (Họ tên) | Dùng tên thật hoặc cách ghi tên mà nhóm thống nhất để đồng nghiệp dễ nhận diện. |
| **Public name** (Tên công khai) | Chọn tên phù hợp khi hiển thị công khai; trường này không có chế độ ẩn hoàn toàn. |
| **Profile photo / Avatar** | Chọn ảnh phù hợp công việc hoặc biểu tượng đại diện dễ nhận biết; tránh đăng thông tin bí mật lên ảnh. |
| **Job title / Organization / Location** | Chỉ cung cấp thông tin cần thiết cho hợp tác; kiểm tra khả năng hiển thị trước khi lưu. |

Các bước thực hành:

1. Mở **Profile and visibility**.
2. Chọn trường tên cần sửa, nhập tên mong muốn rồi lưu theo hướng dẫn trên giao diện.
3. Chọn ảnh đại diện hiện tại để tải/chọn ảnh khác, nếu được phép; xem ảnh hiển thị trong bản xem trước.
4. Kiểm tra từng lựa chọn **visibility** (ai có thể xem), đặc biệt đối với ảnh đại diện và email.
5. Quay lại Bitbucket, mở menu hồ sơ hoặc một bình luận do mình tạo (nếu có) để xác nhận tên và ảnh đã cập nhật. Thay đổi có thể cần một khoảng thời gian ngắn để xuất hiện nhất quán giữa các sản phẩm Atlassian.

### 5.3. Chọn mức hiển thị một cách có chủ đích

Các lựa chọn phổ biến có thể bao gồm **Anyone** (người có thể xem nội dung của bạn), **Only you** (chỉ mình bạn) và, với tài khoản được quản lý, **tên tổ chức**. Không phải trường nào cũng hỗ trợ đầy đủ những lựa chọn này. Chẳng hạn, **Public name** luôn được hiển thị công khai; ở tài khoản không do tổ chức quản lý, một số trường như Full name cũng không có quyền ẩn tùy ý.

Ví dụ: Một nhân viên tham gia review trên repository công khai có thể muốn đồng nghiệp nhìn thấy tên chuyên nghiệp của mình, nhưng chỉ cho bản thân xem địa chỉ email cá nhân nếu tùy chọn đó được hỗ trợ. Khi trao đổi công khai, hãy hiểu rằng quyền hiển thị hồ sơ **không thay đổi tính công khai của nội dung bình luận**.

## 6. Chỉnh các tùy chọn cá nhân của Bitbucket

Trong **Settings → Personal Bitbucket settings**, tìm nhóm cài đặt riêng cho Bitbucket. Tên các vùng chức năng có thể thay đổi, nhưng thường có:

| Tùy chọn | Mục đích | Hướng dẫn |
| --- | --- | --- |
| **Username** | Định danh riêng của tài khoản Bitbucket, khác tên hiển thị và workspace ID. | Ghi nhận giá trị hiện tại; chỉ đổi khi thực sự cần và đã xem tác động đến đường dẫn hồ sơ, xác thực/công cụ liên quan. |
| **Language** | Ngôn ngữ giao diện Bitbucket. | Chọn ngôn ngữ phù hợp; một số phần giao diện có thể chưa được dịch đầy đủ. |
| **Website** | Đường dẫn trang cá nhân nếu muốn công khai. | Chỉ thêm địa chỉ đáng tin cậy, không chứa thông tin nội bộ. |
| **Preferences** | Các lựa chọn như phím tắt bàn phím hoặc thông báo không khẩn cấp trong giao diện. | Bật/tắt theo nhu cầu rồi chọn **Update** để lưu. |

**Phân biệt Username với tên hiển thị:** Đổi **Full name** hoặc **Public name** không đồng nghĩa đổi **Bitbucket username**. Cũng không đồng nghĩa đổi **workspace ID** hay đường dẫn các repository của nhóm. Không nên đổi username chỉ để tên của bạn trông đẹp hơn trong một pull request.

### Danh tính trong Git là một lớp riêng

Khi bắt đầu làm việc bằng Git trên máy tính, Git lưu tên và email tác giả trong từng commit theo cấu hình của máy hoặc repository. Việc đổi avatar hoặc tên Atlassian **không tự sửa** metadata của các commit đã tồn tại và **không tự cấu hình** tên tác giả commit trên máy.

Ví dụ lệnh kiểm tra Git tại máy làm việc:

```bash
git config --global user.name
git config --global user.email
```

Nếu cần cấu hình cho các commit mới, dùng tên và địa chỉ email theo quy định nhóm; email này nên được gắn với tài khoản Bitbucket hoặc alias được hỗ trợ để hệ thống có thể liên kết tác giả chính xác:

```bash
git config --global user.name "Nguyen Van An"
git config --global user.email "an@example.com"
```

Các lệnh trên là **ví dụ** cho Git CLI, không phải bước bắt buộc để đăng nhập website Bitbucket. Không dùng username Git hay mật khẩu tài khoản Atlassian theo suy đoán để thay thế quy trình xác thực Git qua SSH/HTTPS.

## 7. Bảo vệ tài khoản trước khi cộng tác

Một tài khoản Bitbucket có thể đọc mã nguồn riêng tư, tham gia review và được cấp quyền thay đổi repository. Vì vậy hãy hoàn thành các bước an toàn tối thiểu ngay khi sử dụng tài khoản.

### 7.1. Bật xác minh hai bước (2SV)

1. Mở trang [Atlassian — Security](https://id.atlassian.com/manage-profile/security).
2. Chọn **Manage two-step verification**.
3. Xác nhận mật khẩu/tài khoản nếu hệ thống yêu cầu và bắt đầu thiết lập.
4. Chọn phương thức được cho phép, ưu tiên **khóa bảo mật** hoặc **ứng dụng xác thực** khi có thể. Làm theo các bước trên màn hình để hoàn tất.
5. **Lưu khóa khôi phục khẩn cấp** ở nơi an toàn, tách khỏi thiết bị xác thực chính. Khóa khôi phục thường chỉ sử dụng được một lần; sau khi dùng phải lưu khóa mới.
6. Nếu được hỗ trợ, thêm phương thức xác thực dự phòng để tránh mất quyền truy cập khi đổi hoặc mất điện thoại.

Chính sách tổ chức có thể bắt buộc 2SV/SSO hoặc hạn chế phương thức bạn dùng. Không tắt 2SV để xử lý khó khăn đăng nhập khi tài khoản đang chịu chính sách bắt buộc; hãy nhờ quản trị viên hỗ trợ.

### 7.2. Thói quen bảo mật cần duy trì

- Dùng mật khẩu mạnh, không tái sử dụng và không chia sẻ mật khẩu, mã xác minh hay khóa khôi phục.
- Chỉ nhập thông tin đăng nhập trên trang có địa chỉ Atlassian/nhà cung cấp SSO hợp lệ; cảnh giác với đường dẫn giả mạo trong email mời repository.
- Không chụp màn hình hoặc đưa vào tài liệu nhóm những mã 2SV, khóa khôi phục, token hay phiên đăng nhập.
- Kiểm tra bạn đang dùng tài khoản cá nhân được cấp quyền; tránh dùng chung tài khoản để review hoặc phê duyệt thay đổi.
- Khi dùng máy công cộng, **đăng xuất** khỏi tài khoản, đóng phiên trình duyệt và không lưu thông tin xác thực.

> **Đăng nhập web khác xác thực Git:** Bitbucket Cloud sử dụng Atlassian account để đăng nhập qua trình duyệt. Khi `git clone`, `git pull` hoặc `git push` trên máy, phương thức xác thực Git (ví dụ SSH key hay cơ chế token qua HTTPS tùy cấu hình hiện hành) được thiết lập riêng. Không nhập mật khẩu tài khoản web vào mọi yêu cầu xác thực Git một cách máy móc.

## 8. Xử lý lỗi thường gặp

| Triệu chứng | Kiểm tra và hướng xử lý |
| --- | --- |
| Không đăng nhập được dù biết mật khẩu | Kiểm tra đúng email; xác nhận có đang phải dùng SSO hoặc nhà cung cấp đăng nhập liên kết. Sử dụng mục **Can't log in?** để bắt đầu khôi phục nếu phù hợp. |
| Không nhận được thư xác minh hoặc mã dùng một lần | Kiểm tra Spam/Junk, địa chỉ email đã nhập và bộ lọc thư của công ty; yêu cầu gửi lại từ luồng đăng nhập chính thức. |
| Trang SSO báo không có quyền | Dùng đúng tài khoản tổ chức và hỏi quản trị viên danh tính; không tự tạo tài khoản khác để vượt qua chính sách. |
| Mã ứng dụng xác thực bị từ chối | Kiểm tra đúng mục tài khoản trong ứng dụng, đồng bộ giờ thiết bị, nhập mã chưa hết hạn; dùng khóa khôi phục nếu mất phương thức xác thực. |
| Đăng nhập được nhưng không có workspace/repository của nhóm | Kiểm tra email và tài khoản đang dùng, danh sách **All workspaces**, lời mời thành viên và quyền truy cập repository. |
| Hồ sơ đã sửa nhưng Bitbucket vẫn hiện thông tin cũ | Xác nhận đã lưu, kiểm tra lại sau ít phút, tải lại trang và xem đúng tài khoản. |
| Vòng lặp đăng nhập hoặc trang không tải hoàn chỉnh | Thử trình duyệt được hỗ trợ, kiểm tra cookie/cấu hình chặn theo hướng dẫn Atlassian; nếu tiếp tục, gửi thông tin lỗi không nhạy cảm cho bộ phận hỗ trợ. |

Khi cần nhờ hỗ trợ, chỉ chia sẻ **thời điểm xảy ra lỗi, trình duyệt, địa chỉ trang (không chứa token), thông báo lỗi và email tài khoản ở kênh nội bộ phù hợp**. Không gửi mật khẩu hoặc mã khôi phục.

## 9. Bài thực hành: Chuẩn bị tài khoản để tham gia nhóm

**Bối cảnh:** An được mời tham gia workspace phát triển ứng dụng của công ty. Trước khi nhận nhiệm vụ review pull request, An cần đảm bảo mọi người nhận ra mình và tài khoản có xác thực an toàn.

**Yêu cầu thực hiện:**

1. Đăng nhập `https://bitbucket.org` bằng tài khoản Atlassian được công ty chỉ định.
2. Mở trang **Profile and visibility**; rà soát Full name, Public name, avatar và quyền hiển thị.
3. Mở **Personal Bitbucket settings**; xác định username và lựa chọn ngôn ngữ mong muốn. Không đổi username nếu bài thực hành không yêu cầu.
4. Vào **Security**; xác nhận 2SV đã bật theo chính sách và khóa khôi phục được lưu an toàn. Không ghi khóa/mã vào bài nộp.
5. Mở danh sách **All workspaces**; xác nhận workspace nhóm có trong danh sách. Nếu chưa có, mô tả ngắn bước cần liên hệ quản trị viên.
6. Ghi lại kết quả kiểm tra theo mẫu sau, **không kèm bí mật**:

```text
Đã đăng nhập Bitbucket Cloud: Có/Chưa
Đúng tài khoản được nhóm cấp quyền: Có/Chưa
Tên hiển thị và avatar phù hợp: Có/Chưa
Đã kiểm tra quyền hiển thị hồ sơ: Có/Chưa
Đã xác nhận trạng thái 2SV: Có/Chưa
Đã thấy workspace cần tham gia: Có/Chưa
Vướng mắc hoặc việc cần quản trị viên hỗ trợ: ...
```

**Tiêu chí hoàn thành:** Có thể đăng nhập ổn định, xác định đúng tài khoản cá nhân, biết vị trí hai nhóm cài đặt Atlassian/Bitbucket, nhận ra workspace được cấp quyền và hiểu cách giữ an toàn thông tin xác thực.

## 10. Ghi nhớ

- **Atlassian account** dùng để đăng nhập Bitbucket Cloud trên trình duyệt; **hồ sơ Atlassian** quyết định nhiều thông tin mà người cộng tác nhìn thấy.
- **Personal Bitbucket settings** dành cho các tùy chọn riêng của Bitbucket; chúng khác với **Workspace settings**, vốn phụ thuộc quyền quản trị.
- **Tên hiển thị**, **Bitbucket username**, **workspace ID** và **Git commit author** là các khái niệm khác nhau.
- Bảo vệ tài khoản bằng **2SV**, giữ an toàn khóa khôi phục và xử lý quyền workspace với quản trị viên được phân công.

## Tài liệu tham khảo chính thức

- [Atlassian — Log in to your Atlassian account](https://support.atlassian.com/atlassian-account/docs/log-in-to-your-atlassian-account/)
- [Atlassian — Create an Atlassian account](https://support.atlassian.com/atlassian-account/docs/create-an-atlassian-account/)
- [Bitbucket Cloud — Access your personal settings](https://support.atlassian.com/bitbucket-cloud/docs/access-your-personal-settings/)
- [Atlassian — Update your profile and visibility settings](https://support.atlassian.com/atlassian-account/docs/update-your-profile-and-visibility-settings/)
- [Atlassian — Manage two-step verification](https://support.atlassian.com/atlassian-account/docs/manage-two-step-verification-for-your-atlassian-account/)
- [Bitbucket Cloud — Join or create a workspace](https://support.atlassian.com/bitbucket-cloud/docs/create-your-workspace/)
- [Bitbucket Cloud — Log into or connect to Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/log-into-or-connect-to-bitbucket-cloud/)
