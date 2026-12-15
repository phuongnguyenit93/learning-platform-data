# Ánh xạ danh tính commit và kiểm tra chữ ký commit trong Bitbucket Cloud

> **Chương:** Duyệt và sửa mã  
> **Module:** `COLLABORATION_BITBUCKET` — học cộng tác phát triển trên Bitbucket qua workspace, repository Git, phân quyền, branch, pull request, code review, merge checks, Bitbucket Pipelines, webhook, runner và bảo mật.  
> **Phạm vi:** Repository Git trên **Bitbucket Cloud**. Bài học giải thích danh tính lưu trong commit, cách Bitbucket liên kết commit với tài khoản và cách xác minh chữ ký commit bằng GPG/SSH. Một số tùy chọn quản trị chỉ có ở gói Bitbucket Cloud phù hợp.

Khi xem lịch sử mã, bạn có thể gặp ba tình huống: commit có tên người viết nhưng không có ảnh đại diện Bitbucket; commit gắn đúng tài khoản nhưng trạng thái chữ ký là **Unverified**; hoặc một commit hiển thị **Verified** nhưng người đã đẩy mã lên repository lại là một tài khoản khác. Đây là ba thông tin thuộc **những lớp khác nhau**: metadata Git, liên kết tài khoản và xác minh bằng mật mã.

Hiểu đúng các lớp này giúp nhóm trả lời chính xác: *Ai được ghi vào trường tác giả? Bitbucket đang ánh xạ email nào? Commit thực sự có chữ ký hợp lệ không? Ai đã push?* Khi cùng kết hợp pull request, người review, merge checks và CI, nhóm có thêm cơ sở để truy vết thay đổi mã.

## 1. Kết quả học tập

Sau bài, bạn có thể:

1. Phân biệt **Git author**, **Git committer**, **người push** và **chủ thể sở hữu khóa ký**.
2. Đọc metadata commit trong Bitbucket và bằng lệnh Git, nhận biết email không ánh xạ được tới tài khoản.
3. Thiết lập `user.name` và `user.email` phù hợp, xác minh email alias và xử lý các commit cũ bị gắn sai.
4. Phân biệt `Verified`, `Unverified` và `No Signature` với việc chỉ hiển thị avatar/tên tài khoản.
5. Tạo và sử dụng chữ ký **GPG** hoặc **SSH** trên commit, kiểm tra bằng Git và Bitbucket Cloud.
6. Nhận diện quy tắc **require signed commits**, system-signed commits và giới hạn của chúng trong quy trình PR/merge.
7. Chẩn đoán những trường hợp lịch sử Git, quyền truy cập và chữ ký không khớp mà không làm hỏng lịch sử đã publish.

**Điều kiện thực hành:** Tài khoản Bitbucket Cloud có quyền xem repository; Git đã cài trên máy. Để tạo commit thử nghiệm cần repository hoặc branch mà bạn được phép ghi. Nếu dùng GPG cần cài GnuPG; nếu dùng SSH commit signing cần Git 2.34 trở lên và khóa SSH hợp lệ.

## 2. Bốn danh tính liên quan đến một commit

Một commit chứa **author** và **committer**, được tạo ở máy Git. Một người có quyền khác có thể **push** commit đó lên Bitbucket; còn chữ ký, nếu có, được tạo bằng **private key** của người ký.

```text
Máy phát triển                       Bitbucket Cloud
┌────────────────────────┐           ┌────────────────────────────┐
│ Git author             │           │ Hiển thị commit           │
│   Name <email>         │──────────►│ Ánh xạ email tác giả      │
│ Git committer          │           │   ↳ tài khoản/Unknown     │
│   Name <email>         │           │                            │
│ Commit data + chữ ký   │──────────►│ Kiểm tra chữ ký GPG/SSH   │
│   signing private key  │           │   ↳ trạng thái xác minh   │
└────────────────────────┘           └────────────────────────────┘
             │                                    ▲
             │ git push                           │
             ▼                                    │
     Người/token/SSH key xác thực ────────────────┘
     (được kiểm tra quyền push ở server)
```

| Chủ thể/thông tin | Lưu ở đâu? | Ý nghĩa | Có chứng minh quyền push không? |
| --- | --- | --- | --- |
| **Author** | Trường `author` của Git commit | Ai được ghi là người tạo thay đổi | **Không** |
| **Committer** | Trường `committer` của Git commit | Ai tạo đối tượng commit hiện tại, ví dụ sau cherry-pick/rebase | **Không** |
| **Pusher** | Phiên xác thực Git và dấu vết server (theo khả năng audit) | Danh tính/credential thực hiện việc đẩy refs lên remote | **Có liên quan trực tiếp** đến quyền push |
| **Signer** | Chữ ký nhúng trong đối tượng Git commit | Khóa riêng nào đã ký nội dung commit; cần kiểm tra khóa công khai và danh tính | **Không tự cấp quyền** truy cập repo |
| **Bitbucket mapped account** | Liên kết hiển thị do Bitbucket tạo | Tài khoản có email đã xác minh trùng author hoặc alias được cấu hình | **Không thay thế** chữ ký mật mã |

**Ví dụ:** Mai sửa code, Linh cherry-pick commit đó, và bot CI push lên nhánh được phép. Commit có thể ghi `author=Mai`, `committer=Linh`, `pusher=bot`; nếu được ký, signer có thể thuộc Linh hoặc một danh tính được cấu hình trong môi trường tạo commit. Các vai trò khác nhau không mặc nhiên là lỗi.

### 2.1. Metadata author không phải bằng chứng mật mã

