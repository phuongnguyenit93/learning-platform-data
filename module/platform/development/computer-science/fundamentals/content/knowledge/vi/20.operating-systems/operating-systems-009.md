# Người dùng, quyền truy cập và nguyên tắc đặc quyền tối thiểu

Hãy tưởng tượng một dịch vụ web chỉ cần **đọc tệp cấu hình**, **ghi nhật ký** và **kết nối tới cơ sở dữ liệu**. Nếu dịch vụ ấy chạy với quyền quản trị toàn máy, một lỗi xử lý tệp hoặc một thư viện bị khai thác có thể cho phép kẻ tấn công tác động tới nhiều tài nguyên không liên quan: tệp hệ thống, dữ liệu người dùng khác hoặc những dịch vụ đang hoạt động. Về mặt chức năng, chương trình vẫn có thể chạy; về mặt an toàn, thiết kế đã mở rộng hậu quả của một lỗi.

**Nguyên tắc đặc quyền tối thiểu (principle of least privilege — PoLP)** phát biểu rằng mỗi chủ thể chỉ nên có **những quyền cần thiết**, **trên những tài nguyên cần thiết**, **trong khoảng thời gian cần thiết** để thực hiện nhiệm vụ được giao. Đây không phải chỉ là quy tắc “không dùng tài khoản root”; nó là một cách tổ chức **danh tính, tài nguyên, thao tác, thời điểm và ranh giới tin cậy**.

Để áp dụng đúng, cần hiểu **hệ điều hành quyết định ai đang yêu cầu thao tác**, **thao tác nào được phép**, và **cơ chế nào thực thi quyết định**. Kiến thức này kết nối với các chủ đề nền tảng khoa học máy tính: biểu diễn thông tin bằng bit quyền, logic điều kiện, cấu trúc dữ liệu cho bảng quyền, hệ thống kiểu và hợp đồng API, tiến trình/bộ nhớ, mạng, cơ sở dữ liệu và tính đúng của chương trình.

**Mục tiêu bài học:** sau khi học, bạn có thể giải thích danh tính người dùng và tiến trình; đọc quyền file/thư mục theo mô hình Unix; phân biệt DAC, ACL, MAC, RBAC và ABAC; hiểu quyền của dịch vụ, token và sandbox; thiết kế quyền đủ dùng cho một ứng dụng; và nhận biết giới hạn của việc “đã đặt chmod” hay “đã chạy trong container”.

## 1. Vì sao hệ điều hành cần khái niệm người dùng và quyền truy cập?

Máy tính đa nhiệm cho nhiều chương trình, và có thể nhiều người, sử dụng cùng CPU, RAM, tệp, thiết bị và mạng. Không thể coi mọi chương trình đều đáng tin như nhau hoặc cho mọi chủ thể cùng quyền trên toàn hệ thống.

Hệ điều hành thường cung cấp những cơ chế:

- **Nhận diện chủ thể:** người dùng, nhóm, tiến trình, service identity hoặc security token.
- **Biểu diễn tài nguyên:** tệp, thư mục, thiết bị, socket, process, khóa hệ thống, vùng bộ nhớ.
- **Kiểm soát thao tác:** đọc, ghi, thực thi, tạo/xóa, kết nối, thay quyền, quản trị.
- **Cô lập:** không gian địa chỉ ảo và cơ chế ngăn một process thông thường đọc vùng nhớ riêng của process khác.
- **Ghi nhận:** nhật ký bảo mật hoặc audit event để hỗ trợ phát hiện và điều tra.

Ví dụ hai người dùng `lan` và `minh` cùng đăng nhập một máy:

```text
lan  ──> trình soạn thảo ──> /home/lan/report.txt
minh ──> ứng dụng đọc    ──> /home/lan/report.txt
                                |
                                v
                     Kernel kiểm tra quyền
                       /                 \
                    Cho phép           Từ chối
```

Kết quả không phụ thuộc duy nhất vào tên đường dẫn. Nó còn phụ thuộc **danh tính hiệu lực của process**, quyền trên những thư mục phải đi qua, quyền của đối tượng đích, ACL/chính sách bắt buộc và những cơ chế khác.

### Ranh giới bảo vệ là một phần của hợp đồng hệ điều hành

Một lời gọi `open(path)` không phải là “đề nghị CPU đọc byte từ ổ đĩa bất kể quyền nào”. Nó là một yêu cầu tới **hệ điều hành**. Kernel sử dụng thông tin về process gọi và tài nguyên để quyết định có phục vụ hay trả lỗi.

Quan trọng: một hệ điều hành thông thường **không thể tự suy ra luật nghiệp vụ** như “khách A chỉ xem đơn hàng của chính mình” nếu ứng dụng kết nối DB bằng một tài khoản có quyền đọc mọi đơn. Cần kết hợp bảo vệ ở các tầng.

## 2. Chủ thể, đối tượng, thao tác và quyết định truy cập

Trong mô hình kiểm soát truy cập, ta có thể viết:

\[
\operatorname{Allow}(s,o,a,c)\in\{\text{true},\text{false}\},
\]

trong đó:

- `s` — **subject/chủ thể:** người dùng, process, service hoặc một principal đã xác thực.
- `o` — **object/tài nguyên:** tệp, bản ghi, socket, API hay tài nguyên khác.
- `a` — **action/thao tác:** đọc, sửa, xóa, thực thi, cấp quyền, gửi.
- `c` — **context/ngữ cảnh:** thời điểm, phiên đăng nhập, trạng thái thiết bị, chính sách, nhóm hoặc phạm vi yêu cầu.

Đó là cách diễn đạt khái niệm. Hệ thống thực tế có thể không có một hàm duy nhất nhận đủ bốn tham số: thông tin quyền thường được phân chia giữa kernel, filesystem, middleware ứng dụng, database và hệ thống quản lý danh tính.

### Access-control matrix

Một mô hình nền tảng là **ma trận kiểm soát truy cập**:

| Chủ thể / Tài nguyên | `report.txt` | `app.log` | `admin.conf` |
| --- | --- | --- | --- |
| `analyst` | Đọc | Không | Không |
| `web_service` | Không | Ghi | Đọc |
| `system_admin` | Quản lý theo chính sách | Quản lý theo chính sách | Quản lý theo chính sách |

Trong mô hình này, mỗi ô chứa tập thao tác cho phép. Triển khai thật có thể dựa vào:

- **ACL:** quyền được gắn với một tài nguyên.
- **Capability/token:** quyền được biểu diễn thành khả năng hoặc thông tin ủy quyền mà chủ thể nắm.
- **Vai trò/chính sách:** ánh xạ người dùng, vai trò và tài nguyên tới quyết định.

Ma trận là mô hình để suy luận; không bắt buộc phải lưu thành một bảng hai chiều thật trong RAM.

### Quyết định và thực thi quyết định

Nên phân biệt:

- **Policy decision:** quy tắc nói thao tác được phép hay không.
- **Policy enforcement:** thành phần thực sự chặn hoặc cho thao tác đi qua.

Ứng dụng chỉ **ẩn nút “Xóa”** trên giao diện người dùng mà API vẫn cho xóa trực tiếp thì chưa có kiểm soát truy cập đáng tin cậy. Kiểm tra quyền phải nằm ở **ranh giới mà hành vi thật sự được thực hiện**.

## 3. Danh tính người dùng không đồng nhất với một người thật

Trên hệ điều hành có nhiều loại danh tính:

1. **Tài khoản người dùng tương tác:** một người đăng nhập để làm việc.
2. **Service account:** danh tính dành cho một dịch vụ/chương trình chạy nền.
3. **Tài khoản kỹ thuật hoặc hệ thống:** dùng cho tác vụ OS, daemon và quản lý tài nguyên.
4. **Nhóm và vai trò:** giúp gom các chủ thể có nhu cầu quyền giống nhau.

Một người có thể sử dụng nhiều tài khoản trong các ngữ cảnh khác nhau; một service account cũng có thể được một hệ thống điều phối sử dụng. Vì vậy **tên tài khoản không phải lúc nào cũng định danh duy nhất một con người**.

### Unix/Linux: UID và GID

Trong mô hình Unix thường gặp:

- **UID (User ID):** định danh người dùng ở dạng số.
- **GID (Group ID):** định danh nhóm ở dạng số.
- Process có các danh tính và nhóm được sử dụng trong những phép kiểm tra quyền.
- Tệp và thư mục có thông tin **owner** và **group**, kết hợp với các bit chế độ (mode bits) hoặc ACL.

Ví dụ hai tên `lan` và `minh` là tiện ích để người đọc dễ hiểu, nhưng kernel thông thường làm việc với **định danh số và những cấu trúc credential**. Tên có thể được dịch qua các nguồn như tệp cấu hình, dịch vụ danh tính mạng hoặc cơ chế tra cứu của hệ thống.

### Windows: SID và access token

Trên Windows, một người dùng hoặc nhóm có thể được nhận diện bởi **SID (Security Identifier)**. Khi đăng nhập và tạo process, hệ thống cung cấp **access token** chứa những thông tin cần thiết để đánh giá quyền, chẳng hạn danh tính, các nhóm, đặc quyền hệ thống và integrity level theo cơ chế Windows.

Mô hình này không phải bản sao một-một của UID/GID Unix; Windows sử dụng **security descriptor, ACL và access-check** với quy tắc riêng.

### Nhóm tạo quyền chung, không phải danh tính nghiệp vụ

Ví dụ nhóm `project_editors` được phép chỉnh sửa các tệp dự án. Một người dùng thuộc nhóm này có thể dùng quyền nhóm khi truy cập tệp; nhưng ứng dụng vẫn cần kiểm tra **quyền cụ thể trên từng tài nguyên nghiệp vụ** nếu dự án có nhiều phân vùng dữ liệu.

## 4. Xác thực khác phân quyền, và cả hai khác ghi nhận

Ba khái niệm thường đi cùng nhau nhưng trả lời các câu hỏi khác nhau:

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Identification** | Chủ thể tự nhận là ai? | “Tôi là `lan`” |
| **Authentication (xác thực)** | Có đủ bằng chứng đúng là danh tính đó không? | Mật khẩu, passkey, khóa, MFA |
| **Authorization (phân quyền)** | Danh tính ấy được làm gì với tài nguyên này? | Được đọc `report.txt`, không được sửa |
| **Accounting/auditing (ghi nhận)** | Ai đã làm gì, khi nào, thành công hay thất bại? | Nhật ký các lần mở tệp bị từ chối |

Xác thực thành công **không** đồng nghĩa được phép làm mọi thứ. Một tài khoản đã đăng nhập hợp lệ vẫn có thể bị từ chối đọc tệp của người khác.

### Ví dụ API

Giả sử request HTTP mang một phiên đăng nhập hợp lệ:

```text
GET /orders/OD-1001
Session identity: user-42
```

Máy chủ có thể xác thực rằng phiên là của `user-42`, nhưng vẫn phải kiểm tra đơn hàng `OD-1001` **thuộc hoặc được chia sẻ hợp lệ** với `user-42` trước khi trả dữ liệu.

Lỗ hổng kiểm soát đối tượng như **Broken Object Level Authorization (BOLA)** xảy ra khi API chỉ xác thực phiên nhưng không kiểm tra quyền trên đối tượng được yêu cầu. Kernel không tự vá được lỗi ấy vì process ứng dụng có thể đã được DB cấp quyền đọc nhiều đơn hàng.

### Credential và quyền khác nhau

Một **credential** là bằng chứng hoặc cơ chế để khẳng định danh tính/quyền trong một bối cảnh: mật khẩu, khóa, token, vé phiên... Một **permission** là quy tắc cho phép thao tác. Không nên coi mọi token có cùng ý nghĩa: bearer token, access token, OS access token và capability có mô hình tin cậy/ủy quyền khác nhau.

Giữ bí mật credential rất quan trọng, nhưng **đừng biến credential thành quyền vô hạn**. Scope, hạn sử dụng, mức thu hồi và quyền hiệu lực cần được thiết kế rõ.

## 5. Danh tính của process quyết định nhiều phép kiểm tra quyền

Khi một chương trình chạy, các thao tác như mở tệp thường được đánh giá theo **security context của process/thread gọi**, không chỉ theo tên chương trình.

Ví dụ cùng một executable có thể:

- Đọc được tệp khi chạy dưới service account được cấp quyền.
- Bị từ chối khi chạy dưới tài khoản khác.
- Có những khả năng khác khi chạy trong sandbox, container hoặc với các quyền bổ sung.

### Linux: real, effective và saved IDs

Các hệ Unix-like có khái niệm **real UID**, **effective UID** và những dạng danh tính khác như saved set-user-ID, filesystem UID trên Linux, cùng supplementary groups. Trong nhiều kiểm tra DAC trên Linux, hệ thống dùng **filesystem UID/GID và các nhóm phù hợp** để xác định lớp quyền; thường chúng tương ứng effective IDs trừ khi được thay đổi theo cơ chế cụ thể.

Không nên rút gọn thành câu “kernel luôn dùng real UID” hoặc “mọi syscall chỉ xét một UID”. Các phép kiểm tra khác nhau có thể dùng những credential và khả năng khác nhau.

### Linux: xem danh tính hiện hành

Các lệnh sau minh họa thao tác kiểm tra theo môi trường Unix/Linux, **không phải yêu cầu chạy trên máy đang làm bài**:

```bash
id
id -u
id -G
whoami
```

- `id` thường hiển thị UID, GID và nhóm.
- `id -u` in effective UID theo cách dùng thông thường của công cụ GNU/coreutils.
- `id -G` liệt kê các group IDs liên quan.
- `whoami` cho biết tên gắn với effective UID.

Kết quả cụ thể phụ thuộc hệ điều hành, dịch vụ định danh và process. Các lệnh này chỉ quan sát, không tự cấp thêm quyền.

### Windows: token và chạy nâng quyền

Một process Windows có **access token** mà hệ thống sử dụng khi kiểm tra truy cập. Tài khoản thuộc nhóm Administrators không có nghĩa **mọi process của tài khoản ấy luôn chạy với toàn bộ quyền quản trị**: trong nhiều cấu hình UAC, process tương tác có thể sử dụng token bị lọc, và thao tác nâng quyền tạo quá trình riêng với token có quyền thích hợp theo cơ chế nền tảng.

Tư duy cốt lõi là: **quyền thực tế của một thao tác phụ thuộc token/context của process đang chạy**, không phải chỉ việc tên tài khoản được ghi trong tài liệu triển khai.

## 6. Quyền tệp kiểu Unix: owner, group, others và ba bit cơ bản

Trên các hệ thống tệp Unix thông thường, một đối tượng có **owner UID**, **group GID** và các bit quyền cơ bản cho ba lớp:

1. **Owner (u):** người sở hữu tệp.
2. **Group (g):** nhóm áp dụng cho tệp.
3. **Others (o):** những người dùng không được áp dụng lớp owner/group.

Ba loại quyền cơ bản:

