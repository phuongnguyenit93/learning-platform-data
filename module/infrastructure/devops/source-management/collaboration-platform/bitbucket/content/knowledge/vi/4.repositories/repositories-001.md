# Tạo repository công khai hoặc riêng tư trong Bitbucket Cloud

**Repository** (kho mã nguồn) là nơi Bitbucket Cloud lưu mã Git, lịch sử commit, branch, pull request và các cấu hình phục vụ cộng tác. Khi tạo repository, bạn phải chọn **workspace**, **project**, tên repository và đặc biệt là **mức hiển thị công khai (public) hoặc riêng tư (private)**. Quyết định này ảnh hưởng trực tiếp đến ai có thể xem, clone, fork và tham gia phát triển mã nguồn.

Bài học thuộc chủ đề **Kho mã** của mô-đun **COLLABORATION_BITBUCKET**. Bối cảnh là một nhóm dùng Bitbucket để quản lý repository Git, phân quyền, branch, pull request, code review, merge checks và sau đó có thể tích hợp Bitbucket Pipelines, webhook hoặc runner để phát hành phần mềm. Bài này tập trung vào **khởi tạo repository trong Bitbucket Cloud**, kết nối mã nguồn và kiểm tra quyền truy cập ban đầu.

> **Phạm vi:** Các bước mô tả giao diện Bitbucket **Cloud**, không áp dụng nguyên xi cho Bitbucket Data Center. Tên nút hoặc vị trí menu có thể thay đổi theo giao diện; hãy dựa trên nhãn chức năng tương ứng nếu bố cục khác.

## 1. Sau bài học bạn làm được gì?

- Chọn đúng **public** hoặc **private** theo nhu cầu chia sẻ và bảo mật.
- Tạo repository trong workspace và project phù hợp, đặt tên để dễ tìm và nhận diện.
- Biết khi nào nên khởi tạo kèm `README`, khi nào nên tạo repository rỗng để đưa Git local có sẵn lên.
- Clone repository mới hoặc kết nối một repository Git local với Bitbucket bằng `origin`.
- Kiểm tra lại URL clone, mức hiển thị và quyền **Read / Write / Admin**.
- Nhận biết các lỗi thường gặp khi thiếu quyền tạo repository, sai thông tin xác thực hoặc vô tình công khai mã nguồn.

## 2. Public và private khác nhau thế nào?

| Tiêu chí | Repository **private** | Repository **public** |
| --- | --- | --- |
| Ai có thể xem mã? | Người dùng/nhóm có quyền truy cập phù hợp. | Bất kỳ ai truy cập được repository công khai, kể cả người không đăng nhập. |
| Ai có thể clone? | Những người được cấp quyền đọc trở lên và xác thực phù hợp. | Mọi người có thể clone phần mã công khai. |
| Ai có thể push hoặc thay đổi nội dung? | Người có quyền ghi phù hợp, chịu thêm các giới hạn branch. | Vẫn phải được cấp quyền ghi phù hợp; **public không có nghĩa ai cũng được push**. |
| Fork | Có thể bị giới hạn bằng cài đặt cho repository riêng tư. | Người khác có thể fork repository công khai. |
| Mục đích phổ biến | Mã sản phẩm nội bộ, dự án khách hàng, cấu hình triển khai, mã chưa phát hành. | Thư viện mã nguồn mở, ví dụ học tập được phép chia sẻ, tài liệu kỹ thuật công khai. |
| Rủi ro đáng chú ý | Cấp quyền sai hoặc vô tình bật public làm lộ nội dung. | Tệp và lịch sử có thể đã được sao chép/fork, khó thu hồi dù sau đó đổi về private. |

**Nguyên tắc chọn:** Khi chưa được xác nhận rằng mã có thể công khai, hãy tạo repository ở chế độ **private**. Chỉ chọn public nếu nội dung, lịch sử Git, giấy phép sử dụng và chính sách tổ chức đều cho phép chia sẻ.

### Sự khác nhau giữa quyền riêng tư của workspace, project và repository