Git cho phép đặt thông tin tác giả bằng cấu hình cục bộ; tên/email trong commit **không được xác thực chỉ nhờ có mặt trong commit**. Một người có thể tạo commit với chuỗi `Somebody <somebody@example.test>` ngay cả khi họ không sở hữu hộp thư đó. Vì vậy avatar khớp tên tài khoản có ích cho điều hướng và truy vết, nhưng **không tự chứng minh** người đó đã tự tay ký commit.

Tương tự, việc một commit xuất hiện trong PR không có nghĩa người tạo PR là author của mọi commit trong PR.

## 3. Quan sát danh tính commit trên Bitbucket và Git CLI

### 3.1. Trên giao diện Bitbucket Cloud

1. Mở đúng workspace → project → repository.
2. Chọn **Commits** hoặc mở tab **Commits** của một pull request.
3. Chọn commit cần kiểm tra; ghi lại SHA, thời điểm, tên tác giả đang hiển thị và trạng thái chữ ký (nếu có).
4. Nếu thấy avatar trống hoặc thông báo **Author not mapped to Bitbucket user / Unknown user**, mở commit → **More actions (…) → View raw commit**.
5. Đối chiếu dòng `author`, `committer` trong raw commit với tài khoản được kỳ vọng. Với commit có chữ ký, nội dung raw có thể chứa trường chữ ký `gpgsig`; đừng coi dòng raw tự nó là kết quả xác minh.

Trên từng phiên bản giao diện, nhãn và vị trí nút có thể khác. Bạn có thể lấy **commit SHA** rồi kiểm tra bằng Git ở máy có repository tương ứng.

### 3.2. Đọc metadata và diff bằng Git

Trong bản clone của repository, chọn commit cụ thể:

```bash
# Hiển thị author, committer, các mốc thời gian và mã SHA.
git show --no-patch --format=fuller HEAD

# Xem nội dung thô của đối tượng commit tại HEAD.
git cat-file -p HEAD

# Xem chuỗi tên/email trên một commit mà không mở phần diff.
git log -1 --format='Author: %an <%ae>%nCommitter: %cn <%ce>%nCommit: %H'

# Kiểm tra thay đổi mã của một commit.
git show --stat HEAD
```

`%an/%ae` là tên/email tác giả; `%cn/%ce` là tên/email committer; `%H` là SHA. `author` và `committer` có thể khác nhau mà lịch sử vẫn hợp lệ.

Nếu muốn kiểm tra commit ở một PR, lấy **SHA chính xác** từ Bitbucket; `HEAD` trên máy có thể trỏ sang commit khác. Thay `HEAD` bằng SHA tương ứng khi đã xác định.

Ví dụ kết quả thô (giả định):

```text
tree 1234567890abcdef...
parent abcdef1234567890...
author Mai Tran <mai@old-domain.example> 1790000000 +0700
committer Linh Pham <linh@company.example> 1790001000 +0700

Fix payment validation
```

Đây là thông tin đã ghi trong đối tượng Git, **không** phải xác nhận rằng địa chỉ email đang thuộc một tài khoản Bitbucket nào. Để xác minh cryptographic signature phải xem phần ký riêng.

## 4. Bitbucket Cloud ánh xạ commit vào tài khoản như thế nào?

Theo hướng dẫn Atlassian, Bitbucket Cloud dùng **địa chỉ email của Git author** để liên kết một commit với tài khoản khi email đó khớp **email chính** hoặc **email alias đã được xác minh** trên tài khoản Bitbucket.

Nếu không có tài khoản nào đáp ứng, giao diện có thể hiển thị **Unknown user**, avatar trống hoặc trạng thái **Author not mapped to Bitbucket user**. Commit vẫn tồn tại và không mặc nhiên bị hỏng.

### 4.1. Cấu hình đúng author trên máy

Kiểm tra cấu hình đang sử dụng:

```bash
# Cấu hình áp dụng tại repository hiện tại (nếu có).
git config --local user.name
git config --local user.email

# Mặc định theo tài khoản trên máy.
git config --global user.name
git config --global user.email

# Xem nguồn nào cung cấp từng giá trị (local/global/system).
git config --show-origin --get-regexp '^user\.(name|email)$'

# Danh tính Git sẽ dùng cho author/committer hiện tại.
git var GIT_AUTHOR_IDENT
git var GIT_COMMITTER_IDENT
```

Git ưu tiên cấu hình **repository-local** trước **global** khi đặt cùng một key. Nếu tài khoản công ty và cá nhân dùng chung máy, nên đặt email phù hợp cho **từng repository** để tránh đưa email công ty vào dự án cá nhân hoặc ngược lại.

Ví dụ cấu hình tại repository mẫu:

```bash
git config --local user.name "Mai Tran"
git config --local user.email "mai@company.example"

git config --local user.name
git config --local user.email
```

Hai lệnh `git config` là chỉnh **cấu hình local**, không thay đổi các commit đã tạo trước đó. Với người dùng muốn dùng một danh tính cho phần lớn repository, có thể đặt `--global`, nhưng cần kiểm tra repo-specific config có ghi đè hay không.

### 4.2. Xác minh email alias trong Bitbucket

Các bước thường gặp:

1. Mở **Settings → Personal Bitbucket settings** từ tài khoản.
2. Chọn **Email aliases** trong nhóm thiết lập cá nhân.
3. Kiểm tra email chính và các email alias đã có.
4. Nếu muốn dùng email cũ hợp lệ trong lịch sử Git, **Add** alias đó và hoàn tất xác nhận qua email do Bitbucket gửi.
5. Kiểm tra lại commit trong **Commits** sau khi email alias được xác minh.