- **`r` — read:** đọc nội dung theo ngữ nghĩa đối tượng.
- **`w` — write:** ghi/thay đổi nội dung theo ngữ nghĩa đối tượng.
- **`x` — execute:** thực thi tệp chương trình hoặc **traverse/search** với thư mục.

Ví dụ hiển thị quen thuộc:

```text
-rw-r----- 1 lan analysts 4096 report.txt
││  │  │
││  │  └─ others: ---
││  └──── group: r--
│└─────── owner: rw-
└──────── loại đối tượng: - (tệp thông thường)
```

Giải thích: chủ tệp có thể đọc/ghi; nhóm được đọc; người khác không có quyền theo **mode bits** thông thường. Tuy nhiên, **ACL mở rộng, MAC, mount options và policy khác** có thể thay đổi kết quả thực tế; chỉ nhìn chuỗi `-rw-r-----` chưa đủ chứng minh mọi truy cập được phép.

### Xem quyền bằng lệnh đọc thông tin

```bash
ls -l report.txt
stat report.txt
```

`ls -l` cung cấp một dạng biểu diễn quyền, owner, group và metadata. Trên hệ có ACL mở rộng, có thể xuất hiện dấu phụ như `+` trong chuỗi quyền tùy hệ/công cụ, báo rằng mode bits không kể hết chính sách.

### Bit quyền là một phép biểu diễn rời rạc

Trong bộ ba bit:

| Quyền | Bit | Giá trị bát phân |
| --- | --- | --- |
| `r` | `100` | `4` |
| `w` | `010` | `2` |
| `x` | `001` | `1` |
| `rw-` | `110` | `6` |
| `r-x` | `101` | `5` |
| `rwx` | `111` | `7` |
| `---` | `000` | `0` |

Mỗi lớp sử dụng một bộ ba bit, nên mode như `640` có thể phân tích:

\[
640_8 \Rightarrow
\begin{cases}
u=6=r+w,\\
g=4=r,\\
o=0=\varnothing.
\end{cases}
\]

**Chữ số trong `chmod 640` là bát phân theo quy ước lệnh**, không phải số lượng người dùng hay phần trăm quyền.

## 7. File và directory có ý nghĩa quyền khác nhau

Một trong những điểm quan trọng nhất: **`r`, `w` và `x` trên thư mục không có cùng ngữ nghĩa như trên tệp thông thường**.

| Bit | Tệp thông thường | Thư mục |
| --- | --- | --- |
| `r` | Đọc nội dung tệp | Liệt kê tên mục trong thư mục theo điều kiện phù hợp |
| `w` | Ghi/thay đổi nội dung tệp | Thay đổi mục tên: tạo/xóa/đổi tên entry, thường cần thêm `x` |
| `x` | Cho phép thực thi theo quy tắc OS/loader và định dạng tệp | **Đi qua/truy tìm** tên và truy cập entry khi biết tên, theo quyền phù hợp |

### Quyền đi qua một đường dẫn

Giả sử cần mở:

```text
/srv/reports/2026/summary.txt
```

Để truy cập tệp, process thường cần **quyền search/traverse trên từng thư mục tổ tiên** liên quan, cùng quyền thích hợp trên đối tượng đích. Có quyền `r` trên `summary.txt` **không tự đủ** nếu process không thể đi qua `/srv/reports`.

### Xóa file phụ thuộc chủ yếu thư mục cha

Trên Unix filesystem thông thường, thao tác unlink/xóa một tên tệp thường đòi quyền **ghi + traverse trên thư mục chứa tên ấy**, không nhất thiết quyền ghi trên nội dung file.

Ví dụ: trong một thư mục nhóm có quyền `rwx`, một thành viên có thể xóa tên file do thành viên khác tạo nếu không có các ràng buộc bảo vệ bổ sung, dù file ở chế độ chỉ đọc đối với thành viên đó. Hệ thống còn có thể áp dụng **sticky bit, ACL, policy, immutable attribute** và những điều kiện khác.

Điểm này cho thấy “tệp chỉ đọc” và “không ai được xóa tệp” **không phải cùng một hợp đồng**.

### Sticky bit cho thư mục chia sẻ

Thư mục như `/tmp` trên nhiều hệ thống Unix dùng **sticky bit**, thường được hiển thị dạng `drwxrwxrwt`. Theo ngữ nghĩa phổ biến, trong một thư mục có sticky bit, việc xóa/đổi tên entry còn chịu kiểm tra liên quan **chủ file, chủ thư mục hoặc đặc quyền phù hợp**.

Sticky bit giúp giảm trường hợp người dùng bất kỳ xóa entry của người khác trong thư mục ghi chung. Nó **không thay thế phân quyền dữ liệu bên trong tệp**, và không làm thư mục trở thành nơi lưu bí mật tuyệt đối.

## 8. Thực hành đọc và thiết lập mode bits

Những lệnh dưới đây là **ví dụ học thuật**, dành cho thư mục thực hành do bạn sở hữu trong môi trường Unix. Không thực hiện chúng trên thư mục hệ thống, ứng dụng đang chạy hoặc đường dẫn dữ liệu thật khi chưa kiểm tra quyền và hậu quả.

### Dùng cú pháp ký hiệu

```bash
# Chỉ owner được đọc và ghi tệp; các lớp khác không có quyền.
chmod u=rw,go= notes.txt

# Owner: rw-, group: r--, others: ---.
chmod u=rw,g=r,o= report.txt

# Thêm quyền execute cho owner, không thay những bit khác.
chmod u+x script.sh
```

### Dùng dạng bát phân

```bash
chmod 600 secrets.txt
chmod 640 report.txt
chmod 750 private_project
```

| Mode | Tệp/thư mục mẫu | Lý do lựa chọn |
| --- | --- | --- |
| `600` | Tệp có thông tin riêng được owner đọc/ghi | Không cấp quyền nhóm/others theo mode bits |
| `640` | Báo cáo owner ghi, group đọc | Chia sẻ đọc trong nhóm |
| `700` | Thư mục cá nhân chỉ owner truy cập | Không mở đường đi cho group/others |
| `750` | Thư mục project owner quản lý, group đọc/đi qua | Nhóm có thể truy cập các entry được cho phép |
| `755` | Thư mục công khai đọc/đi qua | Others có thể đi qua, owner ghi |

`chmod` thay đổi mode bits và có thể tương tác với **ACL mask/entry** theo quy tắc của hệ thống. `chmod 600` không thể được xem là một giải pháp bảo mật đầy đủ nếu process đang có đặc quyền cao, file còn bản sao ở nơi khác hoặc filesystem/chính sách khác cho phép truy cập.

### Ai được gọi chmod?

Một process không được phép thay mode của bất kỳ file tùy ý. Trên các hệ Unix, quyền thay mode thường thuộc **owner** hoặc chủ thể có năng lực/đặc quyền thích hợp, và vẫn có thể bị hạn chế bởi chính sách, môi trường hoặc filesystem.

### Tránh đặt quyền quá rộng để “sửa nhanh”

```bash
# Ví dụ cần tránh khi không có lý do rõ:
chmod 777 private_project
```

`777` cấp đọc/ghi/traverse cho mọi lớp trên một thư mục theo mode bits. Điều này có thể làm tăng rủi ro sửa, xóa hoặc thay thế entry bởi những tài khoản khác. Trước khi cấp rộng, hãy xác định **người dùng/nhóm nào thật sự cần loại thao tác nào**.

## 9. Umask: hạn chế quyền mặc định khi tạo mới

**Umask** là một mặt nạ thường được dùng trong quá trình tạo file/thư mục để **tắt bớt những bit quyền được yêu cầu ban đầu**:

\[
\operatorname{mode}_{final}
=\operatorname{mode}_{requested}\ \&\ \sim\operatorname{umask}
\]

Đây là mô hình cho các bit quyền liên quan; các yếu tố như **default ACL, mode đặc biệt, filesystem, policy** có thể ảnh hưởng kết quả chi tiết.

### Ví dụ umask `027`

Với giả định một ứng dụng tạo file thông thường bằng mode yêu cầu `0666` và thư mục bằng `0777`:

\[
0666\ \&\ \sim 0027=0640,
\]

\[
0777\ \&\ \sim 0027=0750.
\]

Kết quả dự kiến:

- File mới: owner đọc/ghi, group đọc, others không có quyền.
- Directory mới: owner đầy đủ, group đọc/traverse, others không có quyền.

**Umask không tự cấp quyền bị thiếu.** Nếu ứng dụng chỉ yêu cầu `0600`, umask `0000` không tự biến nó thành `0666`. Umask chủ yếu **loại bit**, không thêm bit.

### Vì sao tệp thường không có execute mặc định?

Ứng dụng thường tạo file dữ liệu với mode yêu cầu kiểu `0666` thay vì `0777`; do đó dù umask có cho phép execute, bit `x` không tự xuất hiện nếu chương trình tạo file không yêu cầu nó.

### Umask là một phần cấu hình thực thi

Trong Unix-like, umask thường là thuộc tính của process và được thừa hưởng theo cơ chế tạo process thích hợp. Dịch vụ khởi chạy bởi service manager có thể có umask khác phiên shell của người quản trị.

Vì vậy, đừng dựa vào “terminal hiện có umask X” để khẳng định mọi file do service tạo đều có quyền như vậy. Cần kiểm tra **chính môi trường chạy service**.

## 10. ACL: khi ba lớp owner/group/others chưa đủ

Mode bits rất gọn nhưng chỉ biểu diễn ba lớp cơ bản. Một dự án có thể cần **cho một người cụ thể đọc tệp** mà không muốn thêm người đó vào nhóm được phép sửa các tài nguyên khác.

**Access Control List (ACL)** cho phép mô tả quyền chi tiết hơn theo các entry gắn với người dùng/nhóm/tài nguyên, tùy hệ điều hành và filesystem.

### Ví dụ ý tưởng POSIX ACL

```text
owner lan       : rw-
user minh       : r--
group analysts  : r--
others          : ---
```

Các hệ có POSIX ACL thường cung cấp công cụ như:

```bash
getfacl report.txt
# Ví dụ thêm entry theo UID/tên đã xác nhận, trong môi trường cho phép:
setfacl -m u:minh:r-- report.txt
```

Đây chỉ là ví dụ minh họa trên hệ hỗ trợ `getfacl/setfacl`. Quyền thực tế còn chịu **ACL mask** — một giới hạn hiệu lực thường áp dụng cho nhóm quyền liên quan và named user/group entries — cùng các quy tắc mode và filesystem. Không nên đọc một entry `u:minh:rwx` rồi kết luận chắc chắn `minh` có quyền `rwx` hiệu lực nếu mask hạn chế.

### Default ACL cho thư mục

Một thư mục có thể thiết lập **default ACL** ảnh hưởng những ACL mới khi tạo entry bên trong, theo quy tắc filesystem. Điều này hữu ích với thư mục cộng tác, nhưng cần kiểm tra:

- Quyền **traversal** trên đường dẫn.
- ACL thực tế của các tệp mới.
- Umask và mode ứng dụng yêu cầu.
- Quy tắc kế thừa hoặc mask.

**ACL chi tiết không tự tốt hơn ACL đơn giản**. Nhiều entry chồng chéo có thể gây khó kiểm toán; ưu tiên nhóm có vai trò rõ ràng nếu đáp ứng được yêu cầu.

## 11. Root, Administrator và vì sao tài khoản quản trị cần hạn chế

Trên Unix/Linux, **UID 0**, thường gọi là **root**, có vai trò quản trị đặc biệt trong nhiều cơ chế của hệ thống. Trên Windows, nhóm **Administrators** và các privilege trong token cung cấp các khả năng quản lý, nhưng quyền hiệu lực phụ thuộc token/UAC, policy và ngữ cảnh hoạt động.

Một công việc có quyền quản trị quá rộng có thể:

- Sửa file cấu hình của nhiều dịch vụ.
- Đọc dữ liệu của các tài khoản khác nếu các cơ chế bảo vệ cho phép.
- Thay đổi quyền truy cập và danh tính.
- Can thiệp vào tiến trình hoặc tài nguyên hệ thống.

Vì vậy, một process nhận dữ liệu Internet không nên có quyền quản trị toàn máy **chỉ để được phép ghi một tệp log**.

### Root không nhất thiết bỏ qua tất cả mọi kiểm tra

Trên Linux, nhiều quyền của root được phân rã thành **capabilities**. Những cơ chế như **SELinux/AppArmor, namespaces, seccomp, mount policy và lockdown** vẫn có thể giới hạn hành vi theo cấu hình. “UID 0” bên trong một user namespace/container cũng không tự tương đương **root không giới hạn trên host**.

Tuy vậy, chạy với quyền cao thường tăng đáng kể **phạm vi thiệt hại** khi chương trình gặp lỗi hoặc bị chiếm quyền điều khiển. Nên tránh đưa ra giả định “root luôn làm được mọi thứ” hoặc “root trong container hoàn toàn vô hại”.

### Không biến tài khoản admin thành tài khoản sử dụng hàng ngày cho mọi tác vụ

Một nhân viên có thể cần quyền đọc tài liệu, một công việc triển khai cần quyền cập nhật một thư mục ứng dụng, còn người quản trị bảo mật mới cần quản lý chính sách toàn hệ thống. Gộp tất cả quyền ấy vào một tài khoản thường trực làm tăng:

- Bề mặt tấn công khi tài khoản bị lộ.
- Số thao tác có thể gây sự cố do nhầm lẫn.
- Khó phân biệt ai đã thực hiện hoạt động đặc quyền.
- Khó thu hồi riêng từng quyền khi thay đổi nhiệm vụ.

## 12. Nâng quyền có kiểm soát: sudo, UAC và ranh giới trách nhiệm

Một số thao tác cần đặc quyền cao: thay cấu hình hệ thống, cài dịch vụ hoặc quản lý tài khoản. **Đặc quyền tối thiểu không đòi cấm hoàn toàn quyền cao**, mà đòi giới hạn **ai được sử dụng, sử dụng cho việc gì và trong bao lâu**.

### sudo trên Unix/Linux

`sudo` cho phép chạy một lệnh với một danh tính/ủy quyền khác theo **chính sách sudoers/PAM và cấu hình liên quan**. Quyền thực tế không chỉ phụ thuộc việc nhập mật khẩu thành công.

Ví dụ khái niệm:

```text
Tài khoản thường
    |
    +-- Yêu cầu tác vụ quản trị cụ thể
           |
           v
    Chính sách xác định lệnh/danh tính được phép
           |
        Cho phép hoặc từ chối
```

**Cấp quyền chạy một chương trình** có thể tương đương cấp nhiều quyền hơn dự kiến nếu chương trình cho mở shell, thực thi lệnh tùy ý, nạp plugin hoặc ghi file vào đường dẫn có thể ảnh hưởng các dịch vụ khác. Vì vậy một policy chỉ liệt kê tên chương trình mà không hiểu hành vi thực tế có thể **không đủ chặt**.

### Windows UAC