- **Workspace** là nơi quản lý nhóm người và các project/repository. Không nên suy ra repository là công khai hay riêng tư chỉ từ mức hiển thị của workspace.
- **Project** nhóm nhiều repository. Trong Bitbucket Cloud, **private project chỉ chứa private repository**; project public có thể chứa cả repository public và private.
- **Repository** có mức hiển thị riêng, nhưng vẫn phải tuân thủ các giới hạn ở project và workspace. Chẳng hạn, workspace bật chính sách bắt buộc nội dung private thì thành viên không thể tự ý tạo repository public; một số kiểm soát như vậy phụ thuộc gói dịch vụ.

Ví dụ: Project `CUSTOMER` được đặt **private** để giữ bí mật mã dự án khách hàng. Dù bạn muốn tạo `customer-api` public, trước tiên phải xử lý xung đột chính sách với người quản trị; **không** nên tìm cách né giới hạn bằng cách đưa mã sang workspace cá nhân.

## 3. Chuẩn bị trước khi tạo

**Bạn cần có:**

1. **Tài khoản Atlassian** có thể đăng nhập Bitbucket Cloud tại [bitbucket.org](https://bitbucket.org/).
2. **Workspace đích** do nhóm quản lý và **project** để xếp repository vào. Nếu chưa có project, người có quyền phù hợp có thể tạo project mới từ giao diện.
3. **Quyền tạo repository trong project**. Trong mô hình quyền của Bitbucket Cloud, quyền `Create` hoặc `Admin` ở cấp project cho phép tạo repository; chỉ có `Read` hay `Write` không bảo đảm được quyền tạo. Nếu không thấy nút tạo hoặc bị từ chối, hãy nhờ quản trị viên kiểm tra quyền project.
4. **Quyết định mức hiển thị**: public hay private, dựa trên mục đích và phê duyệt chia sẻ mã.
5. Nếu muốn thao tác bằng dòng lệnh: đã cài **Git** và chuẩn bị cách xác thực phù hợp cho HTTPS hoặc SSH.

Ví dụ xuyên suốt (chỉ là tên minh họa, không phải tài nguyên có thật):

| Thuộc tính | Ví dụ |
| --- | --- |
| Workspace | `acme-engineering` |
| Project | `PORTAL` – Cổng dịch vụ |
| Repository private | `portal-api` |
| Repository public | `portal-examples` |
| Dạng URL | `https://bitbucket.org/acme-engineering/portal-api` |

URL repository Cloud thường có dạng `https://bitbucket.org/<workspace-id>/<repository-slug>`; **project không nằm trong đường dẫn clone**. Tên repo hiển thị và `repository-slug` trong URL có thể không hoàn toàn giống nhau: Bitbucket chuẩn hóa một số ký tự, ví dụ chữ hoa trong URL thành chữ thường. Hãy dùng tên ngắn, dễ hiểu, nhất quán; kiểm tra URL được tạo trước khi gửi cho đồng đội.

## 4. Tạo repository bằng giao diện Bitbucket Cloud

Bạn có thể dùng cùng một quy trình cho cả public và private; khác biệt chính ở bước chọn **Access level**.

### Bước 1 — Mở biểu mẫu tạo repository

1. Đăng nhập Bitbucket Cloud.
2. Chọn **Create → Repository**. Nếu giao diện đặt chức năng này tại trang project hoặc danh sách repository, hãy chọn chức năng tạo repository tương ứng.
3. Kiểm tra tài khoản hiện tại đang truy cập đúng tổ chức, tránh tạo repo dự án công ty trong workspace cá nhân.

### Bước 2 — Chọn workspace và project

1. Ở trường **Workspace**, chọn `acme-engineering` (hoặc workspace thực tế được giao).
2. Ở trường **Project**, chọn `PORTAL`.
3. Nếu chưa có project, chọn **Create new project** khi tùy chọn này được cung cấp và bạn có quyền; nếu không, nhờ quản trị viên tạo/cho phép truy cập.

**Vì sao quan trọng?** Workspace xác định phạm vi quản lý tài nguyên. Project giúp các thành viên tìm đúng repository của sản phẩm và có thể là nơi áp dụng các quyền chung.

### Bước 3 — Đặt tên repository

Điền **Repository name**, chẳng hạn:

- `portal-api` cho API nội bộ;
- `portal-examples` cho bộ ví dụ đã được phép công khai.

Nên tránh đặt tên chứa dữ liệu mật hoặc thông tin khách hàng không cần thiết. Repository name thường được chuyển thành `slug` trong URL; không mặc định rằng dấu cách, ký tự đặc biệt hoặc chữ hoa sẽ giữ nguyên ở URL.

### Bước 4 — Chọn private hoặc public

Ở phần **Access level / Repository access** (cách ghi có thể thay đổi theo giao diện):

- **Tạo private:** Giữ tùy chọn **Private** / **This is a private repository** được bật hoặc tích chọn. Phù hợp với `portal-api`.
- **Tạo public:** Chọn **Public** hoặc bỏ dấu tích **This is a private repository**. Chỉ làm vậy sau khi đã xác nhận mã và lịch sử sẽ được chia sẻ công khai; phù hợp với `portal-examples` nếu nội dung được duyệt.

Nếu không thể chọn public, hãy kiểm tra project có phải private không, hoặc workspace có áp dụng chính sách cấm nội dung public không. Không nên coi việc bị khóa tùy chọn này là lỗi giao diện.

### Bước 5 — Quyết định có tạo README ban đầu không

Trường **Include a README?** giúp Bitbucket khởi tạo nội dung trong repository:

| Điểm khởi đầu | Chọn gì? | Lý do |
| --- | --- | --- |
| Viết dự án mới từ đầu, chưa có Git local | **Yes / Include README** (nếu muốn) | Repository được khởi tạo với README; dễ clone và thêm mã. |
| Đã có repository Git local với commit | **No / Không tạo README** | Remote rỗng, dễ đẩy lịch sử hiện có mà không cần xử lý hai lịch sử khởi tạo khác nhau. |
| Có thư mục mã nguồn nhưng chưa `git init` | Thường chọn **No** nếu sẽ khởi tạo Git tại thư mục đó | Tránh tạo commit ban đầu trên remote trước khi đẩy commit local. |

Bạn có thể thêm `README.md` sau bằng Git; chọn **No** không có nghĩa repository sẽ mãi thiếu README. Nếu xuất hiện mục chọn hệ thống quản lý phiên bản, hãy sử dụng **Git** cho bài thực hành này.

### Bước 6 — Tạo và xác minh

1. Kiểm tra lại **Workspace**, **Project**, **Repository name**, **Access level**, **README**.
2. Nhấn **Create** hoặc **Create repository**.
3. Mở trang repository vừa tạo, xem mục **Source** và nút **Clone**.
4. Xác nhận repository đang ở đúng project và chế độ private/public mong muốn. Có thể vào **… → Settings → Repository details** để kiểm tra **Access level**.
5. Sao chép **Clone URL** từ nút **Clone** để dùng với Git; không tự ghép URL nếu chưa chắc `slug`.

### Sơ đồ quyết định nhanh

```mermaid
flowchart TD
    A["Chuẩn bị tạo repository"] --> B{"Mã và lịch sử được phép chia sẻ công khai?"}
    B -->|"Chưa / Không"| C["Chọn PRIVATE"]
    B -->|"Có, đã được phép"| D{"Project/workspace cho phép public?"}
    D -->|"Không"| C
    D -->|"Có"| E["Chọn PUBLIC"]
    C --> F{"Đã có mã Git local?"}
    E --> F
    F -->|"Có"| G["Không tạo README trên remote"]
    F -->|"Chưa"| H["Có thể tạo README ban đầu"]
    G --> I["Create → kiểm tra → kết nối Git"]
    H --> I
```

## 5. Sau khi tạo: đưa mã nguồn vào repository

Một repository được tạo trên Bitbucket là **remote repository**. Để chỉnh sửa và lưu lịch sử Git từ máy của bạn, cần **clone** hoặc kết nối thư mục Git local với remote đó.

### Trường hợp A — Dự án mới, đã tạo README trên Bitbucket

Mở repository, chọn **Clone** và sao chép lệnh HTTPS hoặc SSH được Bitbucket cung cấp. Ví dụ với HTTPS:

```bash
git clone https://bitbucket.org/acme-engineering/portal-examples.git
cd portal-examples

# Sau khi bạn tạo/chỉnh sửa các tệp của dự án:
git status
git add .
git commit -m "docs: add first example"
git push
```

`git clone` tạo thư mục làm việc và thiết lập remote `origin`. Nếu clone được một nhánh mặc định có upstream, `git push` sẽ đẩy commit lên nhánh được theo dõi. Quyền push vẫn do Bitbucket và quy tắc bảo vệ nhánh quyết định. Trong dự án nhóm, thường nên tạo **feature branch** và pull request thay vì sửa trực tiếp nhánh chính:

```bash
git switch -c docs/add-first-example
# Thêm hoặc sửa tệp; sau đó:
git add .
git commit -m "docs: add first example"
git push -u origin docs/add-first-example
```

Sau khi push, bạn có thể mở pull request trên Bitbucket để đồng đội review theo chính sách của nhóm.

### Trường hợp B — Đã có repository Git local, muốn giữ nguyên lịch sử

Khi tạo repository ở giao diện, chọn **không tạo README** để remote trống. Từ thư mục Git local đã có ít nhất một commit:

```bash
cd portal-api
git status
git branch --show-current
git remote -v
```

Nếu chưa có remote tên `origin`, thêm URL clone thực tế do Bitbucket cung cấp:

```bash
git remote add origin https://bitbucket.org/acme-engineering/portal-api.git
```

Giả sử nhánh local có tên `main`:

```bash
git push -u origin main
```

**Điều kiện:** `main` phải là tên nhánh local thực tế. Nếu `git branch --show-current` trả về tên khác, thay `main` bằng tên đó. Nếu `origin` đã tồn tại, **không thêm trùng**; kiểm tra `git remote -v` và chỉ cập nhật URL bằng `git remote set-url origin <clone-url>` khi bạn xác nhận đúng remote cần thay.

Nếu bạn muốn có nhánh `main` nhưng local đang dùng tên khác và chưa đẩy, có thể đổi tên nhánh bằng `git branch -M main` trước khi push, sau khi kiểm tra quy ước nhóm.

### Trường hợp C — Có thư mục mã nguồn nhưng chưa dùng Git

Tạo repository **rỗng** trên Bitbucket, không khởi tạo README tại remote. Trong thư mục mã nguồn:

```bash
cd portal-api
git init -b main
# Tạo và kiểm tra .gitignore trước khi thêm tệp
git add .
git status
git commit -m "chore: initial commit"
git remote add origin https://bitbucket.org/acme-engineering/portal-api.git
git push -u origin main
```

`git init -b main` cần phiên bản Git có hỗ trợ tùy chọn `-b`. Với bản Git cũ, dùng `git init` rồi `git branch -M main` sau khi đã có commit. Các URL và đường dẫn trong ví dụ đều là minh họa; dùng repository và thư mục thực tế của bạn.

**Trước khi chạy `git add .`:** kiểm tra kỹ `.gitignore`, tệp chứa bí mật, dữ liệu cá nhân, thư mục build và mã không được phép chia sẻ. Không commit API key, mật khẩu, khóa SSH riêng, `.env` thật hoặc token vào repository — kể cả private.

### Lưu ý về xác thực Git

Để clone/push private repository, hoặc để push lên public repository, cần xác thực phù hợp:

- **HTTPS:** có thể dùng Git Credential Manager hoặc **API token** có phạm vi quyền cần thiết. Với Git qua HTTPS, tài khoản thường cần token có quyền đọc Git/repository; để push phải có quyền ghi tương ứng.
- **SSH:** thêm khóa **công khai** SSH vào Bitbucket và dùng clone URL dạng `git@bitbucket.org:workspace/repository.git` theo hướng dẫn của giao diện.
- **Không** nhúng token vào URL Git rồi commit, chụp ảnh, dán vào issue hoặc gửi cho đồng đội. Không dùng mật khẩu tài khoản Atlassian làm mật khẩu Git HTTPS.

Bitbucket Cloud đã chuyển sang API token cho xác thực Git HTTPS; không xây dựng quy trình mới dựa trên **app password** cũ. Cơ chế xác thực có thể thay đổi nên khi gặp lỗi, xem hướng dẫn Atlassian hiện hành.

## 6. Cấp quyền để cộng tác sau khi tạo

Quyền hiển thị là một phần; **quyền thao tác** là phần còn lại. Trong Bitbucket Cloud, quyền repository thường có ba mức cơ bản:

| Quyền | Khả năng chính | Ví dụ nên cấp |
| --- | --- | --- |
| **Read** | Xem và clone repository private khi được phép; không push mã. | Người cần tham khảo hoặc kiểm tra mã. |
| **Write** | Đọc và đóng góp mã bằng push, trong phạm vi các quy tắc branch. | Developer trực tiếp triển khai tính năng. |
| **Admin** | Quản trị cấu hình và phân quyền repository; có thể thao tác quản trị nhạy cảm. | Người chịu trách nhiệm quản lý repository. |

Quyền ở cấp **project** có thể kế thừa xuống repository (ví dụ Read, Write, Create, Admin); quyền hiệu lực cần được kiểm tra theo nhóm người dùng và cấu hình hiện tại.

Ví dụ với `portal-api` **private**:

1. Nhóm `backend-dev` cần được cấp quyền thích hợp để clone và push feature branch.
2. Nhóm `qa-review` có thể chỉ cần quyền đọc để kiểm tra và bình luận theo khả năng được cấp.
3. Người quản trị cấu hình branch restrictions và **merge checks** để các pull request được review/kiểm tra trước khi merge.

Với `portal-examples` **public**, mọi người có thể đọc và clone mã công khai, nhưng **không mặc nhiên có quyền push** vào repository gốc. Người ngoài có thể fork và đề xuất thay đổi thông qua quy trình pull request nếu cấu hình và chính sách cộng tác cho phép.

**Kiểm tra ở đâu?** Vào **… → Settings** của repository, tìm các mục quyền truy cập hoặc quản lý người dùng/nhóm; nếu quyền được cấp ở project, kiểm tra thêm **Project settings → Project permissions**. Vị trí cụ thể tùy giao diện và quyền của người đang đăng nhập.

## 7. Có thể đổi public ↔ private sau khi tạo không?

Bitbucket Cloud cho phép thay đổi mức hiển thị repository **khi quyền quản trị và chính sách cấp trên cho phép**:

1. Mở repository cần điều chỉnh.
2. Chọn **More actions (…) → Settings**.
3. Trong **Repository details**, tìm **Access level / This is a private repository**.
4. Bật tùy chọn private để hạn chế người xem hoặc tắt để công khai, nếu thao tác được cho phép.
5. Chọn **Save repository details** rồi kiểm tra lại.

**Cảnh báo về public:** Chuyển một repository từ private sang public có thể công bố cả những nội dung hiện diện trong **lịch sử Git**, chứ không chỉ phiên bản tệp hiện tại. Đổi lại thành private sau đó **không thu hồi** các bản clone/fork người khác đã tạo và không bảo đảm xóa mọi bản sao đã được tải xuống. Nếu phát hiện secret bị lộ, cần **thu hồi/đổi secret**, điều tra phạm vi ảnh hưởng và xử lý lịch sử Git theo quy trình an toàn; chỉ đổi trạng thái private là chưa đủ.

Nếu project là **private**, bạn không thể đơn giản chuyển repository trong project đó sang public. Hãy nhờ quản trị viên xem xét yêu cầu và chính sách; tránh thay đổi project hoặc workspace chỉ để bỏ qua kiểm soát bảo mật.

## 8. Checklist kiểm tra repository vừa tạo

Sau khi hoàn tất, nên xác minh theo thứ tự sau:

- [ ] **Workspace:** Repo thuộc đúng không gian của nhóm/tổ chức, không bị tạo nhầm trong workspace cá nhân.
- [ ] **Project:** Repo nằm trong project thích hợp để nhóm dễ tìm và quản lý quyền.
- [ ] **Tên và URL:** Slug đúng, không trùng hoặc gây nhầm với repository khác.
- [ ] **Public/private:** Đã chọn đúng; nếu public thì nội dung, lịch sử, tài nguyên đi kèm và quyền công bố đã được kiểm tra.
- [ ] **README:** Đã chọn cách khởi tạo phù hợp với việc có hay chưa có Git local.
- [ ] **Git remote:** `git remote -v` trỏ đến repository mong muốn; có thể clone hoặc push theo quyền.
- [ ] **Quyền:** Người cần truy cập đã có Read/Write phù hợp; quyền Admin được giới hạn hợp lý.
- [ ] **Bảo vệ thay đổi:** Nhánh chính có chính sách branch/review/merge checks theo quy trình nhóm.
- [ ] **Bí mật:** Không có mật khẩu, token, private key, dữ liệu khách hàng hoặc tệp cấu hình nhạy cảm trong commit.
- [ ] **Các bước phát triển tiếp theo:** Nhóm đã thống nhất nhánh mặc định, pull request, review và có thể thiết lập Bitbucket Pipelines, webhook, runner sau khi cấu trúc repo ổn định.

## 9. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Không thấy **Create repository** hoặc không chọn được project | Chưa có quyền tạo repo ở project hoặc đang ở sai workspace. | Kiểm tra project đích và quyền **Create/Admin** với quản trị viên. |
| Tùy chọn **Public** bị khóa | Project private hoặc workspace có chính sách ngăn repo công khai. | Kiểm tra chính sách với người quản trị, giữ private nếu chưa được phép công bố. |
| Tên repository trông khác URL | Bitbucket chuẩn hóa tên thành repository slug. | Dùng URL từ nút **Clone**, tránh tự gõ. |
| `remote origin already exists` | Repo local đã cấu hình remote tên `origin`. | Chạy `git remote -v`, xác minh trước khi dùng `git remote set-url`. |
| Push bị `non-fast-forward`, lịch sử không liên quan | Remote đã có commit ban đầu (ví dụ README), local có lịch sử Git riêng. | Nếu chưa tạo repo, chọn **No README**. Nếu đã có, kiểm tra commit và lập phương án hợp nhất lịch sử; không dùng `--force` bừa bãi. |
| Clone/push private repo bị `403`, `401` hoặc lỗi xác thực | Sai tài khoản, thiếu quyền, SSH key chưa được thiết lập hoặc API token thiếu phạm vi. | Kiểm tra URL, tư cách thành viên, quyền Read/Write, credential hoặc SSH key/token. |
| Push branch chính bị từ chối dù push branch khác được | Branch restrictions hoặc quy định review/merge. | Làm việc trên feature branch và mở pull request; kiểm tra chính sách nhánh. |
| Người ngoài xem được một repo dự định giữ kín | Repository thực tế đang public hoặc có thay đổi quyền ngoài dự kiến. | Kiểm tra ngay Access level, quản trị viên và phạm vi lộ thông tin; xử lý secret nếu có. |

## 10. Bài thực hành: tạo một repo private và một repo public

**Tình huống:** Nhóm của bạn phát triển ứng dụng nội bộ, đồng thời muốn chia sẻ một bộ ví dụ Git không có mã sản phẩm.

### Phần A — Repository private

1. Vào workspace và project được phép thực hành.
2. Tạo repository `practice-internal-api` ở chế độ **private**.
3. Nếu chưa có mã local, khởi tạo với README; clone về và sửa README bằng một feature branch.
4. Commit, push branch và tạo pull request thử nghiệm theo quyền đang có.
5. Xác nhận người **không được cấp quyền** không thể xem mã private (thực hiện bằng tài khoản kiểm thử hợp lệ được tổ chức cho phép; không yêu cầu người khác cung cấp thông tin đăng nhập).

### Phần B — Repository public

1. Chỉ thực hiện phần này khi tổ chức/giảng viên cho phép tạo nội dung công khai.
2. Tạo `practice-public-examples` trong **project cho phép public**.
3. Chỉ thêm README, ví dụ Git hoặc dữ liệu giả; không đưa bất kỳ tệp/hình ảnh/dữ liệu thực nào chưa được phê duyệt.
4. Kiểm tra trang repository có thể được xem công khai khi không đăng nhập, đồng thời xác nhận người xem công khai **không thể tự push** mã vào repository gốc.
5. Kiểm tra phần **Settings → Repository details** để xác nhận trạng thái.

Nếu môi trường học tập cấm repository public, hãy dùng **một repo private** và mô tả các bước/tác động của việc chuyển sang public trên giấy. Không cần làm thay đổi quyền ngoài chính sách.

### Câu hỏi tự kiểm tra

1. Vì sao mặc định nên tạo repository private cho dự án chưa được phê duyệt chia sẻ?
2. Nếu mã nguồn đã có Git local với commit riêng, tại sao thường nên chọn **No README** khi tạo remote?
3. Khi repository public, một người lạ có quyền push mã trực tiếp vào nhánh chính không?
4. Vì sao một repository trong **private project** không thể tùy tiện bật public?
5. Khi `git push` báo lỗi xác thực, nên kiểm tra những thành phần nào?
6. Đổi một repo từ public về private có đảm bảo thu hồi mọi bản sao đã được tải xuống không? Vì sao?

**Gợi ý trả lời:** (1) Hạn chế rủi ro lộ mã; (2) tránh commit/histories khởi tạo riêng trên remote và local; (3) không, vẫn cần quyền ghi và phải tuân theo quy tắc branch; (4) do chính sách giới hạn ở cấp project; (5) URL remote, danh tính, quyền repository, token/SSH/Git Credential Manager; (6) không, bản clone/fork đã tồn tại ngoài quyền kiểm soát của repository.

## 11. Tài liệu tham khảo chính thức

- [Atlassian — Create a repository in Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/create-a-repository-in-bitbucket-cloud/): các trường trên biểu mẫu tạo repository.
- [Atlassian — Create a project](https://support.atlassian.com/bitbucket-cloud/docs/create-a-project/): quan hệ giữa project private/public và repository.
- [Atlassian — Configure project permissions for users and groups](https://support.atlassian.com/bitbucket-cloud/docs/configure-project-permissions-for-users-and-groups/): quyền Read, Write, Create, Admin cấp project.
- [Atlassian — Set repository privacy and forking options](https://support.atlassian.com/bitbucket-cloud/docs/set-repository-privacy-and-forking-options/): thay đổi mức hiển thị và giới hạn fork.
- [Atlassian — Clone a Git repository](https://support.atlassian.com/bitbucket-cloud/docs/clone-a-git-repository/): lấy lệnh clone HTTPS/SSH.
- [Atlassian — Using API tokens](https://support.atlassian.com/bitbucket-cloud/docs/using-api-tokens/): xác thực Git bằng API token và quyền cần thiết.

## Tổng kết

Tạo repository trong Bitbucket Cloud là bước nền để cả nhóm phát triển trên Git có kiểm soát. Bạn chọn đúng **workspace**, **project**, **tên**, **mức public/private**, **README** và **cách đưa mã vào repository**. Sau khi tạo, cần kiểm tra thêm **quyền truy cập** và bảo vệ nhánh; những thiết lập này quyết định cách nhóm thực hiện pull request, code review, merge checks và tích hợp CI/CD trong các bài tiếp theo. **Public là quyết định công bố mã nguồn; private là quyết định giới hạn người xem.** Cả hai đều cần quy trình quản trị quyền và bảo mật phù hợp.