Email alias **chưa xác minh** không đủ để Bitbucket tự liên kết. Chỉ thêm email bạn thực sự kiểm soát; không sử dụng một địa chỉ do người khác sở hữu để nhận công trạng lịch sử.

**Ví dụ:** Mai từng dùng `mai@old-domain.example` khi commit, nhưng tài khoản Bitbucket hiện dùng `mai@company.example`. Nếu Mai vẫn kiểm soát địa chỉ cũ và xác minh thành công alias, Bitbucket có thể liên kết lịch sử commit cũ với tài khoản. Nếu không còn quyền kiểm soát email cũ, xem lựa chọn mapping dành cho repository admin dưới đây.

### 4.3. Ánh xạ commit cũ bằng Username aliases ở repository

Bitbucket Cloud hỗ trợ **Username aliases** để repository admin ánh xạ commit đã có thông tin tác giả không nhận diện được sang **tài khoản Bitbucket có thật**, mà không cần rewrite lịch sử Git.

Quy trình:

1. Trong **Commits**, mở một commit đang hiển thị sai/Unknown.
2. Chọn **View raw commit** để lấy **chuỗi định danh tên/email gốc** chính xác theo hướng dẫn giao diện.
3. Mở repository → **More actions (…) → Settings → General → Username aliases**.
4. Ở cột **User**, chọn đúng tài khoản Bitbucket của tác giả đã xác thực.
5. Ở cột **Alias**, nhập chuỗi đã lấy từ raw commit và chọn **Add**.
6. Trở lại Commits để kiểm tra hiển thị; có thể cần làm mới trình duyệt.

**Các giới hạn quan trọng:**

- Alias kiểu này **chỉ áp dụng cho repository đang cấu hình**; repository khác có cùng commit/email không tự thừa hưởng.
- Username aliases **phân biệt chữ hoa/chữ thường**. Hai cách viết khác case có thể cần hai alias khác nhau.
- Chỉ **repository admin** mới được tạo ánh xạ; user đích phải có tài khoản Bitbucket.
- Đây là **ánh xạ hiển thị**, không tạo một chữ ký mới và không thay đổi SHA, author, committer trong đối tượng commit.
- Cần xác nhận đúng tác giả bằng bằng chứng đáng tin cậy; **không** dùng aliases để gán lịch sử commit của người này sang người khác cho đẹp báo cáo.

### 4.4. Khắc phục Unknown user nên đi theo thứ tự nào?

| Tình huống | Cách xử lý hợp lý | Có đổi commit SHA cũ? |
| --- | --- | --- |
| Tên/email tại Git local sai cho commit **sắp tạo** | Sửa `git config --local user.*` | Không ảnh hưởng lịch sử cũ |
| Email đã dùng vẫn thuộc người đó | Thêm và xác minh **email alias** | Không |
| Email cũ không xác minh được nhưng có chứng cứ tác giả | Nhờ repo admin cấu hình **Username aliases** | Không |
| Commit đã publish có email sai, muốn đổi trực tiếp metadata Git | Phải rewrite commit history bằng quy trình riêng, đánh giá ảnh hưởng tới PR/tag/CI | **Có**, SHA thay đổi |
| Nghi có người giả mạo author | Điều tra quyền push, audit logs, chữ ký và khóa; không vội chỉnh alias | Không nếu chỉ điều tra |

Với lịch sử đã push và đang được nhiều nhánh/PR sử dụng, **ưu tiên sửa mapping hoặc email cho commit tương lai**. `git commit --amend`, rebase hoặc filter-repo làm thay đổi đối tượng commit và SHA; có thể buộc force-push, ảnh hưởng branch restrictions và các liên kết review. Không rewrite lịch sử chỉ để sửa avatar khi không có lý do quản trị được phê duyệt.

## 5. Chữ ký commit xác minh điều gì?

Git cho phép dùng **GPG/OpenPGP** hoặc **SSH signing** để ký dữ liệu của commit. Chữ ký có mục tiêu chứng minh rằng một khóa riêng cụ thể đã ký nội dung commit và dữ liệu không bị sửa đổi sau khi ký. Việc tin cậy chữ ký còn phụ thuộc **khóa công khai**, danh tính đăng ký/được cho phép và trạng thái khóa.

```text
       Nội dung commit (tree, parent, author, committer, message)
                               │
                               ▼
                    Private signing key
                               │
                               ▼
                   Chữ ký nhúng vào commit
                               │
                 Push lên Bitbucket Cloud
                               │
                               ▼
              Kiểm tra chữ ký và khóa công khai
                               │
                ┌──────────────┴──────────────┐
                ▼                             ▼
           Hợp lệ, tin cậy               Không xác minh được
             Verified                     Unverified
```

**Không đánh đồng các lớp đảm bảo:**

- **Email author được ánh xạ:** Bitbucket biết tài khoản nào ứng với email/alias, nhưng metadata Git vẫn có thể được đặt ở máy tạo commit.
- **Chữ ký Verified:** ký bằng khóa được Bitbucket chấp nhận và khớp quy tắc xác minh; tăng mức tin cậy về nội dung/người ký.
- **Quyền push:** Git server xác thực người/credential đẩy refs theo permissions và branch restrictions.
- **Code review, CI và merge checks:** kiểm tra tính đúng đắn kỹ thuật và quy trình; chữ ký không tự chứng minh code an toàn hoặc đã được approve.

Ngay cả khi commit được ký hợp lệ, người review vẫn phải đọc diff và kết quả kiểm thử.