**User Account Control (UAC)** có thể tách hoạt động thường ngày và hoạt động nâng quyền đối với những tài khoản phù hợp. Nó là một cơ chế hỗ trợ kiểm soát nâng quyền và giảm rủi ro thao tác vô tình, **không thay thế** quản lý ACL, quản trị danh tính hoặc bảo vệ mọi dữ liệu.

### Nâng quyền tạm thời thay cho quyền thường trực

Một chính sách hợp lý có thể là:

1. Người dùng làm việc hàng ngày bằng quyền thông thường.
2. Khi cần tác vụ cụ thể, họ yêu cầu **quyền cao có phạm vi**.
3. Hệ thống xác thực/bắt buộc phê duyệt theo mức rủi ro.
4. Thực hiện thao tác, ghi nhận và kết thúc phiên đặc quyền.
5. Thu hồi quyền tạm thời hoặc để quyền hết hạn.

Trong doanh nghiệp, mô hình **just-in-time (JIT) access** và **just-enough administration (JEA)** giúp thu hẹp cả thời gian lẫn tập thao tác. Chi tiết triển khai thay đổi theo nền tảng.

## 13. Setuid, setgid và các bit đặc biệt

Trên Unix, ngoài chín bit `rwx` cơ bản còn có những mode bits đặc biệt như **set-user-ID (setuid)**, **set-group-ID (setgid)** và **sticky bit**. Chúng có ngữ nghĩa khác nhau với file và directory, phụ thuộc OS/filesystem/chính sách.

### Setuid trên executable

Trên những nền tảng Unix hỗ trợ, khi một executable phù hợp có bit **setuid**, việc thực thi có thể khiến process sử dụng **effective UID** gắn với owner của file theo quy tắc nền tảng, không đơn thuần giữ mọi quyền của người gọi.

Điều này từng được sử dụng cho chương trình cần thực hiện một thao tác đặc quyền thay mặt người dùng. Nhưng nó cũng tạo **ranh giới bảo mật khó**: đầu vào, biến môi trường, đường dẫn, file descriptor và mọi thư viện mà chương trình sử dụng đều cần được xem xét.

### Không dùng setuid làm “giải pháp nhanh” để sửa lỗi permission

Nếu một dịch vụ không mở được tệp, phương án đúng không tự động là cấp setuid/root cho executable. Trước tiên phải xác định:

- Tệp nào cần truy cập?
- Cần quyền đọc, ghi hay tạo mới?
- Tài khoản hoặc nhóm nào nên có quyền đó?
- Có thể chuyển dữ liệu qua một dịch vụ hẹp quyền hơn không?

Đặc quyền được nâng **ở phạm vi process**, nên lỗi trong mã xử lý input không tin cậy có thể có hậu quả lớn hơn.

### Setgid trên thư mục cộng tác

Trên nhiều filesystem Unix, setgid trên **directory** có thể khiến file/thư mục mới bên trong nhận **group của thư mục cha** thay vì nhóm mặc định khác, giúp cộng tác trong một nhóm dự án.

Ví dụ nếu thư mục `/srv/team` thuộc nhóm `writers`, việc kế thừa group có thể thuận lợi. Nhưng **group ownership không tự cấp đầy đủ quyền ghi/đọc**: mode, umask, default ACL và các chính sách khác vẫn quyết định.

### Sticky bit xem lại theo ngữ cảnh

Sticky bit trên directory chia sẻ giúp hạn chế **xóa/đổi tên entry của người khác**, không dùng để bảo vệ nội dung theo kiểu mã hóa hoặc phân quyền đọc.

## 14. Linux capabilities: phân rã một phần đặc quyền root

Linux hỗ trợ mô hình **capabilities** để phân chia một số thao tác đặc quyền thành các quyền nhỏ hơn thay vì xem tất cả là một quyền quản trị tổng quát.

Một vài ví dụ khái niệm:

| Capability | Loại thao tác mà nó có thể cho phép theo điều kiện thích hợp |
| --- | --- |
| `CAP_NET_BIND_SERVICE` | Bind socket tới các cổng Internet đặc quyền trên hệ có quy tắc đó |
| `CAP_CHOWN` | Một số thay đổi owner/group của file |
| `CAP_DAC_OVERRIDE` | Bỏ qua một số kiểm tra DAC cho file |
| `CAP_SYS_TIME` | Một số thao tác đặt đồng hồ hệ thống |
| `CAP_SYS_ADMIN` | Nhóm thao tác quản trị rộng, không nên coi là quyền nhỏ hẹp |

**Capabilities không phải “bật một cờ là luôn làm được thao tác”**: điều kiện còn phụ thuộc các tập capability của thread, user namespace, filesystem, seccomp, MAC, cấu hình kernel và phạm vi thao tác.

### Nguyên tắc chọn capability

Nếu một dịch vụ chỉ cần bind cổng mà hệ thống xem là đặc quyền, cấp cả **root không giới hạn** thường có phạm vi lớn hơn yêu cầu. Có thể xem xét capability thích hợp, socket activation, reverse proxy hoặc giải pháp hạ tầng khác.

Tuy nhiên, đừng coi mọi capability là vô hại. Đặc biệt, những capability có phạm vi rộng như `CAP_SYS_ADMIN` có thể cho phép nhiều thao tác nguy hiểm; cấp chúng để “cho chạy được” có thể vô hiệu hóa nhiều lớp phòng vệ kỳ vọng.

### File capabilities và phạm vi của binary

Trên Linux có cơ chế gắn capability với executable trong những điều kiện phù hợp. Cần đánh giá **bản thân executable và toàn bộ thư viện/đầu vào mà nó xử lý**, không chỉ tên quyền. Một file có thể bị người có quyền ghi thay thế, hoặc chương trình có thể tải mã ngoài, nên quyền được cấp có thể bị sử dụng theo cách chưa dự kiến.

Để hiểu cấu hình đang chạy, phải kiểm tra **effective capabilities và các cơ chế giới hạn** của process thật, không chỉ một file cấu hình được viết từ trước.

## 15. DAC, MAC và sandbox: nhiều lớp quyết định cùng tồn tại

**Discretionary Access Control (DAC)** cho phép quyền gắn với tài nguyên được quyết định phần nào bởi owner/administrator theo chính sách; mode bits Unix và nhiều ACL là ví dụ thường gặp.

**Mandatory Access Control (MAC)** áp đặt những chính sách hệ thống mà process/owner thường không được tự ý nới lỏng hoàn toàn. Trên Linux, **SELinux** hoặc **AppArmor** có thể áp những ràng buộc bổ sung cho process và tài nguyên tùy chế độ/cấu hình.

### Quyền truy cập thực tế là giao của nhiều ràng buộc

Khái niệm:

\[
\mathrm{Allow}_{effective}
=\mathrm{DAC\_allow}\land\mathrm{MAC\_allow}
\land\mathrm{Sandbox\_allow}\land\mathrm{OtherPolicies\_allow},
\]

trong một mô hình đơn giản khi tất cả lớp liên quan phải cho phép. Hệ thống thực có thêm luật ưu tiên, ngoại lệ, token, capability và cách xử lý tùy cơ chế; công thức trên là **trực giác nhiều lớp**, không phải trình tự thuật toán cụ thể của mọi kernel.

### Ví dụ đa lớp

Một file có mode `644` nên người dùng có thể đọc theo DAC thông thường, nhưng process được chạy trong một profile AppArmor có thể bị **cấm đọc** đường dẫn đó. Ngược lại, profile MAC cho phép đọc cũng **không có nghĩa** process vượt qua mọi kiểm tra DAC thông thường nếu nó thiếu quyền cần thiết.

### Sandbox có những loại giới hạn nào?

- Quyền truy cập file hoặc đường dẫn.
- Tập system calls/khả năng thao tác kernel được sử dụng.
- Namespace về filesystem, process, network hoặc người dùng.
- Hạn mức CPU, RAM, process, I/O.
- Quyền tới thiết bị, socket và secret.

**Sandbox không thay thế validation nghiệp vụ.** Một chương trình bị chặn đọc `/etc/shadow` vẫn có thể trả dữ liệu của khách A cho khách B nếu ứng dụng đã được phép đọc cả hai bản ghi trong database mà không kiểm tra quyền ở API.

## 16. Windows: NTFS permissions, ACL và quyền hiệu lực

Trên Windows, các đối tượng bảo mật có thể dùng **security descriptor** chứa thông tin như owner, DACL và SACL tùy loại đối tượng. Đối với kiểm soát truy cập thông thường:

- **DACL (Discretionary ACL)** mô tả những access control entries cho phép/từ chối các quyền.
- **SACL** liên quan tới kiểm toán và một số nhãn/chính sách hệ thống theo cơ chế Windows.
- Một process sử dụng **access token** khi hệ thống thực hiện access check.

Các quyền có thể cụ thể như **read data**, **write data**, **append**, **execute**, **delete**, **change permissions** hay **take ownership**, tùy object. Không có ánh xạ hoàn hảo “`rwx` Unix = mọi quyền NTFS Windows”.

### Quyền hiệu lực không chỉ là một ô tích

Để đánh giá truy cập, cần xét:

1. SID người dùng và những SID nhóm trong token.
2. Những ACE cho phép/từ chối và **thứ tự/quy tắc áp dụng**.
3. Các quyền kế thừa từ thư mục, quyền explicit, quyền trong token.
4. Quy tắc **integrity level** và chính sách bổ sung.
5. Loại quyền được yêu cầu khi mở object.

Nói “deny luôn thắng mọi allow” là cách nói **quá thô**: việc xét DACL thực tế phụ thuộc thứ tự ACE, canonical ordering, phạm vi quyền đã được cấp và các cơ chế access-check. Khi cần kết luận, phải kiểm tra **effective access** theo đối tượng và danh tính thực tế.

### Kế thừa quyền và chia sẻ mạng

Một tệp trên volume NTFS có thể kế thừa ACL từ thư mục. Nếu truy cập qua SMB share, **quyền chia sẻ** và quyền filesystem còn có thể cùng giới hạn kết quả. Một người đọc tệp trực tiếp tại máy có thể có quyền khác khi đi qua một share với policy chặt hơn.

### UAC, integrity và service identity

Một dịch vụ Windows có thể chạy với tài khoản dịch vụ chuyên dụng, LocalService, NetworkService hoặc danh tính khác theo cấu hình. Chạy mọi service bằng tài khoản có đặc quyền rộng không nên là mặc định.

Trên Windows, cần kiểm tra **quyền file/registry/service object, token, quyền mạng và các policy bảo vệ**. Chỉ thay quyền trên thư mục chưa chắc xử lý hết mọi ranh giới.

## 17. RBAC, ABAC và nguyên tắc tách quyền

Mode bits và ACL phù hợp cho nhiều tài nguyên hệ điều hành, nhưng ứng dụng lớn còn cần chính sách gắn với **vai trò và thuộc tính nghiệp vụ**.

### RBAC — Role-Based Access Control

**RBAC** gán permission cho **vai trò**, rồi gán người dùng hoặc principal vào vai trò.

```text
User Lan -> role "viewer" -> permission "read_report"
User Minh -> role "editor" -> permissions "read_report", "edit_report"
```

Ưu điểm: dễ quản trị khi nhiều người có cùng công việc, thay vì gán từng permission trực tiếp cho từng người.

### ABAC — Attribute-Based Access Control

**ABAC** dùng các thuộc tính của chủ thể, đối tượng, hành động và ngữ cảnh:

```text
Cho phép xem đơn hàng khi:
  user.organization_id == order.organization_id
  AND user.account_status == "active"
  AND action == "read"
```

Quy tắc có thể phức tạp hơn RBAC thuần, nhưng diễn đạt tốt những điều kiện phụ thuộc **người sở hữu dữ liệu, tổ chức và trạng thái tài nguyên**.

### Kết hợp RBAC và ABAC

Một chính sách thực tế:

\[
\operatorname{AllowRead}(u,o)
=\operatorname{HasRole}(u,\text{viewer})
\land\operatorname{SameTenant}(u,o).
\]

Vai trò `viewer` là cần, nhưng chưa đủ: người dùng còn phải thuộc đúng tenant của bản ghi. Nếu chỉ kiểm tra role mà bỏ điều kiện tenant, mọi viewer có thể đọc dữ liệu của nhau.

### Separation of duties — tách trách nhiệm

**Separation of duties (SoD)** hạn chế việc một người vừa tạo vừa phê duyệt/chốt toàn bộ một giao dịch nhạy cảm mà không có kiểm soát độc lập.

Ví dụ:

- Người tạo đề nghị thanh toán không thể một mình phê duyệt chuyển khoản lớn.
- Người sửa policy không đồng thời là người duy nhất xác nhận thay đổi policy đó.
- Tài khoản chạy ứng dụng không có quyền sửa chính các policy bảo vệ nó.

Đây là một hình thức đặc quyền tối thiểu ở **cấp quy trình**. Nó không chỉ làm ít quyền hơn, mà còn phân chia những quyền xung đột để giảm lạm dụng hoặc lỗi.

### Mặc định từ chối và rà soát định kỳ

Một cách thiết kế an toàn là **deny by default**: nếu một thao tác không được policy cho phép rõ ràng thì từ chối. Khi người dùng thay vị trí công việc, dự án kết thúc hoặc tài khoản không còn dùng, quyền nên được **thu hồi**.

Điều này tránh hiện tượng **privilege creep**: quyền chỉ được bổ sung theo thời gian nhưng hiếm khi bị gỡ, làm tài khoản dần có nhiều khả năng hơn yêu cầu hiện tại.

## 18. Nguyên tắc đặc quyền tối thiểu: phạm vi, thời gian và chức năng

PoLP không chỉ hỏi “người dùng có quyền admin không?”. Ta cần ít nhất bốn chiều:

| Chiều | Câu hỏi | Ví dụ giảm quyền |
| --- | --- | --- |
| **Chủ thể** | Ai cần quyền? | Service account riêng thay vì dùng tài khoản người quản trị |
| **Tài nguyên** | Cần truy cập đối tượng nào? | Chỉ `/srv/app/data` thay vì mọi thư mục |
| **Thao tác** | Cần làm gì? | Chỉ đọc config, chỉ append log |
| **Thời điểm/ngữ cảnh** | Khi nào và trong điều kiện nào? | Quyền triển khai hết hạn sau cửa sổ bảo trì |

Một số tổ chức còn xét **vị trí, loại thiết bị, mức tin cậy, mức dữ liệu và tài nguyên của tenant**. Không có một biểu diễn duy nhất phù hợp mọi hệ thống; quan trọng là giảm quyền đến mức **đủ hoạt động mà không tạo quyền không cần thiết**.

### Phương pháp “quyền bắt buộc tối thiểu”

Với một chương trình, lập bảng tất cả thao tác thực sự cần:

```text
Dịch vụ đọc cấu hình:
    READ /etc/myservice/config.yaml

Dịch vụ ghi log:
    APPEND /var/log/myservice/app.log

Dịch vụ gọi DB:
    CONNECT db.internal:5432
    SELECT/INSERT trên một số bảng cần thiết

Không yêu cầu:
    WRITE vào /etc
    READ mọi home directory
    MANAGE_USERS
    CAP_SYS_ADMIN
    toàn quyền DBA
```

Những đường dẫn/cổng này là **ví dụ minh họa**, không phải cấu hình chuẩn cho một môi trường bất kỳ.

### Đặt câu hỏi trước khi cấp quyền

1. Có thể thay thao tác nguy hiểm bằng một API nhỏ hơn không?
2. Có thể cho quyền trên **một file** thay vì **cả thư mục** không?
3. Nếu cần ghi log, có thể dùng logging service hoặc stdout thay vì cấp quyền trên thư mục hệ thống không?
4. Có thể dùng token **chỉ đọc, giới hạn scope hoặc có hạn** không?
5. Khi chương trình bị chiếm quyền, tài nguyên nào sẽ bị ảnh hưởng?

### Least privilege khác least functionality nhưng bổ trợ nhau

**Least functionality** khuyến nghị chỉ bật những chức năng/dịch vụ cần thiết, chẳng hạn không chạy daemon không sử dụng hoặc không mở endpoint debug ngoài mạng. **Least privilege** giới hạn quyền của các chức năng vẫn phải hoạt động.

Giảm cả **số tính năng mở ra bên ngoài** lẫn **quyền của tính năng** thường hữu ích hơn chỉ giảm một phía.

## 19. Privilege separation: chia ứng dụng thành vùng tin cậy khác nhau

Một ứng dụng không nhất thiết phải dùng **một bộ quyền duy nhất cho tất cả công việc**.

Giả sử một dịch vụ nhận ảnh từ Internet, lưu nội dung đã qua kiểm tra và cập nhật metadata. Có thể tách:

- **HTTP frontend:** nhận request, xử lý parsing và validation ở quyền thấp.
- **Image worker:** xử lý file trong sandbox với quyền tối thiểu đối với vùng tạm.
- **Storage broker:** một thành phần hẹp, có quyền ghi đúng khu vực lưu trữ được chỉ định.
- **Database adapter:** tài khoản DB chỉ có các thao tác cần thiết.

```mermaid
flowchart TB
    U["Người dùng gửi ảnh"] --> F["Frontend: quyền thấp"]
    F --> V["Validator / giới hạn kích thước"]
    V --> W["Worker xử lý ảnh trong sandbox"]
    W --> B["Storage broker: quyền ghi hẹp"]
    B --> S["Thư mục dữ liệu được phép"]
    B --> D["Metadata DB: quyền SQL giới hạn"]
    F -. "Không có quyền quản trị hệ thống" .-> X["Các tệp/tài nguyên khác"]
```

Sơ đồ là mô hình thiết kế; các component có thể là process riêng hoặc module phụ thuộc chính sách isolation. Nếu tất cả nằm chung **một process có cùng quyền hệ điều hành**, việc đặt tên class `StorageBroker` không tự tạo ranh giới đặc quyền. Muốn tách quyền thật, cần cơ chế cưỡng chế phù hợp: process identity, sandbox, broker có kiểm tra, capability hoặc một dịch vụ độc lập.

### Tách quyền làm giảm “blast radius”

**Blast radius** là phạm vi hệ thống bị tác động khi một thành phần gặp lỗi hoặc bị khai thác. Nếu parser ảnh không có quyền đọc database bí mật hoặc sửa file hệ thống, một lỗi ở parser có thể có hậu quả **giới hạn hơn**.

Nhưng ranh giới vẫn có thể bị vượt nếu broker cho phép thao tác quá rộng, giao thức IPC thiếu xác thực, hoặc kẻ tấn công có thể điều khiển worker gửi yêu cầu không được kiểm tra.

### Broker phải xác minh yêu cầu

Một broker có quyền ghi file không nên chấp nhận mọi path do frontend gửi rồi viết tùy ý. Nó cần xác minh **phạm vi tài nguyên, quy tắc đặt tên, danh tính yêu cầu, kích thước và hành vi cạnh tranh**. Nếu không, ta chỉ chuyển quyền nguy hiểm sang nơi khác mà không giới hạn được.

## 20. Service account và quyền trên filesystem của một ứng dụng

Hãy thiết kế một dịch vụ `report-api` có nhu cầu:

1. Đọc tệp cấu hình.
2. Đọc báo cáo đã chuẩn bị.
3. Ghi bản xuất kết quả vào một thư mục riêng.
4. Gửi log qua stdout/nhật ký dịch vụ.
5. Kết nối DB chỉ đọc để tra metadata.

Một mô hình quyền:

| Đối tượng | Danh tính chạy `report-api` cần | Không cần |
| --- | --- | --- |
| Tệp config | Đọc | Ghi/sửa quyền |
| Thư mục báo cáo nguồn | Traverse + đọc các file cụ thể | Xóa/sửa nguồn |
| Thư mục output | Tạo/ghi entry và quyền cần thiết | Ghi mọi nơi trên hệ thống |
| Database | `SELECT` trên bảng cần thiết | `DROP TABLE`, quản trị người dùng DB |
| Network | Kết nối endpoint DB cần thiết | Truy cập mọi dịch vụ quản trị |
| OS | Chạy binary, dùng RAM/CPU theo hạn mức | UID 0, quản lý thiết bị |

### Quyền thư mục phải đủ theo đường dẫn

Nếu output là `/srv/report-api/output/`, service cần khả năng đi qua các thư mục tổ tiên và quyền tạo entry trong `output`. Nó **không nhất thiết** cần quyền ghi vào `/srv` hoặc `/srv/report-api`.

Nếu config chứa secret, phải xem xét **ai được đọc** và liệu service có cần nhận secret qua file hay một cơ chế quản lý secret riêng. Dùng mode `644` cho file config chứa mật khẩu có thể mở quyền đọc quá rộng.

### Ví dụ cấu hình service manager ở mức khái niệm

Một đơn vị dịch vụ Linux `systemd` có thể nêu:

```ini
[Service]
User=report-api
Group=report-api
WorkingDirectory=/srv/report-api
ExecStart=/srv/report-api/bin/server
NoNewPrivileges=yes
PrivateTmp=yes
ProtectSystem=strict
ReadWritePaths=/srv/report-api/output
```

Đây là **đoạn cấu hình minh họa**, không phải unit triển khai đầy đủ hay bảo đảm an toàn cho mọi server. Tính hợp lệ và mức hỗ trợ phụ thuộc phiên bản/cấu hình systemd, filesystem, mount namespace, quyền DAC của thư mục, vị trí thư viện và tài nguyên khác.

**`ReadWritePaths` không tự cấp quyền DAC**: nếu danh tính `report-api` không có quyền ghi directory, đưa đường dẫn vào danh sách cho phép của sandbox không làm thao tác tự thành công.

`NoNewPrivileges` giúp hạn chế những cách process nhận đặc quyền mới qua `execve` trong những điều kiện Linux phù hợp, nhưng không thay thế mọi policy. Khi ứng dụng cần bind cổng đặc quyền hoặc dùng thiết bị, phải thiết kế các quyền đó riêng thay vì bật root toàn bộ.

### Kiểm tra hành vi thực tế

Khi triển khai thật, cần kiểm tra **credential thực tế của process**, quyền đi qua đường dẫn, quyền đọc/ghi cụ thể và những giới hạn sandbox. Không kết luận chỉ từ việc file unit có vài dòng bảo vệ rằng dịch vụ đã tuân least privilege.

## 21. Container, namespace và vì sao root trong container vẫn cần kiểm soát

**Container** thường được xây dựng bằng nhiều cơ chế OS thay vì tạo một kernel mới cho từng container. Trên Linux, những thành phần hay gặp:

- **Namespaces:** cô lập góc nhìn một số tài nguyên, như process IDs, filesystem mounts, hostname, network hoặc user IDs.
- **Cgroups:** quản lý/hạn chế tiêu thụ tài nguyên như CPU, memory và số process theo cấu hình.
- **Capabilities:** thu hẹp một số đặc quyền của process.
- **Seccomp:** giới hạn tập lời gọi hệ thống hoặc thao tác theo filter.
- **MAC và filesystem policy:** giới hạn thêm quyền tới tệp, thiết bị và tài nguyên.

### User namespace và ánh xạ UID

Một process có thể thấy mình là **UID 0 trong một user namespace**, nhưng UID ấy có thể ánh xạ tới một UID khác ở bên ngoài namespace và không có những đặc quyền toàn quyền trên host. Điều đó giúp xây cơ chế cô lập có ích, nhưng **chỉ tên “root” ở trong container không mô tả đủ quyền hiệu lực**.

Ngược lại, cấu hình container quá rộng, mount nhạy cảm từ host, chia sẻ socket quản trị hoặc cho nhiều capabilities có thể mở rộng rủi ro rất lớn.

### Ví dụ nguyên tắc triển khai

Một ứng dụng container có thể:

1. Chạy bằng một **UID/GID không đặc quyền**.
2. Mount filesystem root dạng chỉ đọc khi không cần ghi.
3. Chỉ cho ghi vào thư mục dữ liệu được chỉ định.
4. Giảm capabilities, syscall access và device access phù hợp.
5. Giới hạn tài nguyên để tránh một workload chiếm hết máy.
6. Không mount socket điều khiển host vào container nếu chức năng không đòi hỏi.

### Giới hạn trách nhiệm

Namespace có thể khiến process nhìn thấy một tập process và đường dẫn khác, nhưng **không thay việc ứng dụng kiểm tra quyền trên đơn hàng**. Một lỗi kiểm soát truy cập ở API vẫn tồn tại nếu tất cả người dùng ứng dụng gọi cùng một process có quyền DB rộng.

**Container là một lớp cách ly**, không phải bằng chứng tự động rằng chương trình có đặc quyền tối thiểu.

## 22. Quyền đi theo tài nguyên đã mở: file descriptor và handle

Khi mở thành công một file/socket, process có thể nhận **file descriptor** (Unix) hoặc **handle** (Windows) biểu diễn khả năng thao tác với một tài nguyên theo quyền đã được thiết lập.

```text
Process
    |
    +--> fd 3 --(quyền truy cập tại lần mở)--> Open file description
                                         |
                                         v
                                      File
```

### Quyền tại lúc mở và quyền khi dùng không hoàn toàn giống kiểm tra đường dẫn mỗi lần

Trong mô hình Unix thông thường, sau khi process mở file thành công ở mode đọc phù hợp, nó có thể dùng descriptor đã mở để đọc ngay cả khi **tên đường dẫn bị xóa** trong một số điều kiện. Vì descriptor tham chiếu tới một **open file description/object kernel**, không đơn thuần là chuỗi path.

Tuy vậy, điều này **không có nghĩa** mọi thao tác trên descriptor luôn bỏ qua mọi kiểm tra bảo mật về sau: các cơ chế MAC, kiểm tra theo thao tác, mount, filesystem, tài nguyên hoặc quyền process có thể tác động tùy hệ.

### Descriptor có thể được kế thừa hoặc chuyển giao

Một process có thể:

- Tạo child process kế thừa một số descriptor theo quy tắc spawn/fork/exec.
- Chuyển descriptor cho process khác qua IPC thích hợp.
- Nhận một socket do service manager mở sẵn (socket activation).

Điều này có thể giúp **tách quyền**: một broker có quyền mở tệp đặc biệt, rồi chỉ chuyển **descriptor đã kiểm tra** cho worker không có quyền tự mở toàn bộ thư mục.

### Nhưng cũng có rủi ro rò rỉ quyền

Nếu một process vô tình truyền descriptor chứa secret hoặc socket quản trị cho child không đáng tin, child có thể sử dụng khả năng được chuyển **dù nó không có quyền tự mở đường dẫn ban đầu**.

Vì vậy cần kiểm tra:

- Descriptor/handle nào có thể được kế thừa.
- Những handle nào phải đóng trước khi tạo process con.
- Cơ chế **close-on-exec** hoặc policy tương đương.
- Quyền thực tế gắn với descriptor đang cấp, không chỉ tên file.

### Capability theo nghĩa thiết kế

Một **capability** là khái niệm về một tham chiếu/quyền có thể được dùng để thực hiện thao tác trên tài nguyên theo cơ chế bảo vệ cụ thể. Đừng nhầm khái niệm **capability-based security** rộng với riêng **Linux capabilities** ở mục 14; chúng có liên hệ về tinh thần thu hẹp quyền nhưng cấu trúc và ngữ nghĩa không giống hệt.

## 23. Confused deputy: một dịch vụ có quyền làm hộ sai người

**Confused deputy** xảy ra khi một thành phần có quyền cao hoặc quyền đặc biệt bị một chủ thể khác khiến sử dụng quyền ấy **ngoài phạm vi chủ thể yêu cầu được phép**.

### Ví dụ dịch vụ xuất báo cáo

Giả sử dịch vụ có quyền đọc mọi file báo cáo trong `/srv/reports` và API:

```text
GET /download?filename=...
```

Người gọi chỉ được tải báo cáo thuộc dự án của mình. Nếu dịch vụ tin toàn bộ tên file do khách nhập và **dùng quyền OS của chính dịch vụ để mở tùy ý**, người gọi có thể nhận những dữ liệu mà tài khoản của họ không được xem — dù OS vẫn đang hoạt động “đúng” theo quyền của service.

### Nguyên nhân

- **Caller principal** không có quyền đọc dữ liệu khác.
- **Service principal** lại có quyền đọc nhiều dữ liệu để thực hiện công việc.
- Service không xác minh **đối tượng đích** thuộc quyền của caller.

### Thiết kế giảm rủi ro

1. Yêu cầu **mã tài nguyên logic** như `report_id`, không cho người dùng tùy ý quyết định đường dẫn hệ thống.
2. Xác thực caller và kiểm tra quyền **caller → report_id**.
3. Ánh xạ report ID thành đường dẫn nội bộ theo dữ liệu đáng tin.
4. Bảo đảm đường dẫn được giải quyết dưới phạm vi cho phép, với cơ chế chống nhầm symlink/đường đi thích hợp.
5. Tách service đọc dữ liệu dự án thành những phạm vi quyền nhỏ hơn nếu khả thi.

**Điểm mấu chốt:** OS biết quyền của process mở file; **ứng dụng phải bảo đảm process không dùng quyền đó thay mặt người không được phép**.

## 24. TOCTOU: kiểm tra quyền rồi thao tác sau có thể gặp thay đổi

**Time-of-check to time-of-use (TOCTOU)** là lớp lỗi khi phần mềm kiểm tra một điều kiện tại thời điểm `t_1`, nhưng tài nguyên hoặc trạng thái có thể thay đổi trước khi thao tác ở `t_2`.

### Một ví dụ đường dẫn

```python
import os

path = "shared/report.txt"
if os.access(path, os.R_OK):
    with open(path, "rb") as handle:
        data = handle.read()
```

Mã này **không nên được xem là cách kiểm tra quyền an toàn tuyệt đối** trước khi mở tệp:

- `os.access` kiểm tra theo những quy tắc danh tính và tùy chọn cụ thể; nó có thể không khớp hoàn toàn với credential sử dụng trong `open`.
- File/đường dẫn có thể đổi giữa lần kiểm tra và lần mở.
- Symlink hoặc entry trong directory có thể bị thay bởi một bên khác nếu họ có quyền.