### 5.1. Trạng thái chữ ký trong Bitbucket Cloud

Theo tài liệu Atlassian cho GPG và SSH commit signing:

| Trạng thái | Diễn giải | Cách kiểm tra tiếp |
| --- | --- | --- |
| **Verified** | Chữ ký được xác minh, khóa thuộc danh tính mà Bitbucket tin cậy theo chính sách | Xem signer/author, nội dung diff và PR |
| **Unverified** | Có chữ ký nhưng không xác minh được, ví dụ email không khớp, public key chưa đăng ký hoặc khóa không hợp lệ/đã xóa | Kiểm tra email, key, loại chữ ký và trạng thái khóa |
| **No Signature** | Không có chữ ký mà Bitbucket nhận diện; có thể do commit thường, commit cũ hoặc commit tạo trên web/merge khi cơ chế system signing chưa dùng | Xem cách commit được tạo và chính sách hiện tại |

**No Signature không tự chứng minh commit độc hại**; Unverified cũng không tự kết luận nội dung bị chỉnh sửa. Ngược lại, Verified không có nghĩa bạn đã xem quyền người push hoặc PR có đủ approvals.

**Lưu ý cập nhật sản phẩm:** Bitbucket Cloud có chức năng **signed system commits** để nền tảng ký các commit do chính Bitbucket tạo (ví dụ commit từ trình duyệt và PR merge commits) khi workspace admin bật. Vì thế không nên khẳng định mọi commit tạo trên giao diện đều không có chữ ký trong mọi workspace.

## 6. Ký commit bằng GPG

GPG là lựa chọn khi nhóm dùng khóa OpenPGP riêng để ký commit Git. Bạn cần giữ **private key** trên máy hoặc thiết bị quản lý khóa; chỉ **public key** được gửi lên Bitbucket.

### 6.1. Chuẩn bị GPG và khóa ký

Trên máy đã cài GnuPG:

```bash
# Kiểm tra GnuPG đã có.
gpg --version

# Kiểm tra khóa bí mật đang có trên máy.
gpg --list-secret-keys --keyid-format LONG

# Nếu chưa có và chính sách cho phép, tạo khóa mới.
gpg --full-generate-key
```

Khi tạo khóa, chọn danh tính/email liên kết đúng với tài khoản Bitbucket và bảo vệ private key bằng passphrase theo quy định. GPG có thể sử dụng key ID hoặc fingerprint để xác định khóa.

Chỉ xuất **public key** để thêm vào trang **Personal Bitbucket settings → GPG keys**:

```bash
# Thay YOUR_KEY_ID bằng key ID/fingerprint thật của chính bạn.
gpg --armor --export YOUR_KEY_ID
```

Không dùng `gpg --export-secret-keys` để đăng ký khóa với Bitbucket. Không lưu private key hoặc passphrase trong repository hoặc Pipelines variables thông thường.

### 6.2. Thiết lập Git và tạo commit ký

Trong repository **thử nghiệm**:

```bash
# Chỉ áp dụng cho repository hiện tại.
git config --local user.name "Mai Tran"
git config --local user.email "mai@company.example"
git config --local gpg.format openpgp
git config --local user.signingkey YOUR_KEY_ID

# Có thể ký từng commit bằng -S.
git add README.md
git commit -S -m "Document payment validation"
```

`git add README.md` giả định có tệp `README.md` đã được người học sửa trong repository thử nghiệm. Muốn Git ký mặc định các commit mới ở repo này, có thể dùng `git config --local commit.gpgsign true`; nếu không, tiếp tục dùng `-S`.

Nếu Git báo không gọi được GPG, kiểm tra đường dẫn `gpg`, sự sẵn có của private key và gpg-agent/pinentry. Tránh tắt ký chỉ để vượt yêu cầu bảo mật của repository sản xuất.

### 6.3. Kiểm tra chữ ký

```bash
# Đọc thông tin chữ ký của commit mới nhất.
git log -1 --show-signature

# Xác minh chữ ký trên chính đối tượng commit.
git verify-commit HEAD

# Kiểm tra danh tính author/committer cùng lúc.
git show -s --format=fuller HEAD
```

`git verify-commit` sử dụng môi trường xác minh GPG **trên máy của bạn**. Kết quả local phụ thuộc keyring và thiết lập tin cậy; Bitbucket Cloud dùng khóa/danh tính đã đăng ký của dịch vụ. Có thể xảy ra khác biệt giữa đánh giá “good cryptographic signature” trên máy và trạng thái Bitbucket nếu public key chưa gắn vào tài khoản hoặc email không phù hợp.

## 7. Ký commit bằng SSH

Git hỗ trợ chữ ký commit bằng SSH từ **Git 2.34 trở lên**. SSH key dùng để **xác thực Git connection** và SSH key dùng để **ký commit** có thể là cùng một cặp khóa, nhưng hai mục đích khác nhau. Vì thuận tiện vận hành và phân quyền, đội có thể dùng **khóa ký riêng** thay vì tái sử dụng khóa đăng nhập.

### 7.1. Tạo khóa và đăng ký với Bitbucket

Ví dụ lệnh trong môi trường shell kiểu Unix; trên Windows có thể chạy Git Bash hoặc điều chỉnh đường dẫn:

```bash
# Chỉ chạy nếu file đích chưa tồn tại; không ghi đè private key cũ.
ssh-keygen -t ed25519 -C "mai@company.example signing" \
  -f ~/.ssh/id_ed25519_bitbucket_sign

# Chỉ hiển thị public key để đăng ký; không đọc/in private key.
cat ~/.ssh/id_ed25519_bitbucket_sign.pub
```