### Hướng tư duy đúng

- Khi có thể, **thực hiện thao tác thật** và xử lý lỗi trả về, thay vì kiểm tra rồi tin rằng trạng thái không đổi.
- Với yêu cầu bảo vệ đường dẫn, sử dụng **các API mở theo directory descriptor/handle và ràng buộc giải quyết tên** phù hợp với nền tảng.
- Hạn chế người không tin cậy có quyền ghi các thư mục dùng để quyết định đường dẫn.
- Giữ những bất biến quan trọng trong **transaction hoặc vùng khóa đồng bộ** khi đối tượng liên quan có thể bị thay đổi.

Một ví dụ tối giản hơn:

```python
try:
    with open("shared/report.txt", "rb") as handle:
        data = handle.read()
except PermissionError:
    data = None
except FileNotFoundError:
    data = None
```

Điều này tránh **kiểm tra riêng trước khi mở**, nhưng **không tự giải quyết mọi yêu cầu chống symlink/đường dẫn vượt phạm vi**. Với code bảo mật cao, cần cơ chế kernel-level resolution constraints phù hợp và kiểm tra đặc tả.

### Kiểm tra quyền ứng dụng cũng có race

Giả sử client được phép sửa một đơn khi trạng thái `draft`, nhưng giữa lúc đọc trạng thái và cập nhật, thread khác chuyển đơn sang `paid`. Nếu không có giao dịch/kiểm soát phiên bản, thao tác có thể vi phạm quy tắc nghiệp vụ.

Vì vậy **authorization và concurrency** liên quan nhau: chính sách phải được thực thi **ở thời điểm thao tác có hiệu lực**, không chỉ khi trang giao diện được hiển thị.

## 25. Bảo vệ secret và credential trong chương trình thực tế

Một dịch vụ có thể cần khóa API hoặc thông tin DB. Đặc quyền tối thiểu còn áp dụng với **khả năng đọc và sử dụng secret**.

### Tránh cấp quá rộng

- Không cho mọi tài khoản đọc file cấu hình chứa mật khẩu.
- Không dùng một thông tin đăng nhập DB có toàn quyền quản trị cho dịch vụ chỉ cần `SELECT`.
- Không chuyển token quyền cao cho plugin không tin cậy.
- Không đặt credential thật trong mã nguồn công khai hoặc thông điệp log.

### File, biến môi trường và secret manager

Các kênh phổ biến có thể gồm **file được phân quyền**, biến môi trường process, injected secret hoặc dịch vụ quản lý secret. Không kênh nào hoàn toàn an toàn trong mọi mô hình:

- **Biến môi trường** có thể xuất hiện trong một số công cụ chẩn đoán/process inspection, dump hoặc môi trường child kế thừa, tùy OS/cấu hình.
- **File** cần quyền DAC/ACL/MAC, đường dẫn và quản lý vòng đời phù hợp.
- **Secret manager** cần cơ chế xác thực và phân quyền khi truy xuất, cùng kiểm tra cấp quyền và audit.

Điều quan trọng là **chọn theo mô hình đe dọa**, hạn chế principal được sử dụng, quản lý vòng đời/rotation và tránh tiết lộ trên đường ghi log/trace.

### Scope token và thời hạn

Một token cấp cho tác vụ chỉ cần đọc danh sách báo cáo nên được giới hạn **đối tượng/operation**, khi công nghệ hỗ trợ; đặt thời hạn hợp lý và có cơ chế thu hồi phù hợp.

Token chỉ còn hiệu lực 15 phút vẫn có thể gây hại trong 15 phút nếu phạm vi quyền là toàn bộ dữ liệu. **Thời hạn ngắn** và **scope hẹp** giải quyết hai chiều khác nhau của PoLP.

## 26. Ghi nhận, quan sát và rà soát quyền

Một hệ thống quyền có thể đúng trên giấy nhưng không còn đúng sau nhiều lần thay đổi. Cần **kiểm chứng liên tục** để tránh quyền tích lũy và cấu hình trôi khỏi thiết kế.

### Những sự kiện đáng theo dõi

1. Đăng nhập/đăng xuất, thất bại xác thực đáng chú ý.
2. Thay đổi thành viên nhóm/role.
3. Thay đổi ACL, owner hoặc các chính sách bảo vệ.
4. Yêu cầu nâng quyền và việc sử dụng quyền quản trị.
5. Từ chối truy cập tới tài nguyên nhạy cảm.
6. Thao tác đọc/xuất dữ liệu lớn có rủi ro cao.
7. Thay đổi service account, token scope, quyền cơ sở dữ liệu.

### Audit có giới hạn

Không nên ghi **toàn bộ bí mật, mật khẩu, access token hoặc nội dung nhạy cảm** vào log chỉ để điều tra. Cần cân bằng giữa:

- Khả năng xác định **ai/điều gì/khi nào/kết quả**.
- Mức độ chi tiết đủ phân tích sự cố.
- Quyền đọc log, lưu giữ và bảo vệ tính toàn vẹn.
- Khối lượng sự kiện và tác động hiệu năng.

### Rà soát định kỳ

Kiểm tra tài khoản không còn người chịu trách nhiệm, nhóm có nhiều thành viên không cần thiết, quyền tạm thời chưa thu hồi, token còn hoạt động, key cũ và service chạy bằng quyền cao dù không cần.

Một nguyên tắc vận hành hữu ích: **quyền mới phải có lý do và chủ sở hữu; quyền cũ phải có cách hết hạn hoặc được tái xác nhận**.

## 27. Case study 1: thư mục dự án có người xem và người sửa

Một nhóm nghiên cứu có ba loại người tham gia:

- **Owner/quản trị dự án:** tổ chức thư mục, xuất bản tài liệu và quản lý nhóm.
- **Editor:** tạo, đọc và sửa tài liệu đang làm việc.
- **Viewer:** chỉ được đọc tài liệu được chia sẻ.

Yêu cầu có vẻ đơn giản, nhưng cần tách quyền **đọc nội dung**, **đi qua thư mục**, **tạo entry**, **xóa/đổi tên**, và **thay quyền**.

### Bước 1 — Thiết kế bảng yêu cầu

| Tài nguyên | Owner | Editor | Viewer |
| --- | --- | --- | --- |
| `drafts/` | Toàn quyền theo chính sách | Đọc/ghi/tạo/sửa | Không |
| `published/` | Công bố/thu hồi | Đọc; có thể gửi bản chờ duyệt | Đọc |
| `secrets/` | Chỉ owner được chỉ định | Không | Không |
| ACL/quyền | Được quản lý theo quy trình | Không tùy ý thay | Không |

Nhóm `editors` và `viewers` có thể đại diện hai vai trò cơ bản; nhưng **không nên dùng nhóm viewer để mở quyền đọc `drafts`** nếu chỉ tài liệu đã xuất bản được công bố.

### Bước 2 — Phân tích quyền filesystem

Để viewer đọc file `published/summary.pdf`, họ cần:

1. Quyền đi qua mọi thư mục cần thiết tới `published`.
2. Quyền đọc file `summary.pdf`.
3. Không cần quyền ghi file hoặc quyền tạo/xóa entry.

Để editor tạo file trong `drafts`, họ cần những quyền thích hợp trên **directory `drafts`**, không nhất thiết quyền ghi vào các directory tổ tiên.

### Bước 3 — Xem xét quyền xóa tên file

Nếu nhiều editor cùng có quyền ghi/traverse trong một thư mục chia sẻ, họ có thể có khả năng xóa/đổi tên entry của nhau theo DAC thường, **dù từng file có owner khác nhau**, trừ khi có ràng buộc thêm.

Để quyết định đúng, cần hỏi:

- Nhóm có được xóa file của người khác không?
- Có cần sticky bit hoặc thư mục riêng từng editor?
- Có cần lịch sử phiên bản/khôi phục khi xóa nhầm không?
- Ai được xuất bản từ draft sang published?

Sticky bit giải quyết **một phần quyền xóa/đổi tên**, nhưng không tự tạo quy trình phê duyệt hay ghi lịch sử.

### Bước 4 — Tách thao tác xuất bản

Một dịch vụ xuất bản có thể nhận `document_id` và kiểm tra quyền người yêu cầu, sau đó di chuyển một tài liệu đã được duyệt sang `published`. Dịch vụ này có quyền ghi directory xuất bản, nhưng editor thường không được phép tùy ý ghi trực tiếp.

Điểm kiểm soát phải nằm ở **operation xuất bản**, không chỉ ở việc giao diện ẩn nút.

### Bước 5 — Đo bằng kiểm thử quyền

Một bộ kiểm thử thực tế nên xác nhận:

1. Viewer đọc tài liệu công khai được.
2. Viewer không thể tạo/xóa file ở `published`.
3. Viewer không thể truy cập `drafts` hoặc `secrets`.
4. Editor tạo draft được nhưng không tự ý xuất bản.
5. Tài khoản dịch vụ xuất bản chỉ được ghi đúng nơi cần.
6. Khi thêm file mới, **quyền kế thừa/umask/default ACL** vẫn đúng.

**Bài học:** quyền tài nguyên và quy trình nghiệp vụ phải đồng bộ. Nếu chỉ dựa vào một thư mục `777` rồi nói người dùng “hãy tự giác”, đó không phải enforcement.

## 28. Case study 2: API báo cáo đọc DB và xuất tệp

Giả sử một API có endpoint:

```text
GET /reports/{report_id}
POST /reports/{report_id}/export
```

Ứng dụng cần đọc dữ liệu theo quyền tenant, tạo file xuất tạm và trả liên kết tải.

### Sơ đồ các danh tính

```mermaid
flowchart LR
    C["Client: user-42"] --> H["HTTP API: OS identity report-api"]
    H --> A["AuthN/AuthZ middleware"]
    A --> D["DB connection: db_report_reader"]
    A --> W["Export worker: OS identity report-exporter"]
    W --> F["Export storage: write-limited"]
    D --> T["Report rows / tenant boundary"]
```

Mỗi mũi tên đi qua một **ranh giới tin cậy** có thể cần kiểm tra riêng.

### Những quyền phải tách

| Chủ thể | Quyền hợp lý | Không cần |
| --- | --- | --- |
| Client `user-42` | Đọc/xuất report thuộc phạm vi được cấp | Đọc report của tenant khác |
| API process | Nhận HTTP, đọc config, yêu cầu DB và worker | Root, viết thư mục hệ thống |
| DB principal | `SELECT` trên view/bảng cần thiết theo kiểm soát | `DROP`, sửa role, đọc bảng không liên quan |
| Export worker | Đọc dữ liệu được chuyển đã xác thực, ghi nơi xuất | Tùy ý truy cập home của người khác |
| Object storage token | Ghi/đọc đúng bucket/prefix hoặc object trong scope | Quản trị toàn bộ object storage |

### Kiểm soát quyền người dùng ứng dụng

Một câu SQL truy vấn theo `report_id`:

```sql
SELECT report_id, tenant_id, title
FROM reports
WHERE report_id = :report_id;
```

**Chưa đủ** để trả dữ liệu cho bất cứ user nào đã đăng nhập. Cần thêm điều kiện quyền, ví dụ theo tenant, hoặc một cơ chế **row-level security** được cấu hình và kiểm chứng đúng.

```sql
SELECT report_id, tenant_id, title
FROM reports
WHERE report_id = :report_id
  AND tenant_id = :authorized_tenant_id;
```

Đây là minh họa logic. `authorized_tenant_id` **phải đến từ ngữ cảnh danh tính đã xác thực và được cấp quyền**, không lấy tùy ý từ query string do client tự gửi. Query cần được tham số hóa và quy tắc cho người dùng thuộc nhiều tenant phải được thiết kế đúng.

### Tại sao phân quyền SQL và phân quyền ứng dụng cùng cần?

Nếu API kiểm tra tenant nhưng DB user có toàn quyền quản trị, một lỗi khác trong ứng dụng có thể dẫn tới truy cập phạm vi lớn. Nếu DB chỉ đọc nhưng không hạn chế tenant, API thiếu kiểm tra lại có thể làm rò dữ liệu.

Nên có **nhiều lớp độc lập**:

1. Quyền OS chỉ cấp tài nguyên process cần.
2. Tài khoản DB chỉ có quyền bảng/thao tác tối thiểu.
3. Chính sách tenant/row-level phù hợp.
4. Kiểm tra quyền tại endpoint và worker.
5. Token lưu trữ giới hạn prefix/đối tượng.

### Hạn chế file xuất và dữ liệu tạm

Một bản xuất có thể chứa dữ liệu nhạy cảm. Cần:

- Dùng thư mục/bucket có quyền hạn chế, không phải thư mục web công khai mặc định.
- Liên kết tải có phạm vi và hạn sử dụng theo rủi ro.
- Chính sách xóa file tạm hoặc dữ liệu hết hạn.
- Giới hạn dung lượng xuất và tài nguyên CPU/RAM.
- Không ghi toàn bộ báo cáo vào log debug.

### Kiểm thử thất bại phải có

Ngoài test người dùng hợp lệ nhận kết quả, cần kiểm tra:

- Người dùng tenant A không xuất được report tenant B.
- Token hết hạn hoặc role bị thu hồi không còn được truy cập.
- Worker không thể mở file ngoài output scope.
- DB principal không thể chạy thao tác quản trị.
- Đường xuất quá lớn bị từ chối hoặc giới hạn có kiểm soát.
- Khi request lỗi giữa chừng, file tạm và token không tồn tại vô hạn.

**Bài học:** một ứng dụng có thể có nhiều principal ở các tầng OS, DB, object storage và người dùng cuối. Least privilege cần được áp dụng **cho từng principal**, không chỉ cho một tài khoản Linux.

## 29. Case study 3: tác vụ backup cần đọc nhiều dữ liệu nhưng không được phá nguồn

Một công việc sao lưu phải **đọc** nhiều tệp trên máy chủ và **ghi** các bản sao vào nơi lưu trữ backup. Vì phạm vi đọc lớn, đây là một chủ thể nhạy cảm.

### Mục tiêu

- Đọc được chính xác các nguồn đã phê duyệt.
- Không sửa/xóa nguồn trong hoạt động backup thông thường.
- Ghi bản backup tới nơi đích.
- Không thể tùy ý xóa toàn bộ lịch sử backup.
- Bảo vệ secret và key mã hóa.

### Phân tách principal và quyền

| Thành phần | Quyền cần | Cần tránh |
| --- | --- | --- |
| Backup reader | Đọc nguồn trong scope | Ghi/sửa/xóa dữ liệu nguồn |
| Backup writer | Ghi bản backup vào đích cụ thể | Quản lý/xóa mọi backup lịch sử |
| Restore operator | Khôi phục theo quy trình phê duyệt | Quyền thường trực trên mọi production |
| Audit service | Xem sự kiện và trạng thái backup | Đọc nội dung bí mật không cần thiết |

Một triển khai có thể dùng **quyền đọc chuyên biệt**, snapshot của nguồn hoặc API backup của ứng dụng/database, thay vì chạy mọi công việc dưới root toàn máy. Tuy nhiên, nhiều tài nguyên hệ thống có thể đòi quyền cao để đọc nhất quán; khi đó cần **broker/hạn mức phạm vi và khoảng thời gian đặc quyền**.

### Đọc tất cả tệp không đủ để có backup nhất quán

Nếu ứng dụng đang cập nhật cơ sở dữ liệu trong lúc backup reader copy từng file, bản backup có thể chứa các file từ **những thời điểm khác nhau**, không phù hợp khi khôi phục.

Do đó cần:

- Snapshot hay giao thức backup nhất quán của filesystem/database.
- Quy tắc về transaction log/WAL nếu backup DB.
- Kiểm tra **restore test** và độ bền.
- Quản lý quyền với bản backup vì nó có thể chứa lượng dữ liệu rất nhạy cảm.

### Rủi ro khi dùng cùng credential cho đọc và xóa lịch sử

Một tài khoản có thể đọc nguồn, ghi bản mới và xóa mọi bản backup. Nếu bị chiếm quyền, toàn bộ chiến lược khôi phục có thể thất bại.

Hợp lý hơn là tách quyền **tạo bản mới** khỏi quyền **xóa vĩnh viễn**, xem xét lưu trữ immutable/WORM hoặc retention policy phù hợp và yêu cầu phê duyệt cho thao tác hủy.

**Bài học:** đặc quyền tối thiểu không chỉ là “đọc/ghi file”, mà còn là **bảo vệ khả năng phục hồi của cả hệ thống**.

## 30. Những nhầm lẫn thường gặp

### “Đã đăng nhập hợp lệ nghĩa là được xem mọi dữ liệu”

Sai. **Authentication** xác nhận danh tính; **authorization** xác nhận quyền với từng thao tác và tài nguyên. API đã xác thực user vẫn phải kiểm tra đơn hàng hoặc bản ghi thuộc đúng phạm vi.

### “Mode `644` có nghĩa mọi người đều được ghi”

Sai. `644` tương ứng owner `rw-`, group `r--`, others `r--`. Theo mode bits thông thường, chỉ owner có bit ghi.

### “Quyền `x` trên thư mục nghĩa là thực thi một chương trình trong thư mục”

Không phải ý nghĩa chính của `x` trên directory. Nó cho phép **search/traverse entry** theo các quyền liên quan. Muốn thực thi một file bên trong còn phụ thuộc quyền file và các chính sách khác.

### “Có quyền đọc file đích là mở được dù không có quyền trên thư mục cha”

Sai trong mô hình Unix thường gặp. Cần traverse các directory tổ tiên phù hợp. Một quyền trên inode đích chưa chắc vượt được ranh giới đường dẫn.

### “File chỉ đọc thì chắc chắn không thể bị xóa”

Sai. Quyền xóa tên file thường chủ yếu được quyết định ở **thư mục cha**, cùng sticky bit và policy khác.

### “`chmod 777` là cách sửa permission an toàn”

Không. Nó mở rộng quyền cho owner/group/others trên đối tượng theo mode bits, có thể khiến nhiều chủ thể không cần thiết có quyền đọc/ghi/xóa entry. Cần tìm đúng tài khoản, nhóm và thao tác cần thiết.

### “Umask cấp thêm quyền cho file mới”

Không. Umask thường **loại bớt** bit khỏi mode được yêu cầu. Umask `000` không tự thêm quyền execute nếu ứng dụng tạo file mode `0666`.

### “ACL chỉ có phép cộng quyền; một entry cho phép luôn đủ”

Không. ACL mask, các entry khác và chính sách OS/filesystem có thể giới hạn quyền hiệu lực. Trên Windows, thứ tự và loại ACE cùng token và integrity policy cũng quan trọng.

### “Root luôn bỏ qua tất cả bảo vệ”

Không theo nghĩa tuyệt đối trên mọi hệ. MAC, namespace, capabilities, kernel lockdown, mount policy và cấu hình khác có thể giới hạn. Nhưng đặc quyền cao vẫn tăng rủi ro đáng kể.

### “UID 0 trong container = quản trị host vô hạn”

Không mặc định. User namespace, capability và sandbox có thể hạn chế. Tuy nhiên, container cấu hình quá đặc quyền vẫn có thể tác động mạnh tới host; không nên coi root trong container tự an toàn.

### “Có quyền quản trị tài khoản là mọi process đều nâng quyền”

Không. Process được kiểm soát bởi **token/credential thực tế**, chẳng hạn UAC trên Windows hoặc IDs/capabilities trên Linux.

### “Setuid là cách đơn giản nhất để chương trình hết lỗi quyền”

Không. Nó có thể mở rộng hậu quả khi input không đáng tin bị khai thác. Cần xác định quyền tài nguyên tối thiểu trước, ưu tiên broker/ACL/capability phù hợp nếu cần.

### “Linux capabilities nào cũng nhỏ và vô hại”

Không. Một số capability có phạm vi rất rộng. Phải xét toàn bộ effective privileges, namespace và cơ chế bảo vệ liên quan.

### “Chỉ cần DAC cho phép thì chắc chắn truy cập được”

Không. MAC, sandbox, filesystem options và policy bổ sung có thể từ chối.

### “Sandbox bảo vệ ứng dụng khỏi mọi lỗi phân quyền”

Không. Sandbox giới hạn process trong một phạm vi OS, còn logic **ai được xem bản ghi nào** phải được kiểm tra ở tầng ứng dụng/DB.

### “Ẩn nút trên giao diện là đã phân quyền”

Không. Người dùng có thể gọi endpoint trực tiếp hoặc dùng client khác. Kiểm tra quyền phải xảy ra ở **điểm thực thi thao tác**.

### “Một user có role viewer nghĩa là xem được mọi tenant”

Không. Nếu dữ liệu chia theo tổ chức/tenant, policy còn cần kiểm tra quan hệ user–object, không chỉ role.

### “Sudo là quyền nhỏ miễn là chỉ cho chạy một chương trình”

Không tự động. Chương trình được cho phép có thể thực hiện nhiều thao tác, nạp plugin hoặc chạy lệnh khác; cần xét **khả năng thực sự mà quyền ấy trao**.

### “Đổi permission của file sẽ thu hồi ngay mọi descriptor đã mở”

Không thể khẳng định tổng quát. Một descriptor đã mở có thể tiếp tục có quyền đọc/ghi theo trạng thái mở và chính sách OS. Thu hồi quyền tại tên đường dẫn và thu hồi **khả năng đang được nắm giữ** là hai vấn đề khác.

### “Kiểm tra đường dẫn an toàn rồi mới mở thì không thể có race”

Sai nếu tài nguyên/đường dẫn có thể bị thay giữa hai bước. Đó là TOCTOU; cần API và mô hình đồng bộ phù hợp.

### “Service chỉ chạy dưới tài khoản thường thì không thể làm lộ dữ liệu”

Không. Service có thể có quyền DB, token cloud hoặc kết nối tới API đọc dữ liệu nhạy cảm. **Quyền OS thấp không tự giới hạn mọi quyền bên ngoài OS**.

### “Token có thời hạn ngắn nên scope không cần giới hạn”

Không. Trong thời gian còn hiệu lực, token rộng vẫn có thể gây tác động lớn. Nên giới hạn **scope, tài nguyên, thao tác và thời hạn**.

### “Có bản backup là không cần tách quyền xóa”

Không. Nếu cùng tài khoản tạo backup cũng có quyền xóa mọi bản, việc bị chiếm quyền có thể khiến mất khả năng khôi phục.

### “Log càng nhiều dữ liệu bí mật càng tốt cho điều tra”

Không. Log có thể trở thành nguồn rò rỉ credential hoặc dữ liệu cá nhân; cần ghi những sự kiện đủ phân tích, bảo vệ log và tránh nội dung không cần thiết.

### “PoLP nghĩa là ứng dụng lúc nào cũng phải bị từ chối”

Không. Mục tiêu là **cấp đúng quyền cần thiết**, đủ để hoạt động, không phải giảm quyền đến mức chương trình không thể làm nhiệm vụ.

## 31. Quy trình thiết kế quyền truy cập theo đặc quyền tối thiểu

Một quy trình thực dụng khi bắt đầu dự án hoặc rà soát hệ thống:

```mermaid
flowchart TD
    A["Xác định công việc, dữ liệu, chủ thể"] --> B["Liệt kê thao tác và tài nguyên cần"]
    B --> C["Phân tách người dùng, service, DB, cloud principal"]
    C --> D["Chọn quyền nhỏ nhất cho từng principal"]
    D --> E["Bật enforcement: OS/ACL/MAC/API/DB"]
    E --> F["Thử thao tác được phép và bị từ chối"]
    F --> G{"Nhiệm vụ chạy đúng và không cấp quá rộng?"}
    G -- "Chưa" --> D
    G -- "Đạt" --> H["Audit, rà soát, hết hạn/thu hồi"]
    H --> I["Theo dõi thay đổi và kiểm tra lại"]
```

### Bước 1 — Liệt kê tài nguyên và đường đi

Không chỉ liệt kê file đích mà phải xét:

- Những directory cần traverse.
- Những tệp/registry key cần đọc hoặc ghi.
- Những socket/endpoint mạng cần kết nối.
- Những bảng và câu lệnh SQL cần thực hiện.
- Các secret và dịch vụ cấp token.
- Những tài nguyên được nhận từ process khác qua handle/IPC.

### Bước 2 — Định nghĩa từng principal

Phân biệt:

- Người dùng cuối.
- Tài khoản hệ điều hành chạy API.
- Worker thực thi tác vụ nặng/không tin cậy.
- Tài khoản database.
- Token/object-storage principal.
- Tác vụ triển khai và backup.

Nếu mọi thứ dùng một principal có quyền quá rộng, ranh giới ứng dụng có thể vô tình phình lớn.

### Bước 3 — Viết bảng allow/deny mong muốn

Ví dụ:

| Principal | Resource | Action | Policy |
| --- | --- | --- | --- |
| `report-api` | `config.yaml` | Read | Allow |
| `report-api` | `config.yaml` | Write | Deny |
| `report-api` | `output/` | Create file | Allow |
| `report-api` | `/etc/shadow` | Read | Deny |
| `db_report_reader` | `reports` | SELECT | Allow theo scope |
| `db_report_reader` | `reports` | DROP | Deny |
| `report-exporter` | `export-bucket/prefix` | Put object | Allow |
| `report-exporter` | `all-buckets` | Admin | Deny |

Chính sách này là **mục tiêu thiết kế**. Cần đối chiếu với quyền hiệu lực thực tế và những cơ chế khác; ghi “Deny” trong bảng tài liệu chưa tự làm OS từ chối.

### Bước 4 — Định nghĩa điều gì xảy ra khi bị từ chối

Khi không có quyền:

- Ứng dụng phải **trả lỗi phù hợp**, không âm thầm chuyển sang tài khoản admin.
- Log sự kiện theo mức cần thiết, không lộ secret.
- Nếu thao tác có nhiều bước, không để lại trạng thái nửa chừng ngoài hợp đồng.
- Cung cấp quy trình yêu cầu quyền bổ sung có **phê duyệt và thời hạn**, khi thực sự cần.

### Bước 5 — Kiểm thử hai phía: allow và deny

Chỉ test chức năng thành công không đủ để xác nhận PoLP. Cần test:

1. Thao tác được phép hoạt động đúng.
2. Thao tác không cần thiết bị từ chối.
3. Quyền không tăng ngầm khi service khởi động lại.
4. File mới sinh ra có quyền đúng.
5. Đổi nhóm/role/token khiến quyền hiệu lực thay đổi như mong đợi.
6. Lỗi và retry không “rơi về admin” hoặc mở khóa rộng.

### Bước 6 — Vận hành, đo và sửa đúng nút thắt

Một chính sách quá chặt có thể làm chương trình thất bại. Khi gặp `PermissionError`, cần xem **đúng hành động và resource nào bị chặn**, không reflex đổi `chmod 777` hoặc chạy root.

Quyền kiểm soát truy cập thường có chi phí tra cứu ACL/policy và audit. Thường những chi phí đó là hợp lý cho bảo vệ hệ thống, nhưng nếu policy quá phức tạp hoặc gọi dịch vụ ủy quyền ngoài quá nhiều lần, cần đo **latency và cache chính sách** mà không phá tính đúng về thu hồi quyền.

## 32. Bài tập thực hành

Hãy làm bài trước khi xem đáp án. Với mỗi trường hợp, chỉ rõ **chủ thể**, **tài nguyên**, **thao tác**, **lớp enforcement** và những giả định cần thiết. Các câu về mode bits theo mô hình Unix thông thường, bỏ qua ACL/MAC bổ sung trừ khi đề nói rõ.

**Bài 1 — Nhận diện các lớp.** Một user đăng nhập thành công rồi thử xem tệp thuộc người khác và nhận `Permission denied`. Phần nào là authentication, phần nào là authorization? Tên tài khoản có phải là credential?

**Bài 2 — Access-control matrix.** Có hai principal `writer` và `reader`, hai tài nguyên `draft` và `published`. `writer` được sửa draft và đọc published; `reader` chỉ được đọc published. Hãy viết bảng quyền đọc/ghi cho bốn tổ hợp.

**Bài 3 — Process identity.** Cùng executable `reporter` chạy dưới UID của service và UID của người dùng tương tác, nhưng chỉ service có quyền đọc config. Vì sao cùng mã máy vẫn có kết quả khác nhau?

**Bài 4 — Mode `640`.** Tệp `report.txt` có mode `640`, owner `lan`, group `analysts`. `lan`, thành viên nhóm `analysts` không phải `lan` và một tài khoản không thuộc nhóm có quyền gì?

**Bài 5 — Mode `750`.** Thư mục dự án có mode `750`. Owner, group và others có quyền search/traverse không? Nhóm có thể tạo file trong directory đó theo mode bits không?

**Bài 6 — Xóa file chỉ đọc.** Một file có mode `444` nằm trong directory mà một user có quyền `wx`. User ấy có thể xóa tên file mặc dù không thể ghi nội dung file không? Nêu các điều kiện bổ sung có thể thay đổi kết quả.

**Bài 7 — Không có `x` trên directory.** Tài khoản có quyền đọc một file ở đường dẫn `/a/b/file.txt` nhưng không có quyền traverse `/a`. Có thể mở file theo đường dẫn đó trong mô hình thông thường không?

**Bài 8 — Chuyển mode bát phân.** Phân tích `chmod 754 file` thành quyền `rwx` của owner/group/others.

**Bài 9 — Umask `027`.** Nếu chương trình tạo file mode yêu cầu `0666` và directory mode `0777`, với umask `0027` thì quyền cơ bản sau khi tạo lần lượt là gì?

**Bài 10 — Umask không thêm quyền.** Nếu chương trình yêu cầu mode `0600` với umask `0000`, file mới có tự trở thành `0666` không? Vì sao?