Thêm public SSH key vào tài khoản Bitbucket theo hướng dẫn **Personal Bitbucket settings → SSH keys**. Nếu tổ chức quy định khóa ký riêng và khóa xác thực riêng, hãy ghi nhãn đủ rõ và quản lý vòng đời của từng khóa.

### 7.2. Bật SSH commit signing tại repository

```bash
git config --local user.name "Mai Tran"
git config --local user.email "mai@company.example"
git config --local gpg.format ssh
git config --local user.signingkey ~/.ssh/id_ed25519_bitbucket_sign.pub

# Tạo commit có SSH signature.
git add README.md
git commit -S -m "Explain payment validation"
```

Git sẽ dùng SSH private key tương ứng với public key được cấu hình để tạo chữ ký. Có thể cần SSH agent hoặc nhập passphrase, tùy thiết bị. Khi cần ký tự động mọi commit mới, đặt `git config --local commit.gpgsign true` trong repo thử nghiệm.

### 7.3. Xác minh SSH signature tại máy

Để Git **verify chữ ký SSH**, máy cần `gpg.ssh.allowedSignersFile`: một tệp khai báo principal/email tin cậy và public key tương ứng. Ví dụ định dạng một dòng (đây là **placeholder**, không phải key hoạt động):

```text
mai@company.example ssh-ed25519 <PUBLIC_KEY_BASE64> bitbucket-signing
```

Tạo tệp trong vùng cấu hình cá nhân được bảo vệ, dùng public key thực đã được người ký xác nhận. Sau đó cấu hình:

```bash
# Ví dụ tệp ~/.ssh/allowed_signers đã có nội dung hợp lệ.
git config --local gpg.ssh.allowedSignersFile ~/.ssh/allowed_signers

git log -1 --show-signature
git verify-commit HEAD
```

Nếu thiếu hoặc sai `allowedSignersFile`, Git có thể không xác minh chữ ký SSH ở máy, dù chữ ký cryptographic được tạo đúng. **Không “sửa” bằng cách tự tin cậy một public key chưa kiểm tra nguồn gốc.** Bitbucket Cloud có cơ chế đăng ký khóa công khai và kiểm tra riêng; so sánh kết quả từ Bitbucket và local trong bối cảnh cấu hình tương ứng.

## 8. Đối chiếu chữ ký trong Bitbucket và quyền push

Sau khi tạo commit có chữ ký ở branch thử nghiệm và push bằng quyền hợp lệ:

1. Mở **Commits**, chọn SHA vừa push.
2. Kiểm tra có **Verified** hay không; nếu Unverified, kiểm tra email author, public key đã đăng ký và trạng thái khóa.
3. Đối chiếu `git log -1 --show-signature` và `git cat-file -p <SHA>` ở local.
4. Mở PR chứa commit để xem diff, người tạo PR, reviewer và build status.
5. Xác định credential nào đã thực hiện push qua thông tin có thể audit, **không** suy ra từ trường author.

| Trường hợp | Mapping author | Chữ ký | Nhận định nên đưa ra |
| --- | --- | --- | --- |
| Email author đã xác minh, không ký | Có | No Signature | Account mapping ổn; chưa có bằng chứng ký |
| Email không gắn tài khoản, không ký | Unknown user | No Signature | Cần điều tra email; không mặc nhiên kết luận push trái phép |
| Có khóa GPG/SSH nhưng chưa đăng ký với Bitbucket | Có thể có | Unverified | Cần đăng ký đúng public key hoặc kiểm tra email |
| Email đúng, khóa ký hợp lệ | Có | Verified | Tăng độ tin cậy về signer và tính toàn vẹn; vẫn cần review |
| Bot push commit do developer ký | Developer được map | Có thể Verified | Author/signer và pusher có thể khác nhau |
| PR merge tạo commit mới trên server | Tùy cấu hình | Tùy system signing | Kiểm tra trạng thái của **commit merge mới** |

Đặc biệt, `git push` thành công chứng minh server chấp nhận thao tác theo xác thực/quyền áp dụng tại thời điểm đó, **không tự chứng minh** người push chính là author được ghi trong commit.

## 9. Chính sách bắt buộc chữ ký: repository, project và system commits

Bitbucket Cloud cung cấp lựa chọn yêu cầu commit có chữ ký được xác minh trước khi nhận các commit được **push từ bên ngoài Bitbucket**. Theo tài liệu Atlassian hiện hành, chức năng **Require signed commits** ở cấp repository và project dành cho **Bitbucket Cloud Premium** và cần quyền admin phù hợp.

### 9.1. Bật yêu cầu tại repository

Người có **Repository Admin**:

1. Mở repository → **More actions (…) → Settings**.
2. Chọn **General → Repository details**.
3. Mở **Advanced**.
4. Trong nhóm **Signed commits**, bật **Require all commits to have a verified signature**.
5. Lưu cấu hình nếu giao diện yêu cầu.

Khi bật, các commit mới được push từ bên ngoài phải có chữ ký được Bitbucket xác minh; nếu không, thao tác push có thể bị từ chối với lỗi `Commit signature verification failed` hoặc `pre-receive hook declined`.

### 9.2. Bật ở project và workspace

Với **Project Admin** trên gói phù hợp, có thể mở **Project → Settings → General → Project details** rồi bật **Require verified signature on all commits pushed from outside Bitbucket**. Đây là cách áp quy định chung cho các repository của project.