**Bài 11 — ACL mask.** Một POSIX ACL có entry `user:minh:rwx` nhưng mask chỉ `r--`. Có thể kết luận `minh` được ghi/thực thi không? Vì sao cần xem quyền hiệu lực?

**Bài 12 — Windows.** Một tài khoản thuộc nhóm Administrators trên Windows. Có phải mọi process của tài khoản luôn chạy với token quyền quản trị đầy đủ? Vai trò UAC là gì?

**Bài 13 — Root và MAC.** File mode bits cho phép owner đọc; process chạy UID 0 nhưng profile MAC chặn đọc. Có thể kết luận root chắc chắn đọc được file không?

**Bài 14 — Capabilities.** Một service chỉ cần dùng một khả năng networking đặc biệt. Vì sao cấp `CAP_SYS_ADMIN` hay root toàn máy có thể rộng hơn yêu cầu? Tư duy thay thế nào đáng cân nhắc?

**Bài 15 — Setgid directory.** Nhóm cộng tác muốn các file mới trong directory thường mang group dự án. Setgid trên directory có thể hỗ trợ gì, và vì sao vẫn phải kiểm tra mode/umask/ACL?

**Bài 16 — Least privilege theo thời gian.** Một nhân viên cần quản trị deployment trong 30 phút. So sánh cấp quyền admin thường trực với quyền có phạm vi, thời hạn và quy trình phê duyệt.

**Bài 17 — RBAC và ABAC.** Role `viewer` được phép đọc report, nhưng chỉ report cùng `tenant_id`. Viết một biểu thức logic kết hợp hai điều kiện. Điều gì sai nếu chỉ kiểm tra role?

**Bài 18 — Tách nhiệm vụ.** Một quy trình thanh toán giá trị lớn cho phép cùng một người tạo, sửa và phê duyệt giao dịch. Vì sao có thể nên tách những thao tác đó?

**Bài 19 — File descriptor.** Một process đã mở thành công file bí mật, sau đó thay mode khiến người khác không thể mở mới. Có thể khẳng định descriptor đã mở tự động mất mọi khả năng đọc không? Tại sao?

**Bài 20 — Descriptor inheritance.** Một process có socket quản trị đang mở rồi tạo child process không đáng tin. Rủi ro gì nếu handle được kế thừa không kiểm soát? Nêu biện pháp theo hợp đồng.

**Bài 21 — Confused deputy.** Một API chạy bằng tài khoản có thể đọc mọi báo cáo, nhưng endpoint tải file chỉ kiểm tra “người dùng đã đăng nhập”. Lỗi xảy ra ở tầng nào? Cần bổ sung kiểm tra gì?

**Bài 22 — TOCTOU.** Vì sao đoạn `if os.access(path, os.R_OK): open(path)` không tự chứng minh an toàn khi đường dẫn có thể bị thay trong lúc chạy? Hướng khắc phục là gì?

**Bài 23 — Service account.** Một dịch vụ đọc `config.yaml`, ghi vào `output/` và truy vấn DB chỉ đọc. Hãy nêu ít nhất năm quyền **không cần** cấp cho service.

**Bài 24 — Container.** Một process nhìn thấy UID 0 trong container có user namespace. Có đồng nghĩa nó là root không giới hạn trên host không? Vì sao cần kiểm tra capabilities và mount?

**Bài 25 — Sandbox và ứng dụng.** Một service đã bị sandbox không thể đọc file hệ thống nhạy cảm. Nhưng endpoint có thể trả đơn hàng tenant B cho user tenant A. Sandbox có tự ngăn lỗi này không?

**Bài 26 — DB principal.** API chỉ đọc dữ liệu nhưng dùng tài khoản DB được phép `DROP TABLE`. Vì sao đây là vi phạm PoLP dù endpoint được kiểm tra quyền ứng dụng?

**Bài 27 — Secret và token.** So sánh token chỉ đọc một bucket có hạn với token toàn quyền cloud không hết hạn cho một công việc chỉ tải báo cáo. Cần xem xét những chiều quyền nào?

**Bài 28 — Backup.** Tài khoản backup được phép đọc mọi nguồn, ghi và xóa toàn bộ lịch sử backup. Rủi ro là gì? Đề xuất cách tách quyền.

**Bài 29 — Audit.** Nêu các sự kiện quyền cần ghi nhận và vì sao không được ghi nguyên mật khẩu/access token vào log. Audit có tự chặn thao tác sai không?

**Bài 30 — Suy luận đầy đủ.** Một file config mode `600` nhưng process service vẫn nhận `PermissionError`. Liệt kê ít nhất sáu nguyên nhân hoặc điểm kiểm tra có thể liên quan, không đề xuất `chmod 777` ngay lập tức.

**Bài 31 — Test allow/deny.** Thiết kế ít nhất sáu ca kiểm thử cho dịch vụ `report-api` với quyền đọc config, đọc nguồn, tạo output và DB `SELECT`. Cần bao phủ cả kết quả thành công và kết quả bị từ chối.

**Bài 32 — Role bị thu hồi.** User đang giữ một session đã xác thực, sau đó role editor bị thu hồi. Vì sao chỉ xác thực session khi đăng nhập không đủ để bảo đảm user không tiếp tục sửa? Cần xử lý việc thu hồi quyền thế nào?

**Bài 33 — Privilege creep.** Một nhân viên chuyển qua ba nhóm công việc và mỗi lần chỉ được thêm nhóm mới, không xóa nhóm cũ. Rủi ro và quy trình sửa là gì?

**Bài 34 — Tài nguyên dùng chung.** Một directory group-writable có nhiều editor, mỗi người tạo file riêng. Vì sao người dùng có thể xóa entry của nhau và sticky bit chỉ giải quyết một phần vấn đề?

**Bài 35 — Mô hình hệ thống.** Một ứng dụng nhận ảnh từ Internet, xử lý ảnh trong worker, ghi vào object storage và ghi metadata DB. Vẽ các principal và liệt kê quyền tối thiểu theo từng thành phần. Nêu ít nhất hai rủi ro vẫn cần kiểm soát ở mức nghiệp vụ hoặc đồng thời.

## 33. Đáp án và giải thích

### Bài 1 — Xác thực và phân quyền

Đăng nhập thành công là bước **authentication**. Yêu cầu đọc file của người khác là một thao tác cần **authorization**; kết quả từ chối có thể do thiếu quyền filesystem hoặc chính sách khác. **Tên tài khoản** là một định danh, không tự là bằng chứng xác thực; mật khẩu, khóa hoặc cơ chế xác thực mới là phần dùng để chứng minh theo giao thức.

### Bài 2 — Ma trận quyền

| Principal | `draft` | `published` |
| --- | --- | --- |
| `writer` | Đọc/ghi nếu cần chỉnh sửa | Đọc, không ghi |
| `reader` | Không đọc/ghi | Đọc, không ghi |

Đề chỉ nói `writer` được “sửa draft” nên để viết đầy đủ bảng, ta giả định sửa có kèm đọc; với một mô hình quyền cụ thể, cần ghi rõ thao tác ấy có yêu cầu đọc hay không. **Không cấp thêm quyền** chỉ vì tên vai trò.

### Bài 3 — Danh tính process

Kernel đánh giá nhiều thao tác theo **credential/security context của process**, bao gồm IDs, nhóm, token, ACL, MAC và ràng buộc phù hợp. Cùng executable không đồng nghĩa cùng quyền hiệu lực. Service có thể mở được config còn process khác bị từ chối.

### Bài 4 — Mode 640

- Owner `lan`: `rw-` (đọc/ghi, không có bit execute).
- Thành viên `analysts` không phải owner: `r--` (đọc).
- Others: `---` (không quyền theo mode bits).

Lớp áp dụng thông thường không phải phép cộng bừa các bộ quyền: nếu là owner, quyền owner được xét theo quy tắc; ACL/phân quyền bổ sung có thể tác động.

### Bài 5 — Mode 750 của directory

- Owner: `rwx`, có thể đi qua, liệt kê và thay entry theo quyền directory.
- Group: `r-x`, có thể đi qua và liệt kê nhưng **không có bit ghi**, nên không thể tạo entry theo mode bits thông thường.
- Others: `---`, không có quyền traverse.

Quyền được thực thi còn phụ thuộc ACL/MAC và các điều kiện khác.

### Bài 6 — Xóa file chỉ đọc

Theo mô hình Unix thông thường, user có **write + execute** trên directory chứa entry có thể unlink entry dù file có mode chỉ đọc, nếu không bị ràng buộc khác. Sticky bit, owner/privilege checks, ACL, immutable attribute, mount policy hoặc filesystem có thể làm kết quả khác.

### Bài 7 — Không traverse được directory cha

**Không** thể mở file bằng đường dẫn đó theo mô hình phân quyền filesystem thông thường vì bị chặn khi phân giải đường dẫn qua `/a`. Có quyền nội dung trên file đích không thay quyền search trên tổ tiên. Một descriptor đã được mở/chuyển giao trước đó là tình huống khác.

### Bài 8 — Mode 754

\[
754_8 \Rightarrow
u=rwx,\quad g=r-x,\quad o=r--.
\]

Chữ số 7 = 4+2+1; 5 = 4+1; 4 = đọc.

### Bài 9 — Umask 027

- File yêu cầu `0666` → `0640`.
- Directory yêu cầu `0777` → `0750`.

Đây là tính toán mode bits theo giả định thông thường; default ACL hoặc policy có thể tác động.

### Bài 10 — Umask 000

**Không.** Umask không tự thêm bit không được yêu cầu. `0600 & ~0000 = 0600` theo mô hình phép bit.

### Bài 11 — ACL mask

Không thể kết luận `minh` có quyền ghi/thực thi. Nếu mask chỉ `r--` và entry chịu mask theo POSIX ACL thông thường, quyền **hiệu lực** của entry `rwx` bị giới hạn xuống mức đọc. Cần xem mask và các entry liên quan trong ACL.

### Bài 12 — Windows/UAC

**Không.** Trong những cấu hình UAC phù hợp, process thường ngày có thể dùng token bị lọc; thao tác cần đặc quyền cao phải đi qua cơ chế nâng quyền để có token phù hợp. Quyền thực tế còn phụ thuộc DACL, nhóm, integrity level và policy của đối tượng.

### Bài 13 — Root và MAC

Không. MAC có thể từ chối quyền đọc theo chính sách dù DAC/mode bits cho phép hoặc process có UID 0. Kết quả phụ thuộc trạng thái hệ thống, namespace, capability, MAC profile và những ràng buộc liên quan.

### Bài 14 — Capability

`CAP_SYS_ADMIN` có phạm vi quyền rộng, còn root toàn máy có thể có nhiều quyền khác; cả hai có thể vượt xa nhu cầu networking cụ thể. Nên tìm đúng capability liên quan, hoặc dùng **reverse proxy/socket activation/port không đặc quyền** nếu đáp ứng được nghiệp vụ và mô hình triển khai.

### Bài 15 — Setgid directory

Setgid trên directory có thể khiến entry mới kế thừa **group owner của directory**, giúp nhóm dự án nhất quán. Nó không tự thêm bit `w` cho group: cần kiểm tra mode được ứng dụng yêu cầu, umask, default ACL và policy filesystem.

### Bài 16 — Quyền theo thời gian

Quyền admin thường trực tạo cửa sổ rủi ro kéo dài và khó xác minh lý do. Quyền **JIT/JEA** có thời hạn 30 phút, phạm vi tác vụ xác định, xác thực/phê duyệt và audit có thể giảm thời gian sử dụng và phạm vi sai sót. Tuy nhiên vẫn phải thiết kế đường xử lý sự cố khi quyền hết hạn giữa tác vụ, và bảo đảm không có quyền gián tiếp tồn tại lâu hơn dự kiến.

### Bài 17 — RBAC kết hợp ABAC

Một điều kiện:

\[
\operatorname{Allow}(u,r)
=\operatorname{HasRole}(u,\text{viewer})
\land \bigl(u.\mathrm{tenantId}=r.\mathrm{tenantId}\bigr).
\]

Nếu chỉ kiểm tra role, mọi viewer có thể bị cấp quyền đọc report tenant khác. Tenant ID phải được xác định từ nguồn danh tính đáng tin, không phải tham số mà người gọi tùy ý sửa.

### Bài 18 — Tách nhiệm vụ

Một người vừa tạo, vừa thay đổi, vừa phê duyệt thanh toán lớn có thể gây sai sót hoặc lạm dụng mà không có kiểm soát độc lập. **Separation of duties** yêu cầu những thao tác quan trọng do vai trò khác nhau phê duyệt hoặc dùng quy trình kiểm soát hai người. Đây là giới hạn quyền theo **quy trình**, không chỉ filesystem.

### Bài 19 — Descriptor mở trước

Không. Một **descriptor đã mở** có thể vẫn tham chiếu tới tài nguyên và cho phép một số thao tác theo quyền/mode lúc mở, trong khi các lần mở mới có thể bị chặn. Việc thu hồi không chỉ là sửa mode của tên file; cần hiểu những descriptor đã cấp và các kiểm tra đặc biệt của OS/MAC.

### Bài 20 — Rò rỉ quyền qua descriptor

Child process có thể thừa hưởng handle/socket quản trị rồi thực hiện thao tác vượt nhu cầu của mình. Cần đóng những handle không cần trước khi spawn, dùng cơ chế **close-on-exec/handle inheritance** thích hợp, chỉ truyền đúng tài nguyên đã kiểm tra và hạn chế quyền của child.

### Bài 21 — Confused deputy

OS cho API process đọc các file theo quyền của process, nhưng ứng dụng lại **thiếu authorization theo chủ thể yêu cầu và đối tượng báo cáo**. Cần xác minh caller được đọc `report_id`, ánh xạ ID sang tài nguyên hợp lệ và giới hạn broker/scope của service. Chỉ kiểm tra “đã đăng nhập” là không đủ.

### Bài 22 — TOCTOU

Giữa `os.access` và `open`, đường dẫn hoặc quyền hiệu lực có thể đổi; kết quả kiểm tra cũ không còn phản ánh thao tác mới. Nên thực hiện thao tác và xử lý lỗi thay vì dựa vào phép kiểm tra riêng; với đường dẫn không tin cậy, cần API mở/ràng buộc resolution phù hợp và hạn chế quyền sửa directory.

### Bài 23 — Những quyền không cần

Một số ví dụ:

1. UID 0/root hoặc toàn quyền quản trị.
2. Quyền ghi/sửa file `config.yaml` nếu chỉ cần đọc.
3. Quyền ghi/xóa toàn bộ thư mục báo cáo nguồn.
4. Quyền đọc home directory của người dùng khác.
5. Quyền `DROP TABLE`, `CREATE USER` hoặc quyền DBA.
6. Quyền sửa thiết bị, kernel module hoặc policy firewall.
7. Quyền truy cập mọi secret/cloud account không liên quan.

Đồng thời vẫn phải cấp đúng quyền traverse các directory và tạo file trong `output`.

### Bài 24 — Root trong user namespace

Không mặc định. UID 0 bên trong user namespace có thể ánh xạ tới danh tính khác bên ngoài và bị hạn chế bởi các bộ quyền/capability trong namespace. Cần kiểm tra **effective capabilities, mount/host device exposure, syscall limits, security profile và user namespace mapping**.

### Bài 25 — Sandbox không thay ứng dụng

Không. Sandbox ngăn một lớp truy cập tài nguyên OS. Nếu API có quyền DB đọc cả tenant A và B nhưng không kiểm tra user–order relationship, nó vẫn có thể tiết lộ đơn hàng của tenant B cho A. Cần **authorization đối tượng/tài nguyên ở tầng ứng dụng hoặc database**, không chỉ filesystem sandbox.

### Bài 26 — DB account quá rộng

`DROP TABLE` là quyền không cần cho một API chỉ đọc. Nếu ứng dụng có lỗi injection hoặc thành phần bị chiếm quyền, tài khoản DB quá rộng có thể gây hậu quả lớn hơn. Nên dùng DB principal chỉ có **SELECT trên view/bảng cần**, ràng buộc tenant và chính sách truy cập phù hợp.

### Bài 27 — Token scope và thời hạn

Token chỉ đọc một bucket hoặc prefix đã đủ công việc có phạm vi **tài nguyên và thao tác** hẹp hơn. Token cloud toàn quyền không hết hạn tạo nguy cơ ở cả **quyền, phạm vi và thời gian**. Cần quản lý người sở hữu, secret storage, rotation, thu hồi và logs.

### Bài 28 — Quyền của backup

Một tài khoản có thể **phá hủy cả nguồn và lịch sử backup** nếu có quyền quá rộng hoặc bị khai thác. Nên tách backup reader khỏi backup writer, hạn chế xóa lịch sử, dùng retention/immutable backup khi phù hợp và yêu cầu quy trình quản trị riêng cho phục hồi hoặc xóa vĩnh viễn.

### Bài 29 — Audit

Ghi nhận thay role, ACL, hành vi nâng quyền, truy cập dữ liệu nhạy cảm và các truy cập bị từ chối quan trọng. Không ghi nguyên mật khẩu/token vì log có thể bị lộ hoặc sao chép tới nhiều hệ thống. **Audit chủ yếu hỗ trợ phát hiện/điều tra**, không tự chặn thao tác sai nếu thiếu enforcement.

### Bài 30 — Vì sao mode 600 vẫn có thể bị từ chối?

Ít nhất những giả thuyết/điểm kiểm tra:

1. Process **không chạy dưới owner UID** của file.
2. Process có credential khác dự kiến do service manager, container hoặc cách nâng quyền.
3. Thiếu **traverse** trên một thư mục tổ tiên.
4. File hoặc đường dẫn không tồn tại, bị thay hoặc khác vùng mount mà process thấy.
5. MAC profile như SELinux/AppArmor từ chối truy cập.
6. Sandbox/mount policy cấm đọc đường dẫn.
7. OS/user namespace/mapping ảnh hưởng credential và ownership.
8. File ở filesystem có chính sách hoặc quyền đặc biệt.
9. Mode chỉ đúng cho một file cùng tên ở nơi khác, không phải đối tượng đang được mở.

**Cách xử lý:** quan sát log lỗi và danh tính process, xác định đường dẫn thực, xem cả quyền thư mục cha và policy nhiều lớp. Không reflex mở rộng sang `chmod 777`.

### Bài 31 — Allow/deny tests cho report-api

Một bộ test có thể gồm:

1. Service đọc đúng `config.yaml` thành công.
2. Service **không được sửa** config.
3. Service đọc báo cáo được cấp quyền thành công.
4. Service không xóa hoặc ghi đè báo cáo nguồn.
5. Service tạo file trong `output/` thành công.
6. Service không tạo file ngoài `output/`.
7. DB principal chạy câu `SELECT` hợp lệ.
8. DB principal không thể chạy `DROP` hoặc sửa role.
9. File output mới có quyền mặc định phù hợp.
10. Restart service không làm quyền rộng hơn hoặc mất những hạn chế sandbox.

Các test phải được chạy bằng **danh tính thực tế của service trong môi trường thử nghiệm an toàn** nếu muốn kiểm chứng enforcement, không chỉ bằng tài khoản người quản trị.

### Bài 32 — Thu hồi role khi session còn sống

Session có thể tiếp tục xác thực danh tính cũ, nhưng **quyền editor đã thay đổi**. Nếu ứng dụng cache role mãi cho tới logout, user có thể tiếp tục sửa dù đã bị thu hồi. Cần một chính sách về cập nhật quyền hiệu lực: kiểm tra authorization ở mỗi thao tác nhạy cảm, dùng phiên bản quyền/token có hạn phù hợp hoặc cơ chế thu hồi và invalidation được thiết kế rõ.

### Bài 33 — Privilege creep

Tài khoản dần tích lũy quyền của các nhóm cũ, tăng hậu quả của lộ tài khoản và dễ tạo xung đột trách nhiệm. Cần **rà soát theo vai trò hiện hành, quy trình joiner–mover–leaver**, thu hồi nhóm không cần và giới hạn quyền tạm thời bằng hết hạn hoặc tái phê duyệt.

### Bài 34 — Thư mục group-writable

Quyền `w+x` trên directory có thể cho phép một thành viên xóa/đổi tên entry của người khác theo DAC thường. Sticky bit có thể hạn chế **unlink/rename của entry không thuộc người có quyền theo quy tắc**, nhưng không tự giới hạn **đọc/sửa nội dung file**, cấp quyền xuất bản hay giữ lịch sử. Có thể cần ACL, thư mục riêng hoặc workflow.

### Bài 35 — Các principal trong ứng dụng ảnh

Một phương án:

```text
Client user principal
     |
     v
HTTP API (OS user web-api, quyền thấp)
     |
     v
Parser/worker (sandbox, chỉ đọc vùng input + ghi vùng tạm)
     |
     +--> Storage broker (token PutObject cho prefix được phép)
     |
     +--> DB adapter (chỉ INSERT/SELECT metadata cần thiết)
```

**Quyền tối thiểu:**

- Client chỉ được gửi/xem ảnh thuộc phạm vi của mình.
- API không có quyền quản trị OS; chỉ nhận request và điều phối.
- Worker xử lý dữ liệu không tin cậy không có secret DB hoặc quyền ghi toàn filesystem.
- Storage token chỉ ghi object vào bucket/prefix phù hợp, không xóa mọi dữ liệu.
- DB principal không có quyền quản trị DB và được giới hạn bảng/tenant cần thiết.

**Rủi ro còn cần xử lý:**

1. File ảnh sai định dạng hoặc quá lớn gây cạn tài nguyên; cần validation, giới hạn CPU/RAM/kích thước và sandbox phù hợp.
2. Client giả mạo user/object ID để truy cập ảnh của người khác; cần kiểm tra quyền trên đối tượng.
3. Lỗi từng phần: object được ghi nhưng DB thất bại; cần quy trình bù, idempotency và dọn dẹp.
4. Hai worker cùng ghi một tên object gây ghi đè; cần định danh, version/conditional write hoặc cơ chế giao dịch phù hợp.

**Kết luận bài tập:** hệ thống đáng tin cậy không chỉ có một ACL đúng; nó cần **nhiều ranh giới danh tính, quyền OS/hạ tầng, kiểm tra quyền nghiệp vụ và cơ chế tính nhất quán** cùng phối hợp.

## 34. Checklist tổng kết: thiết kế và rà soát đặc quyền tối thiểu

Trước khi triển khai chương trình hoặc cấp quyền cho một người dùng, hãy lần lượt kiểm:

1. **Chủ thể thật là ai?** Người dùng cuối, tài khoản dịch vụ, OS process, DB principal hay token cloud?
2. **Credential hiệu lực có đúng không?** Có khác danh tính hiển thị hoặc tên tài khoản trong tài liệu?
3. **Tài nguyên thực tế cần dùng là gì?** File, directory, socket, database table, bucket, secret hoặc device?
4. **Thao tác tối thiểu là gì?** Read, write, execute, create, delete, change ownership hay admin?
5. **Những directory tổ tiên có traverse phù hợp chưa?** Có nhầm bit `x` directory với execute file?
6. **Mode bits và owner/group đã đúng chưa?** Đã xem `r/w/x` của từng lớp theo ngữ nghĩa file/directory?
7. **Có ACL/default ACL/umask tác động không?** File mới sinh ra có quyền như dự kiến không?
8. **Có MAC hoặc sandbox bổ sung không?** SELinux/AppArmor, seccomp, namespace, mount và policy khác có thể hạn chế?
9. **Quyền admin/root có thực sự cần không?** Có thể chuyển sang principal ít quyền hoặc thao tác nhỏ hơn?
10. **Có thể dùng capability/broker thay quyền toàn hệ thống không?** Broker có kiểm tra phạm vi yêu cầu không?
11. **Có file descriptor/handle đang được kế thừa không?** Quyền đã cấp có thể tồn tại ngoài lần kiểm tra đường dẫn?
12. **Có nguy cơ TOCTOU không?** Tên file, symlink, role hoặc trạng thái có thể đổi giữa check và use?
13. **User đã xác thực có được thao tác trên đúng đối tượng không?** Có kiểm tra tenant/owner và trạng thái tài nguyên?
14. **Vai trò và thuộc tính có đủ hẹp không?** RBAC có cần thêm điều kiện ABAC hoặc ràng buộc tenant?
15. **Có xung đột trách nhiệm không?** Người tạo và người phê duyệt thao tác nhạy cảm có cần tách?
16. **Quyền có thời hạn không?** Có quy trình cấp tạm, phê duyệt, hết hạn và thu hồi?
17. **Process nhận dữ liệu không tin cậy có quyền gì?** Nếu bị khai thác, blast radius đến đâu?
18. **Token DB/cloud có scope phù hợp không?** Quyền OS thấp không bù được một token hạ tầng toàn quyền.
19. **Ứng dụng có xử lý lỗi permission đúng không?** Không tự đổi sang tài khoản cao quyền hoặc mở mode quá rộng.
20. **Đã kiểm thử cả allow và deny chưa?** Thử bằng credential và môi trường chạy thật của principal được cấp.
21. **Có kiểm thử khi quyền bị thu hồi không?** Session, token và cache chính sách có cập nhật theo hợp đồng?
22. **Có kiểm thử khi khởi động lại không?** Service manager, container, mount và ACL có giữ cấu hình dự kiến?
23. **Có ghi nhận những hoạt động đáng audit không?** Không đưa secret hoặc dữ liệu không cần thiết vào log.
24. **Có bảo vệ đường khôi phục không?** Backup, quyền xóa, khóa mã hóa và restore đã được tách quyền?
25. **Có lịch rà soát quyền không?** Người chuyển vai trò, tài khoản không dùng và quyền tạm cần được xử lý.
26. **Có tài liệu về giả định và giới hạn không?** Quyền của các tầng OS, DB, API, network và cloud đã được mô tả?

### Bảng ghi nhớ các cơ chế

| Cơ chế | Điều nó giúp kiểm soát | Giới hạn cần nhớ |
| --- | --- | --- |
| UID/GID và process credential | Danh tính thực thi trong Unix-like | Không tự mô tả user ứng dụng/tenant |
| Unix mode bits | Quyền owner/group/others cho file/directory | Đơn giản; còn ACL/MAC và quyền đường dẫn |
| Umask | Giảm quyền mặc định của đối tượng mới | Không thêm quyền; phụ thuộc mode yêu cầu |
| POSIX ACL | Quyền chi tiết theo user/group | Mask và quyền hiệu lực cần được xét |
| Windows token/DACL | Kiểm tra truy cập theo SID, group và access rights | UAC, integrity, inheritance và policy ảnh hưởng |
| Linux capabilities | Phân rã một số quyền đặc biệt | Một số capability rất rộng; không thay MAC |
| SELinux/AppArmor/sandbox | Giới hạn process ngay cả khi DAC cho phép | Không thay kiểm tra quyền nghiệp vụ |
| Container isolation | Giới hạn góc nhìn/quyền/tài nguyên process | Thường chia sẻ kernel host; cấu hình có thể quá rộng |
| RBAC | Quyền gắn với vai trò | Có thể cần điều kiện đối tượng/tenant |
| ABAC | Quyền theo thuộc tính và ngữ cảnh | Chính sách phức tạp cần kiểm thử và dữ liệu đáng tin |
| JIT/JEA và SoD | Giảm quyền theo thời gian và quy trình | Cần quản lý phê duyệt, thu hồi và audit |
| Idempotency/transaction | Giữ tính nhất quán thao tác khi retry/concurrency | Không tự cấp hoặc kiểm tra quyền người dùng |

### Một bài kiểm tra suy nghĩ cuối cùng

Giả sử một ứng dụng đang gặp lỗi:

```text
PermissionError: cannot write /srv/app/output/report.csv
```

Thay vì lập tức chạy chương trình bằng root hoặc đặt `chmod 777`, hãy phân tích:

1. **Process đang chạy dưới danh tính nào?**
2. **Tài nguyên cần ghi là file hay thư mục cha?** Nếu file chưa tồn tại, cần quyền tạo entry ở đâu?
3. **Thư mục tổ tiên có cho traverse không?**
4. **Filesystem có ACL, ownership, mount read-only hoặc MAC policy nào khác không?**
5. **App có thật sự cần sửa tệp cũ, hay chỉ tạo bản mới ở một thư mục được cấp quyền?**
6. **Quyền nào là nhỏ nhất để sửa đúng lỗi và không mở đường tới tài nguyên khác?**

Đây là cách áp dụng nguyên tắc đặc quyền tối thiểu như **một phương pháp suy luận**, thay vì chỉ như một danh sách lệnh.

### Tóm tắt cuối bài

**Người dùng, nhóm, process và token** là những danh tính/credential mà hệ điều hành và các tầng dịch vụ sử dụng để nhận diện chủ thể. **Quyền truy cập** mô tả chủ thể nào được thực hiện thao tác gì trên tài nguyên nào; cơ chế kiểm soát có thể trải từ **mode bits, ACL, kernel, MAC và sandbox** tới **RBAC/ABAC, quyền database và token cloud**.

**Nguyên tắc đặc quyền tối thiểu** yêu cầu thu hẹp quyền theo **chủ thể, tài nguyên, thao tác và thời gian**, đồng thời kiểm tra tính đúng ở ranh giới thực sự thực thi hành vi. Đặc quyền tối thiểu không thể thay thế kiểm tra dữ liệu, đồng bộ hóa hay tính đúng nghiệp vụ; ngược lại, chúng phối hợp để một lỗi ở tầng này **không tự động mở quyền hoặc phá dữ liệu ở mọi tầng còn lại**. Khi có bảng quyền rõ ràng, kiểm thử cả allow/deny, cơ chế audit và quy trình thu hồi, hệ thống trở nên dễ bảo vệ, dễ vận hành và đáng tin cậy hơn.