Bitbucket Cloud cũng có tùy chọn quản lý ký commit ở **Workspace settings → Signed commits**. Trước khi bật quy định áp dụng rộng, cần kiểm tra loại gói và các repository/bot đang dùng trong workspace. Không giả định mọi tài khoản đều có thể nhìn thấy hoặc bật cùng một mục.

### 9.3. System-signed commits từ Bitbucket

Bitbucket Cloud có tùy chọn **Automatically sign commits made through Bitbucket** cho workspace admin. Khi bật, hệ thống có thể dùng **system public GPG key** để ký những commit Bitbucket tự tạo, chẳng hạn:

- Commit khi chỉnh tệp trực tiếp trong trình duyệt.
- Commit tạo từ việc áp dụng code suggestion trên giao diện.
- Merge commits do thao tác merge PR trên Bitbucket tạo.

Đây là chữ ký **của hệ thống Bitbucket**, không nên mô tả như developer đã ký commit đó bằng private key cá nhân. Atlassian cho biết có thể lấy system public GPG key theo endpoint:

```text
https://api.bitbucket.org/2.0/workspaces/{workspace}/settings/gpg/public-key/
```

Chỉ lấy và sử dụng khóa công khai qua endpoint tin cậy, và kiểm tra nguồn/chain tin cậy theo quy định khi xác minh ngoài Bitbucket.

### 9.4. Những gì chính sách không làm

- **Không tự ký lại hoặc sửa mọi commit lịch sử** đã tồn tại trước khi bật.
- **Không tự đảm bảo mã tốt hoặc PR đã đủ review/CI.** Merge checks và quyền branch vẫn phải được thiết lập.
- Việc merge hoặc tạo commit trực tiếp **trong Bitbucket** liên quan đến cơ chế signed system commits, không nên giả định hành vi luôn giống Git push từ máy.
- **Không thể chỉ sửa `user.name` để biến commit chưa ký thành Verified**; cần private key, public key và chữ ký hợp lệ.
- Một commit do automation ký chỉ có thể được xác minh khi khóa, email và luồng commit phù hợp chính sách của hệ thống.

Trước khi bật enforcement ở repository đang hoạt động, nhóm nên thử với branch/repository sandbox và bảo đảm cả developer lẫn bot tạo commit mới đều đã cấu hình ký đúng. Một commit cũ unsigned có trong nhánh có thể làm **push chứa commit đó** bị từ chối theo chính sách mới; kiểm tra error và các commit liên quan thay vì chỉ nhìn commit cuối.

## 10. Kết hợp với pull request và code review

Một nhóm có thể chọn quy trình:

```mermaid
flowchart TD
    A[Developer cấu hình Git identity] --> B[Tạo commit và ký GPG/SSH]
    B --> C[Push branch tính năng]
    C --> D{Commit signature được xác minh?}
    D -->|Không| E[Kiểm tra khóa, email, cấu hình ký]
    E --> B
    D -->|Có| F[Tạo PR vào branch đích]
    F --> G[Review diff, task, approval và CI]
    G --> H{Merge checks đạt?}
    H -->|Không| I[Chỉnh sửa theo phản hồi]
    I --> B
    H -->|Có| J[Merge theo chính sách]
    J --> K[Kiểm tra commit mới phát sinh sau merge]
```

Nếu chưa bật enforcement, trạng thái Unverified/No Signature **không nhất thiết chặn** push. Nếu đã bật enforcement phù hợp, push có thể bị từ chối trước khi PR được mở/cập nhật.

Reviewer nên xem theo thứ tự:

1. **Phạm vi:** đúng workspace/repository và source/destination branch.
2. **Danh tính:** author, committer, account mapping và signer có hợp với bối cảnh không.
3. **Chữ ký:** trạng thái Verified/Unverified/No Signature và các nguyên nhân hợp lý.
4. **Mã nguồn:** diff, file cấu hình, secret vô tình commit, kiểm thử mới và ảnh hưởng logic.
5. **Quy trình:** reviewer, tasks, build status, branch restrictions và merge checks.
6. **Kết quả cuối:** nếu merge tạo commit mới, kiểm tra commit đó theo quy định ký của nhóm.

### 10.1. Không sửa lịch sử PR chỉ để “cho chữ ký xanh”

Giả sử PR đã qua nhiều vòng review nhưng chứa commit không có chữ ký. Nếu được yêu cầu sửa chữ ký, **đừng tự động rebase/amend rồi force-push** lên branch chia sẻ: thao tác này thay đổi SHA, có thể ảnh hưởng approvals, comment theo dòng, tag và việc đồng bộ branch.

Hãy phối hợp người quản lý PR, hiểu chính sách repository và chọn cách xử lý được nhóm cho phép. Với commit chưa được push trên branch cá nhân, sửa trước khi publish thường đơn giản hơn. Với lịch sử đã được người khác dùng, cần kế hoạch chỉnh sửa phù hợp và review lại phạm vi thay đổi.

## 11. Chẩn đoán các tình huống thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xác minh | Hướng xử lý |
| --- | --- | --- | --- |
| `Unknown user` / avatar trống | Author email chưa gắn tài khoản Bitbucket, chưa xác minh hoặc sai | View raw commit, kiểm tra alias | Chỉnh email tương lai; xác minh email alias hoặc nhờ admin dùng Username aliases |
| Commit gắn **nhầm tài khoản** | Email từ máy dùng chung/nhầm local config hoặc alias không đúng | `git config --show-origin`, xem raw author | Sửa local config; rà alias cũ theo bằng chứng |
| Author khác Committer | Cherry-pick, rebase, patch được áp bởi người khác | `git show --format=fuller` | Giải thích đúng bối cảnh; không tự coi là giả mạo |
| Commit có chữ ký nhưng `Unverified` | Public key chưa upload, email không khớp, key bị xóa/revoke hoặc sai định dạng | Xem key và Bitbucket account; `git log --show-signature` | Đăng ký đúng public key, sửa cấu hình cho commit **mới** |
| Local báo chữ ký tốt nhưng Bitbucket `Unverified` | Cách local tin cậy key khác với tài khoản Bitbucket | So khớp key fingerprint, verified email, loại khóa | Kiểm tra đăng ký key và quy tắc Bitbucket |
| SSH local verify lỗi `allowedSignersFile` | Thiếu file hoặc principal/email/key sai | `git config gpg.ssh.allowedSignersFile` | Bổ sung file từ nguồn đáng tin, không mù quáng tin key lạ |
| `No Signature` sau web edit hoặc merge | Chưa bật signed system commits hoặc commit không được ký | Xem Signed commits ở Workspace settings | Cân nhắc system signing theo chính sách |
| `pre-receive hook declined` khi push | Require signed commits đang bật; một hoặc nhiều commit không hợp lệ | Xem toàn bộ commit được đưa vào push và policy | Ký đúng các commit hợp lệ theo quy trình được duyệt |
| Bot CI tạo commit bị `Unknown user` | Bot đặt `user.email` tùy tiện | Kiểm tra cấu hình Git trong job, email dùng cho bot | Dùng danh tính bot được quản trị và quyền phù hợp |
| Commit `Verified` nhưng PR vẫn không merge | Review/task/build/branch restrictions chưa đạt | PR checks và Repository/Project settings | Giải quyết điều kiện còn thiếu, giữ đúng chính sách |
| Sau thêm Username alias vẫn chưa hiện | Alias sai chữ hoa/thường hoặc cache trình duyệt | Kiểm tra raw alias và refresh | Thêm alias chính xác, làm mới giao diện |
| Ai đó push commit có tên tác giả khác | Pusher khác author là tình huống Git hợp lệ | Xem audit quyền push và chữ ký | Chỉ điều tra vi phạm nếu có dấu hiệu/nguồn chứng cứ |

### Quy trình xử lý một commit đáng nghi

1. Lưu **commit SHA, repo URL, nhánh và mốc thời gian**.
2. Đọc raw `author`, `committer`, chữ ký và trạng thái mapping, không vội kết luận chỉ từ avatar.
3. Kiểm tra kết quả xác minh GPG/SSH và **nguồn đăng ký public key**.
4. Nếu có thẩm quyền, đối chiếu quyền push/branch restrictions và audit trail của Bitbucket.
5. Xem các thay đổi trong diff và kết quả build/PR, tìm chỉ dấu ảnh hưởng.
6. Khi có khả năng credential bị lạm dụng, xử lý qua quy trình incident response; **không** tạo Username alias nhằm che dấu trường hợp chưa giải thích được.
7. Ghi nhận kết luận theo mức bằng chứng: `MAPPED`, `SIGNATURE_VERIFIED`, `PUSHER_CONFIRMED` là ba kết luận khác nhau.

## 12. Tình huống thực tế: tác giả cũ và chữ ký chưa xác minh

Giả sử nhóm di chuyển `payment-api` từ GitLab sang Bitbucket Cloud. Trong Commits:

```text
Commit: 1234abcd...        Branch: main
Author: Mai Tran <mai@old-domain.example>
Bitbucket author: Unknown user
Signature: Unverified
PR linked: #42 (migrated work, recreated on Bitbucket)
```

Thông tin ban đầu chưa đủ để biết ai đã push hoặc có giả mạo. Cách điều tra:

1. Xem raw commit để xác nhận email tác giả là `mai@old-domain.example`.
2. Hỏi Mai liệu đây có phải email do Mai kiểm soát lúc tạo commit không; đối chiếu bằng chứng migration.
3. Nếu còn quyền kiểm soát email, Mai thêm email vào **Email aliases** và xác minh. Nếu không, repo admin có thể gắn **Username aliases** sau khi có bằng chứng phù hợp.
4. Vì Unverified, kiểm tra loại chữ ký (GPG/SSH), fingerprint và public key có đăng ký vào đúng tài khoản Bitbucket hay không.
5. Dùng `git log --show-signature` trên bản clone tin cậy. Nếu khóa không còn hoặc đã bị thu hồi, ghi rõ giới hạn xác minh; không tự sửa giả tạo cho dấu xanh.
6. Kiểm tra PR hiện tại về code review và build status. Việc commit cũ được map không chuyển theo lịch sử review ở dịch vụ nguồn.
7. Thống nhất chính sách ký cho **các commit mới** của nhóm, thử nghiệm trước khi bật require signed commits diện rộng.

**Kết luận hợp lý:** ánh xạ tác giả và xác minh chữ ký là **hai nhiệm vụ riêng**. Có thể xử lý “Unknown user” mà chữ ký vẫn Unverified; hoặc xác minh chữ ký trên local mà giao diện vẫn chưa gắn đúng Bitbucket account.

## 13. Bài thực hành có kiểm soát

### Bài A — Đọc commit, không thay đổi repository

Trên một repository bạn có quyền xem:

1. Chọn một commit SHA trong **Commits**.
2. Ghi `author`, `committer` và thông điệp bằng giao diện hoặc lệnh Git.
3. Kiểm tra avatar/link tác giả có dẫn tới tài khoản Bitbucket hay hiển thị Unknown.
4. Xem trạng thái chữ ký `Verified`, `Unverified` hoặc `No Signature` nếu giao diện có.
5. Giải thích tại sao trạng thái mapping không đủ kết luận credential nào đã push.

Được phép báo cáo commit SHA và trạng thái kiểm tra; tránh sao chép token, dữ liệu nhạy cảm hoặc thông tin cá nhân ngoài phạm vi bài tập.

### Bài B — Thiết lập Git identity và ký một commit thử nghiệm

Chọn **repository sandbox** do bạn sở hữu hoặc được giao:

1. Kiểm tra `git config --local user.name` và `user.email`.
2. Đặt email đã xác minh với Bitbucket, bằng cấu hình repo-local.
3. Tạo key ký GPG hoặc SSH riêng cho thực hành; đăng ký **public key** theo hướng dẫn.
4. Sửa một dòng trong `README.md`, tạo commit có chữ ký `git commit -S`.
5. Xem `git log -1 --show-signature` tại máy; cấu hình local trust tương ứng nếu dùng SSH.
6. Push branch thử nghiệm nếu có quyền, kiểm tra trạng thái chữ ký trong Commits.
7. Mở PR thực hành, đối chiếu author, committer, signer, pusher và người review; không merge nếu repo sandbox có chính sách yêu cầu thêm người kiểm tra.

Không tạo hoặc xuất **private key** vào mã nguồn; không bật enforcement ở repository sản xuất để thực hiện bài tập.

### Bài C — Phân tích một tình huống lỗi

Bạn thấy ba commit:

| Commit | Mapping | Chữ ký | Yêu cầu |
| --- | --- | --- | --- |
| A | `Unknown user` | `No Signature` | Tìm nguyên nhân mapping và đề xuất xử lý |
| B | `Mai Tran` | `Unverified` | Nêu các kiểm tra với email và public key |
| C | `Mai Tran` | `Verified` | Giải thích bằng chứng có và bằng chứng còn thiếu |

**Đáp án gợi ý:**

- **A:** đọc raw author email; kiểm tra Git config, email aliases; không coi “unknown” là không có quyền push.
- **B:** email đã map nhưng chữ ký chưa qua xác minh; kiểm tra loại GPG/SSH, key, fingerprint, email và trạng thái đăng ký.
- **C:** đã có tín hiệu cryptographic verification; vẫn cần xác minh quyền pusher, diff, PR review và CI theo chính sách nhóm.

### Câu hỏi tự đánh giá

1. `author` và `committer` khác nhau khi nào?
2. Vì sao một commit có thể do bot push dù avatar tác giả là developer?
3. Git `user.email` cần điều kiện gì để Bitbucket ánh xạ vào tài khoản?
4. Username aliases có sửa SHA hoặc trường author trong lịch sử Git không?
5. Chữ ký `Verified` có chứng minh code đã qua test và review chưa?
6. Tại sao GPG/SSH signing cần public key đăng ký và email phù hợp?
7. Khi máy local báo SSH signature không xác minh được, file nào cần kiểm tra?
8. Require signed commits có tự ký lại các commit lịch sử không?
9. Vì sao merge commit tạo bởi Bitbucket cần xét tùy chọn signed system commits?
10. Khi muốn sửa email trên commit đã push, rủi ro của amend/rebase là gì?

**Tiêu chí hoàn thành:** Người học phân biệt được metadata Git với tài khoản/credential; tìm được nguyên nhân Unknown user; xác minh một chữ ký trên commit thử nghiệm; biết giới hạn của Verified và áp dụng đúng quy trình review/merge của Bitbucket Cloud.

## 14. Tài liệu tham khảo chính thức

Tài liệu của Atlassian về **Bitbucket Cloud**:

- [Configure your DVCS username for commits](https://support.atlassian.com/bitbucket-cloud/docs/configure-your-dvcs-username-for-commits/)
- [Set email aliases](https://support.atlassian.com/bitbucket-cloud/docs/set-email-aliases/)
- [Git commits from unknown users in Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/kb/git-commits-from-unknown-users-in-bitbucket-cloud)
- [Map existing commits to username aliases](https://support.atlassian.com/bitbucket-cloud/docs/map-existing-commits-to-username-aliases/)
- [Use GPG keys to sign commits](https://support.atlassian.com/bitbucket-cloud/docs/use-gpg-keys-to-sign-commits/)
- [Use SSH keys to sign commits](https://support.atlassian.com/bitbucket-cloud/docs/use-ssh-keys-to-sign-commits/)
- [Require signed commits for a repository](https://support.atlassian.com/bitbucket-cloud/docs/require-signed-commits)
- [Require signed commits for a project](https://support.atlassian.com/bitbucket-cloud/docs/require-signed-commits-for-a-project/)
- [Signed system commits](https://support.atlassian.com/bitbucket-cloud/docs/signed-system-commits/)
- [Git show documentation](https://git-scm.com/docs/git-show)
- [Git verify-commit documentation](https://git-scm.com/docs/git-verify-commit)
- [Git config documentation](https://git-scm.com/docs/git-config)

> **Ghi nhớ:** Username aliases phục vụ **liên kết danh tính hiển thị**; chữ ký GPG/SSH giúp kiểm tra **tính toàn vẹn và khóa ký**; quyền Git/branch restrictions kiểm soát **ai được push**; PR và CI kiểm soát **chất lượng thay đổi**. Khi có sự khác biệt giữa các lớp, điều tra từng lớp bằng bằng chứng thay vì suy luận từ một biểu tượng trên giao diện.
