# Ký commit bằng GPG hoặc SSH và kiểm tra dấu xác minh

## 1. Mục tiêu, phạm vi và tình huống thực tế

Trong **Bitbucket Cloud**, nhiều thành viên cùng làm việc trên một repository Git: tạo branch, commit, mở pull request (PR), code review, chạy Bitbucket Pipelines và merge để phát hành. Một commit hiển thị `Author: Linh <linh@example.com>` chưa đủ chứng minh **Linh thật sự là người ký duyệt nội dung đó**: tên và email author của Git là metadata do người tạo commit có thể tự cấu hình.

**Git commit signing** cho phép người có private key dùng **GPG/OpenPGP** hoặc **SSH** tạo chữ ký số trên nội dung commit. Người nhận kiểm tra chữ ký với **public key** và chính sách tin cậy tương ứng. Bitbucket Cloud có thể hiển thị trạng thái **Verified**, **Unverified** hoặc **No Signature** cho commit theo cơ chế xác minh của nền tảng. Điều này giúp phát hiện commit không mang chữ ký hợp lệ, nhưng **không thay thế** kiểm soát truy cập, bảo vệ private key, review mã, merge checks hoặc test CI.

Bài thuộc chương **Bảo mật** của module **COLLABORATION_BITBUCKET**: cộng tác qua workspace/repository, phân quyền, branch, pull request, code review, merge checks, Bitbucket Pipelines, webhook và runner; đồng thời quản lý thay đổi và phát hành theo nhóm.

Sau bài học, bạn có thể:

1. Giải thích chữ ký commit bảo vệ **điều gì** và không chứng minh được điều gì về danh tính người viết mã.
2. Phân biệt **Git author/committer**, **tài khoản đã push**, **key dùng để ký** và **người đã approve PR**.
3. Thiết lập **GPG signing**: tạo key, thêm **public key** vào Bitbucket, cấu hình Git, ký commit và kiểm chứng.
4. Thiết lập **SSH signing** với Git **2.34 trở lên**: key cá nhân, `gpg.format ssh`, `user.signingkey` và `allowedSignersFile`.
5. Kiểm tra chữ ký bằng `git log --show-signature`, `git verify-commit` và quan sát trạng thái trên trang commit Bitbucket.
6. Phân biệt **Verified**, **Unverified** và **No Signature**, biết vì sao máy local và Bitbucket có thể hiển thị khác nhau.
7. Hiểu giới hạn signed commits của **commit tạo qua CLI**, tác động của **web edits/merge strategies**, và tính năng **signed system commits**.
8. Hiểu tùy chọn **Require verified signature on pushed commits** của Bitbucket Cloud **Premium** ở workspace/project/repository.
9. Kiểm soát signing key khi chuyển máy, đổi email, đổi branch, rebase/cherry-pick, làm CI/bot và khi key bị mất/lộ.
10. Thực hành trong repository thử nghiệm, thu thập **commit SHA + loại chữ ký + kết quả local/UI** mà không chia sẻ private key.

> **Phạm vi:** Các bước giao diện dựa trên **Bitbucket Cloud** theo tài liệu Atlassian, không áp dụng nguyên xi cho Bitbucket Data Center. Ví dụ tên, email và đường dẫn đều giả định; thay bằng tài khoản đã xác minh của bạn. Không tạo/push commit vào repository production hay thay chính sách Premium khi chưa có quyền và phê duyệt. Bài tập có thể hoàn thành chỉ bằng **repository Git local**, ghi rõ `NOT RUN` cho bước xem Bitbucket UI nếu không có repo lab.

## 2. Chữ ký commit thực chất là gì?

### 2.1. Đường đi từ commit tới dấu xác minh

~~~mermaid
flowchart TD
    WORK["Git staged changes"] --> COMMIT["Tạo Git commit có author, committer, tree, parents, message"]
    KEY["Private GPG / SSH signing key trên máy"] --> SIGN["Ký payload commit"]
    COMMIT --> SIGN
    SIGN --> OBJECT["Commit object chứa chữ ký + SHA tương ứng"]
    OBJECT --> PUSH["git push tới Bitbucket Cloud"]
    PUB["Public key đã gắn với tài khoản Bitbucket"] --> CHECK["Bitbucket đối chiếu signature, key, email và trạng thái"]
    PUSH --> CHECK
    CHECK --> RESULT{"Kết quả"}
    RESULT --> VERIFIED["Verified"]
    RESULT --> UNVERIFIED["Unverified"]
    RESULT --> UNSIGNED["No Signature"]
~~~

**Nguyên lý:** Private key ở **thiết bị của người ký** dùng tạo chữ ký; public key giúp bên khác kiểm tra. Thay đổi bất kỳ dữ liệu nào đã được ký — nội dung, metadata commit, message hoặc parents — có thể làm chữ ký hiện tại không còn phù hợp; Git thường phải **tạo commit object mới và ký lại**.

Chữ ký được gắn với **commit object cụ thể**, không phải một tuyên bố chung rằng “mọi mã trên branch này đã an toàn”. Khi branch tiến lên commit mới, hãy kiểm tra **đúng SHA** và toàn bộ commit được yêu cầu.

### 2.2. Chữ ký chứng minh và không chứng minh

| Nhận định | Chữ ký hợp lệ giúp gì? | Điều cần kiểm chứng riêng |
| --- | --- | --- |
| **Tính toàn vẹn commit** | Xác nhận commit data được ký không bị thay đổi so với chữ ký. | Repository history và source SHA được review/deploy. |
| **Kiểm soát signing key** | Cho thấy người/tiến trình có quyền dùng private key đã ký. | Ai quản lý key? Key có bị chiếm đoạt/chia sẻ không? |
| **Liên hệ tài khoản Bitbucket** | Nền tảng đối chiếu public key, email và account để gắn Verified. | Quy trình xác thực email/account/offboarding và key lifecycle. |
| **Người viết code thật** | Không thể kết luận chỉ từ chữ ký. | Review, Git audit, người đã commit và quy trình nhóm. |
| **Code không có lỗi bảo mật** | **Không chứng minh.** | Static/dynamic tests, dependency scanning, reviewer. |
| **Người có quyền merge đã đồng ý** | **Không chứng minh.** | PR approvals và merge checks. |
| **Artifact production chính xác** | **Không chứng minh.** | Artifact provenance, build job/SHA, deployment record. |

**Điểm cốt lõi:** “Verified” có nghĩa chữ ký đáp ứng quy tắc nền tảng cho **commit đó**, không có nghĩa nội dung commit đã được Bitbucket hoặc một AI review là đúng hoặc an toàn.

### 2.3. Git commit, tag, push và SSH authentication là bốn việc khác nhau

| Hoạt động | Cơ chế | Ví dụ |
| --- | --- | --- |
| **Tạo commit** | Git ghi author/committer và snapshot. | `git commit -m "..."`. |
| **Ký commit** | Git gọi OpenPGP hoặc SSH signing tool. | `git commit -S -m "..."`. |
| **Xác thực khi push** | SSH authentication key hoặc HTTPS credential chứng minh quyền thao tác remote. | `git push origin feature/x`. |
| **Ký tag** | Annotated tag có chữ ký riêng. | `git tag -s v1.2.0 -m "..."`. |

Một người có thể **push bằng HTTPS** nhưng **ký commit bằng SSH key**. Ngược lại, push qua `git@...` thành công **không đồng nghĩa commit đã ký**. Repository **access key SSH dùng cho tự động đọc mã** cũng không phải bằng chứng danh tính developer đang review.

Nguồn: [Atlassian — Use GPG keys to sign commits](https://support.atlassian.com/bitbucket-cloud/docs/use-gpg-keys-to-sign-commits/), [Use SSH keys to sign commits](https://support.atlassian.com/bitbucket-cloud/docs/use-ssh-keys-to-sign-commits/), [Git — git-commit](https://git-scm.com/docs/git-commit).

## 3. Bốn danh tính khác nhau cần xem khi điều tra

### 3.1. Author, committer, pusher, signer

Giả sử commit chứa:

~~~text
Author:    Lan <lan@example.com>
Committer: Minh <minh@example.com>
Pushed by: ci-publisher (identity được Bitbucket xác thực khi push)
Signed by: Key fingerprint ABCD... (liên kết với một account)
Reviewed by: Alice (approval trên PR)
~~~

Các trường này **không bắt buộc cùng một người**:

- **Author**: người được ghi là tác giả thay đổi, có thể được Git thiết lập theo metadata; không dùng để xác thực `git push`.
- **Committer**: người/tiến trình thực sự tạo commit object hiện tại; khi rebase/cherry-pick, thường khác author ban đầu.
- **Pusher**: identity được hệ thống remote xác thực cho thao tác push. SSH/HTTPS credential và branch restrictions tác động tại đây.
- **Signer**: private key được dùng tạo chữ ký. Key có thể thuộc người, bot hoặc dịch vụ.
- **Reviewer**: người được phép approve/reject PR sau khi xem diff và tests; không suy từ chữ ký.

Bitbucket có thể ánh xạ author email sang tài khoản hiển thị, nhưng **metadata email không phải authentication**. Một commit “Author = một đồng nghiệp” không đủ chứng minh đồng nghiệp đó đã tự tạo/chấp thuận commit. **Khi cần audit, thu thập cả SHA, signature/key identity, push event, PR approval và build records.**

### 3.2. Thiết kế identity và email khớp

Trong repo lab, hãy dùng **email đã được xác minh trên tài khoản Bitbucket**:

~~~bash
git config --local user.name "Nguyen Lan"
git config --local user.email "lan@example.com"
git config --local --get user.name
git config --local --get user.email
~~~

`--local` giới hạn cài đặt ở repository hiện hành. Khi lập nhiều tài khoản/workspaces, cách này giúp tránh vô tình ký bằng email công ty A khi commit cho tài khoản B.

**Không sử dụng email giả trong môi trường thật.** Email trong bài chỉ là ví dụ; hãy chọn email đang được Bitbucket ghi nhận/verify theo cơ chế account hiện hành. Có thể có email aliases; cần kiểm tra đúng account và policy của workspace.

### 3.3. Ma trận quyền để tránh suy sai về “Verified”

| Tình huống | Chữ ký có thể Verified? | Có được phép merge? |
| --- | --- | --- |
| Developer ký hợp lệ nhưng PR unit tests fail | **Có.** | Theo policy: **không** nếu required checks chưa đạt. |
| Reviewer approve PR nhưng commit unsigned | **Không ký.** | Bị chặn nếu repo/project/workspace yêu cầu verified signatures khi push. |
| Bot ký bằng signing key của bot | Có thể, nếu key/account phù hợp. | Bot không tự trở thành reviewer có thẩm quyền. |
| Attacker lấy được private key hợp lệ | Có thể tạo chữ ký có vẻ hợp lệ. | Cần revoke key, điều tra IAM/account và audit, không chỉ nhìn badge. |
| Commit được tạo bởi Bitbucket system khi system signing bật | Có thể được Bitbucket ký và hiển thị Verified. | Vẫn cần xem PR merge/approval/provenance. |

## 4. Chọn GPG hay SSH để ký commit?

| Tiêu chí | **GPG/OpenPGP** | **SSH signing** |
| --- | --- | --- |
| Công cụ nền | `gpg`/GnuPG, Git. | `ssh-keygen`/OpenSSH, Git **≥ 2.34**. |
| Khóa ký | OpenPGP secret key + public key. | SSH private key + public key (ví dụ Ed25519). |
| Cấu hình Git | `gpg.format openpgp`, `user.signingkey` fingerprint/ID. | `gpg.format ssh`, `user.signingkey` path public key/agent. |
| Public key đăng ký Bitbucket | **Personal Bitbucket settings → GPG keys**. | SSH public key ở **Personal settings/SSH keys**, theo hướng dẫn key cá nhân. |
| Xác minh local | GPG trust/keyring, `git verify-commit`. | `gpg.ssh.allowedSignersFile` và `git verify-commit`/`git log --show-signature`. |
| Quản lý key | GPG key expiry, subkeys, agent, passphrase. | SSH agent, `allowed_signers`, optional revocation KRL. |
| Phù hợp | Nhóm đã dùng OpenPGP ký artifacts/tags. | Nhóm dùng OpenSSH hiện đại, muốn ít loại công cụ. |
| Điều không tự có | Không thay reviewer/merge check. | Không thay quyền SSH push hay reviewer/merge check. |

**Bạn chỉ cần chọn một phương pháp** cho bài lab. Không bật đồng thời `gpg.format ssh` và kỳ vọng Git vẫn dùng GPG key ID của cấu hình OpenPGP. Đổi phương pháp cần thay **cả format và signing key** tương ứng.

Bitbucket Cloud hỗ trợ cả GPG và SSH commit signing. Theo hướng dẫn của Atlassian, **chữ ký người dùng của các commit được tạo/push qua Git CLI** là phạm vi xác minh trực tiếp của hai phương pháp. Với commit do web UI hoặc merge strategy tạo, xem riêng phần **signed system commits**; đừng mặc định mọi commit web đều unsigned trong mọi workspace/configuration.

Nguồn: [Atlassian — GPG signing](https://support.atlassian.com/bitbucket-cloud/docs/use-gpg-keys-to-sign-commits/), [SSH signing](https://support.atlassian.com/bitbucket-cloud/docs/use-ssh-keys-to-sign-commits/), [Git — git-config](https://git-scm.com/docs/git-config).

## 5. Chuẩn bị môi trường và kiểm tra cấu hình Git

### 5.1. Điều kiện trước khi ký

1. Có tài khoản **Bitbucket Cloud** và email đã được xác minh theo account policy.
2. Có Git CLI và quyền ghi **repository lab** nếu muốn xem dấu Verified trên remote.
3. Với **SSH signing**, Git **2.34 trở lên** và OpenSSH có `ssh-keygen`; với **GPG signing**, cài `gpg` và agent/pinentry phù hợp OS.
4. Chỉ tạo signing key trên máy/hardware token **được phép dùng và kiểm soát**.
5. Có thể bảo vệ private key bằng passphrase/keychain; không commit file key vào Git.
6. Repository lab không bật cấu hình production có thể khiến thao tác push thử nghiệm ảnh hưởng nhóm.
7. Nếu có chính sách **Require verified signature**, cần biết kết quả khi push unsigned sẽ bị từ chối.

### 5.2. Kiểm tra trước khi thay cấu hình

~~~bash
git --version
git status --short
git config --show-origin --get user.name
git config --show-origin --get user.email
git config --show-origin --get gpg.format
git config --show-origin --get user.signingkey
git config --show-origin --get commit.gpgsign
~~~

Một số `git config --get` **trả exit code 1 nếu chưa đặt**; đó không mặc định là lỗi. Lệnh `--show-origin` giúp biết giá trị đến từ **system/global/local/worktree** nào. Không nên ghi đè cấu hình global đang dùng cho nhiều công ty/repositories nếu chỉ làm bài lab.

### 5.3. Không nhầm cấu hình commit với remote authentication

~~~bash
git remote -v
git config --local user.email "lan@example.com"
~~~

Remote `https://...` hoặc `git@...` quyết định cách **push/clone**. `user.email` và `user.signingkey` quyết định metadata/khóa dùng khi **tạo commit**. Việc `ssh -T git@bitbucket.org` đăng nhập thành công (nếu dùng SSH transport) **không chứng minh ký commit đã hoạt động**.

## 6. Phương án A — Tạo và sử dụng GPG signing key

### 6.1. Kiểm tra và tạo OpenPGP key

Ví dụ chạy trên **máy cá nhân/lab được phép**:

~~~bash
gpg --version
gpg --list-secret-keys --keyid-format LONG

# Chỉ chạy nếu chưa có key được chấp thuận để ký:
gpg --full-generate-key
~~~

Trong trình hướng dẫn tạo key:

- Chọn loại thuật toán/độ dài theo chính sách tổ chức, ưu tiên thuật toán hiện đại được Bitbucket và GnuPG hỗ trợ.
- Dùng **tên/email gắn với tài khoản Bitbucket** đang học.
- Đặt **passphrase mạnh**, cài thời hạn hợp lý và xác định nơi lưu recovery backup được phê duyệt.
- Không dùng private key GPG của người khác hoặc chia sẻ secret subkey để “tiện”.

Sau đó:

~~~bash
gpg --list-secret-keys --keyid-format LONG
gpg --fingerprint "lan@example.com"
~~~

Kết quả ví dụ (giả định):

~~~text
sec   ed25519/1122334455667788 [SC]
      0123456789ABCDEF0123456789ABCDEF11223344
uid   Nguyen Lan <lan@example.com>
~~~

`0123...3344` là **public-key fingerprint giả**, không phải token hay thông tin dùng được để đăng nhập. Khi cấu hình thực, dùng **fingerprint đầy đủ** từ lệnh của máy bạn thay vì chuỗi trong bài.

### 6.2. Chỉ xuất **public key** để thêm lên Bitbucket

~~~bash
gpg --armor --export "0123456789ABCDEF0123456789ABCDEF11223344"
~~~

Lệnh `--export` (không có `--export-secret-keys`) in **public OpenPGP key** theo dạng ASCII armor:

~~~text
-----BEGIN PGP PUBLIC KEY BLOCK-----
... public key material ...
-----END PGP PUBLIC KEY BLOCK-----
~~~

Trong Bitbucket:

1. Mở **Settings → Personal Bitbucket settings**.
2. Vào **Security → GPG keys**.
3. Chọn **Add key**, có thể đặt tên dễ nhận diện.
4. Dán **toàn bộ public key** đã xuất bằng `gpg --armor --export`.
5. Lưu và kiểm tra key đã có trong danh sách.
6. Không dán **private key** hoặc khóa được xuất bằng `--export-secret-keys` vào Bitbucket, PR, Jira hay tài liệu.

**Ghi nhớ:** Thao tác đăng ký public key **không tự bật ký commit** trên máy. Bạn vẫn phải cấu hình Git chọn đúng key và thực sự ký commit.

### 6.3. Cấu hình Git để ký bằng GPG

Trên **đúng repository lab**:

~~~bash
git config --local user.name "Nguyen Lan"
git config --local user.email "lan@example.com"
git config --local gpg.format openpgp
git config --local user.signingkey "0123456789ABCDEF0123456789ABCDEF11223344"

# Có thể ký từng commit, hoặc bật mặc định cho riêng repo:
git config --local commit.gpgsign true
git config --local --get user.signingkey
~~~

Thay fingerprint giả bằng fingerprint GPG thực. Đặt `commit.gpgsign=true` khiến Git **tự cố ký commit** trong repo này. Nếu cấu hình ký sai, commit có thể fail thay vì âm thầm tạo commit unsigned — đây là tín hiệu cần sửa key/agent, không phải lý do xóa chính sách bảo mật.

Khi Git báo không tìm thấy `gpg`, kiểm tra đường dẫn cài đặt và `gpg.program` theo OS, không copy một đường dẫn của macOS sang Windows/Linux:

~~~bash
command -v gpg
git config --local gpg.program "$(command -v gpg)"
~~~

Ví dụ `command -v` dành cho shell kiểu Bash/zsh. Trên Windows PowerShell, tra đường dẫn `gpg.exe` bằng `Get-Command gpg` hoặc tài liệu Gpg4win; có thể cần pinentry integration. **Không áp dụng máy móc lệnh Unix trong PowerShell.**

### 6.4. Ký một commit và xác minh local

Trong branch lab đã tạo từ `main`:

~~~bash
git switch -c feature/LAB-501-gpg-signing
printf 'Learning signed commits\n' > signature-lab.txt
git add signature-lab.txt
git commit -S -m "docs: demonstrate signed commit with GPG"

git log -1 --show-signature
git verify-commit HEAD
git rev-parse HEAD
~~~

`-S` yêu cầu ký commit. Với GPG, agent có thể hỏi passphrase. Không ghi passphrase vào shell history, script hoặc `bitbucket-pipelines.yml`. `git verify-commit HEAD` kiểm tra chữ ký qua GPG key/trust store của máy; kết quả local **không đồng nghĩa** Bitbucket sẽ hiển thị Verified nếu public key chưa gắn đúng account hoặc email không khớp.

Nếu repo đã có branch `feature/LAB-501-gpg-signing`, dùng branch name khác trong lab. Các lệnh này **chỉ là ví dụ để tự thực hiện khi được phép**, không có commit nào được tạo trong quá trình soạn bài học.

Nguồn: [Atlassian — Use GPG keys to sign commits](https://support.atlassian.com/bitbucket-cloud/docs/use-gpg-keys-to-sign-commits/) và [Git — git-verify-commit](https://git-scm.com/docs/git-verify-commit).

## 7. Phương án B — Ký commit bằng SSH key

### 7.1. Điều kiện phiên bản và key riêng

Git hỗ trợ **SSH commit signature từ Git 2.34**. Bạn cần OpenSSH và một SSH private/public key pair trên máy được phê duyệt. Atlassian cho biết có thể dùng **SSH key đang dùng để xác thực Bitbucket** để ký; tuy nhiên với nhóm có chính sách tách trách nhiệm, nên dùng **key ký riêng** để rotation/revocation độc lập với đăng nhập Git.

Kiểm tra:

~~~bash
git --version
ssh -V
ssh-keygen -h 2>&1 | head -n 2
ls -al ~/.ssh
~~~

`ssh-keygen -h` không phải lệnh hiển thị version chuẩn của mọi OpenSSH; việc in help/lỗi có thể khác theo OS. Chỉ cần biết `ssh-keygen` có sẵn, và **Git ≥ 2.34**. Nếu đang trên Windows, dùng Git Bash hoặc PowerShell theo cú pháp tương ứng.

### 7.2. Tạo SSH signing key Ed25519

Trong shell POSIX/Git Bash, chọn **một tên file chưa tồn tại**:

~~~bash
ssh-keygen -t ed25519 \
  -C "lan@example.com" \
  -f "$HOME/.ssh/id_ed25519_bitbucket_signing"
~~~

Khi được hỏi, chọn **passphrase mạnh**. Kết quả gồm:

~~~text
~/.ssh/id_ed25519_bitbucket_signing      # PRIVATE: không chia sẻ
~/.ssh/id_ed25519_bitbucket_signing.pub  # PUBLIC: có thể đăng ký
~~~

Nếu SSH client/keychain/hardware token của tổ chức có yêu cầu thuật toán khác, dùng cấu hình được phê duyệt. Không tự đổi sang key type đã bị policy hạn chế chỉ để vượt lỗi.

### 7.3. Thêm SSH public key vào tài khoản Bitbucket

1. Kiểm tra public key:

~~~bash
cat "$HOME/.ssh/id_ed25519_bitbucket_signing.pub"
ssh-keygen -lf "$HOME/.ssh/id_ed25519_bitbucket_signing.pub"
~~~

2. Trong **Personal Bitbucket settings → SSH keys** của **tài khoản người ký**, chọn **Add key** theo giao diện hiện hành.
3. Dán **public key** ở file `.pub`; không dán private key, passphrase hay nội dung agent socket.
4. Lưu, kiểm tra key/fingerprint hoặc label theo chính sách.
5. Nếu muốn dùng **key khác** cho SSH transport/clone, giữ cấu hình `~/.ssh/config` riêng. Signing và authentication là hai vai trò khác nhau.

**Cẩn thận phạm vi:** Đưa public key vào **Repository access keys** hoặc **Workspace SSH keys** để clone/read tự động **không đồng nghĩa đăng ký nó làm key cá nhân của user để xác minh chữ ký**. Trong ngữ cảnh branch restrictions/push, Atlassian khuyến nghị key cá nhân để nhận diện user; hãy phân biệt với access key không gắn đúng identity.

### 7.4. Cấu hình Git ký bằng SSH

Trong repository lab, đặt:

~~~bash
git config --local user.name "Nguyen Lan"
git config --local user.email "lan@example.com"
git config --local gpg.format ssh
git config --local user.signingkey "$HOME/.ssh/id_ed25519_bitbucket_signing.pub"
git config --local commit.gpgsign true
~~~

Đây là lựa chọn **`user.signingkey` trỏ tới public key** theo tài liệu Git/Atlassian. Để Git ký được, **private key tương ứng** phải có trên host và được OpenSSH/`ssh-agent` truy cập theo cách hỗ trợ. Một số cấu hình có thể trỏ `user.signingkey` tới **private key path**, nhưng dùng public key + ssh-agent thường thuận tiện và tránh nhầm public/private khi xem Git config.

### 7.5. Nạp private key vào ssh-agent khi cần

Trong môi trường Unix/Git Bash có agent:

~~~bash
ssh-add "$HOME/.ssh/id_ed25519_bitbucket_signing"
ssh-add -l
~~~

Nếu agent chưa chạy, khởi động theo hướng dẫn chính thức của OS hoặc công cụ quản trị key (Windows OpenSSH agent, macOS Keychain, Git Bash agent). `ssh-add` nhận **private key file**, không nhận `.pub` để ký. Khi private key được mã hóa bằng passphrase, agent có thể yêu cầu mở khóa; **không in passphrase**.

### 7.6. Đăng ký `allowed_signers` để xác minh SSH **trên máy local**

Đây là bước thường bị bỏ sót. Git local cần biết **public key nào được tin cậy và gắn với principal nào** để đánh giá một SSH signature.

Trong shell POSIX:

~~~bash
mkdir -p "$HOME/.ssh"
printf '%s %s\n' \
  "lan@example.com" \
  "$(cat "$HOME/.ssh/id_ed25519_bitbucket_signing.pub")" \
  > "$HOME/.ssh/allowed_signers"

chmod 600 "$HOME/.ssh/allowed_signers"
git config --local gpg.ssh.allowedSignersFile "$HOME/.ssh/allowed_signers"
~~~

Định dạng mỗi dòng là:

~~~text
principal1@example.com ssh-ed25519 AAAAC3Nza... public-key-comment
~~~

**Quan trọng:**

- `allowed_signers` chứa **public keys**, không private keys, không access tokens.
- Trong ví dụ, `lan@example.com` là principal tương ứng người ký được nhóm tin cậy. Có thể đưa nhiều principal/public keys đã xác minh theo policy.
- **Tự thêm một key vào allowed_signers không chứng minh key đó thuộc đúng người trong thực tế**; người kiểm tra phải đối chiếu fingerprint/owner qua kênh được tin cậy.
- Bitbucket **tự có cơ chế xác minh platform** và không dùng file `allowed_signers` của laptop bạn. Do đó local verify PASS vẫn có thể đi kèm Bitbucket UI Unverified.
- Với repo nhiều người, quản trị viên có thể phát hành allowed-signers trust store được kiểm tra; không lấy file tùy ý từ một PR chưa được duyệt rồi coi là nguồn tin cậy.

Git cũng hỗ trợ `gpg.ssh.revocationFile` chứa danh sách key bị thu hồi/KRL và các tùy chọn thời hạn trong allowed_signers theo OpenSSH; không tự tạo trust file có quyền rộng cho một bài lab.

### 7.7. Tạo commit ký SSH và kiểm chứng

~~~bash
git switch -c feature/LAB-502-ssh-signing
printf 'Learning SSH signed commits\n' > signature-lab.txt
git add signature-lab.txt
git commit -S -m "docs: demonstrate signed commit with SSH"

git log -1 --show-signature
git verify-commit HEAD
git rev-parse HEAD
~~~

Trên máy đã cấu hình đúng `allowedSignersFile`, `git log --show-signature` thường hiển thị một thông báo **Good "git" signature** và principal/key tương ứng. Nếu không có allowed-signers trust mapping, Git có thể báo không tìm thấy principals hoặc signature không được trust, **dù commit object thực sự chứa SSH signature**.

Nếu commit fail vì không tìm được private key, hãy xem `ssh-agent`, `ssh-add -l`, `user.signingkey` và quyền file trước khi thử lại. Không thay `commit.gpgsign=false` để lách nếu chính sách yêu cầu verified signatures.

Nguồn: [Atlassian — Use SSH keys to sign commits](https://support.atlassian.com/bitbucket-cloud/docs/use-ssh-keys-to-sign-commits/), [Git — git-config / allowedSignersFile](https://git-scm.com/docs/git-config), [Git — git-verify-commit](https://git-scm.com/docs/git-verify-commit).

## 8. Bật ký mặc định và quản lý nhiều tài khoản

### 8.1. Ký từng commit hay mọi commit?

| Lựa chọn | Cấu hình | Phù hợp |
| --- | --- | --- |
| **Chỉ ký khi yêu cầu** | `git commit -S`. | Lab/đội đang chuyển đổi. Dễ quên `-S`. |
| **Mặc định ký trong một repo** | `git config --local commit.gpgsign true`. | Dự án có chính sách rõ về key và CI. |
| **Mặc định ký trên toàn máy** | `git config --global commit.gpgsign true`. | Chỉ khi một identity/key phù hợp mọi repo và đã thử kỹ. |
| **Ký tag khi tạo release** | `git tag -s ...`. | Xác minh mốc release bên cạnh các commits. |

**Không bật global mù quáng:** Developer dùng nhiều tài khoản/khóa/công ty có thể vô tình ký repo cá nhân bằng key doanh nghiệp hoặc ngược lại. Ưu tiên `--local` khi huấn luyện.

### 8.2. Chuyển GPG sang SSH hoặc ngược lại

Từ GPG sang SSH trong repo:

~~~bash
git config --local gpg.format ssh
git config --local user.signingkey "$HOME/.ssh/id_ed25519_bitbucket_signing.pub"
git config --local gpg.ssh.allowedSignersFile "$HOME/.ssh/allowed_signers"
~~~

Từ SSH về GPG:

~~~bash
git config --local gpg.format openpgp
git config --local user.signingkey "GPG_FINGERPRINT_FROM_YOUR_KEYRING"
~~~

Hai ví dụ **là lựa chọn loại trừ**, không thực hiện liền nhau trừ khi thật sự muốn chuyển phương pháp. `GPG_FINGERPRINT_FROM_YOUR_KEYRING` phải được thay bằng key thật, không phải literal hợp lệ.

### 8.3. Cấu hình từ nhiều cấp

~~~bash
git config --show-origin --get-regexp '^(user|gpg|commit)[.]'
git config --local --get gpg.format
git config --local --get user.signingkey
~~~

Lệnh đầu có thể hiển thị nhiều thông tin cấu hình. Nó thường **không in private key material**, nhưng không nên đính kèm toàn bộ config vào ticket công khai nếu team có custom settings/paths chứa metadata nhạy cảm. Nếu `includeIf` hoặc worktree config đang dùng, kiểm tra nguồn hiệu lực trước khi kết luận Git chọn sai key.

### 8.4. Ký tag phát hành

~~~bash
git tag -s v0.1.0 -m "Signed lab release v0.1.0"
git verify-tag v0.1.0
git show --show-signature --no-patch v0.1.0
~~~

`git tag -s` tạo **annotated signed tag**; **lightweight tag** (ví dụ `git tag v0.1.0` không có `-s`) không mang chữ ký tag riêng. Một **tag được ký** không tự chứng minh mọi commit trong history cũng đã được ký. Nếu quy trình release yêu cầu cả hai, kiểm tra **tag signature và tập commit liên quan**.

Muốn dùng `git verify-tag` với SSH signing, Git và allowed-signers trust store phải được cấu hình phù hợp. Nếu phát hành đã tạo tag `v0.1.0`, **không di chuyển tag đã công bố** chỉ để chạy lại lab.

Nguồn: [Git — git-tag](https://git-scm.com/docs/git-tag), [Git — git-verify-tag](https://git-scm.com/docs/git-verify-tag).

## 9. Kiểm tra chữ ký ở local: có signature khác với được tin cậy

### 9.1. Xác minh commit chính xác theo SHA

Các lệnh an toàn để **đọc**, không tạo commit hay thay đổi lịch sử:

~~~bash
git log -1 --show-signature
git log --show-signature --oneline -5
git verify-commit HEAD
git show --show-signature --no-patch HEAD
git rev-parse HEAD
~~~

**Không dùng mỗi `git log --oneline` để suy commit đã ký**: output đó thường chỉ cho thấy subject và short SHA. Với pipeline/review quan trọng, lưu **full SHA**, tool version và kết quả kiểm chứng.

`git verify-commit` xác minh chữ ký nhúng trong commit object, nhưng **có cần thêm trust store hay không tùy format**:

| Cách ký | Thành phần để verify local | Nếu thiếu |
| --- | --- | --- |
| **GPG** | Public key trong GPG keyring, trust/expiry/revocation theo GnuPG. | Có thể báo không có public key/unknown trust, dù commit chứa chữ ký. |
| **SSH** | Git ≥ 2.34 và `gpg.ssh.allowedSignersFile` chỉ đến public key/principal đáng tin. | Có thể báo không tìm thấy principal hoặc signature chưa được trust. |

Kết quả **PASS** trên một laptop chỉ phản ánh trust store của laptop đó. Người có thể tự sửa `allowed_signers` hay import key bất kỳ vào keyring thì không thể dùng kết quả riêng của họ như **bằng chứng duy nhất** cho release cần phê duyệt độc lập.

### 9.2. Kiểm tra commit object có mang chữ ký hay không

~~~bash
git cat-file -p HEAD
~~~

Commit object có thể chứa vùng `gpgsig` (hoặc cấu trúc tương ứng) mô tả chữ ký. Nhưng **nhìn thấy `gpgsig` không có nghĩa chữ ký hợp lệ**: phải thực hiện `git verify-commit` hoặc công cụ kiểm chứng của nền tảng. Tránh copy nguyên raw commit vào ticket công khai khi message/metadata có thông tin nội bộ.

Ví dụ chẩn đoán:

~~~text
Case A: commit không có vùng chữ ký
  → UNSIGNED; cần ký một commit mới nếu chính sách yêu cầu.

Case B: có chữ ký, local không tìm thấy public key
  → KEY/TRUST CONFIGURATION; chưa kết luận người ký giả mạo.

Case C: có chữ ký, tool báo bad signature
  → INVALID; điều tra dữ liệu/format/key/rewrite, không bypass.

Case D: local verify PASS nhưng Bitbucket Unverified
  → Có thể key/account/email mismatch hoặc key đã thu hồi trên Bitbucket.
~~~

### 9.3. Kiểm tra một dải commit thay vì chỉ HEAD

Nếu PR chứa 5 commits, chỉ `git verify-commit HEAD` không xác nhận 4 commits trước đó. Trong repo đã fetch đầy đủ:

~~~bash
git log --format='%H %s' origin/main..HEAD
git log --show-signature origin/main..HEAD
~~~

`origin/main..HEAD` là ví dụ cho **source commits chưa có trong nhánh đích theo lịch sử Git local**. Nó không phải công thức bảo đảm thu được “mọi commit cần xét” khi lịch sử bị rebase, nhánh đích mới đổi, PR pipeline mô phỏng merge hoặc base reference chưa fetch. Reviewer cần lấy **đúng base/head SHA** của PR đang được kiểm tra và cập nhật Git refs trước khi kết luận.

Nếu muốn một gate tự động `git verify-commit` cho mọi SHA:

~~~bash
# Chỉ dùng khi local đã có GPG keyring hoặc allowed_signers trust store hợp lệ.
for sha in $(git rev-list origin/main..HEAD); do
  git verify-commit "$sha" || exit 1
done
~~~

Đoạn script là **ví dụ thuật toán** cho repo lab POSIX shell và refs đã fetch, **không phải Bitbucket Pipelines YAML dùng trực tiếp trong mọi PR**. Khi dùng CI thật, phải xác định đúng SHA range, merge strategy, trust store và cách xử lý commits hệ thống.

### 9.4. Phân biệt chữ ký của commit và chữ ký của tag

~~~bash
git verify-commit HEAD
git verify-tag v0.1.0
~~~

Hai lệnh xác minh **đối tượng khác nhau**. Một release có thể chứa tag hợp lệ nhưng commit mà tag trỏ đến không có chữ ký, hoặc ngược lại. Nếu policy yêu cầu “verified release provenance”, cần định nghĩa rõ có cần **signed commit, signed tag, build attestation, artifact checksum/signature** và người duyệt hay không.

Nguồn: [Git — git-verify-commit](https://git-scm.com/docs/git-verify-commit), [git-verify-tag](https://git-scm.com/docs/git-verify-tag) và [Git — git-rev-list](https://git-scm.com/docs/git-rev-list).

## 10. Kiểm tra dấu xác minh trong giao diện Bitbucket Cloud

### 10.1. Cách kiểm tra sau khi push

Với một commit **được tạo/ký trên máy và push từ CLI**:

1. Xác minh `git verify-commit HEAD` đạt trên máy có trust store đúng.
2. Dùng `git rev-parse HEAD` lưu full SHA.
3. Push **branch lab được phép**:

~~~bash
git push -u origin feature/LAB-501-gpg-signing
~~~

4. Mở repository Bitbucket Cloud → **Commits** hoặc tab **Commits** của PR.
5. Tìm commit theo **SHA**, mở trang chi tiết.
6. Quan sát **biểu tượng/trạng thái chữ ký** mà Bitbucket hiển thị; nếu có chi tiết signer/key, đối chiếu với tài khoản và public key đã đăng ký.
7. Ghi lại **trạng thái thực tế**, không chỉ ảnh chụp trang PR chung. Khi UI không hiện như kỳ vọng, xem Bitbucket GPG/SSH signing docs và account email/key settings.

Trong SSH lab, thay branch push bằng `feature/LAB-502-ssh-signing`. Không push nhánh GPG từ ví dụ nếu bạn vừa chuyển repo sang SSH và chưa tạo branch GPG thực tế; mỗi ví dụ là **phương án độc lập**.

### 10.2. Ba trạng thái chữ ký

| Trạng thái trên Bitbucket | Ý nghĩa theo tài liệu Atlassian | Hành động |
| --- | --- | --- |
| **Verified** | Người ký/key được nền tảng tin cậy, signature được xác minh theo quy tắc. | Xác nhận đúng SHA, loại key, PR review và CI; không coi là bảo đảm code an toàn. |
| **Unverified** | Có chữ ký, nhưng Bitbucket không xác minh thành công. | Rà soát email/account mismatch, public key chưa upload, key không hỗ trợ/không hợp lệ/đã bị thu hồi. |
| **No Signature** | Commit không có chữ ký được ghi nhận. | Xem commit có được tạo trước khi ký, qua web UI hoặc merge strategy không; kiểm tra signed system commits. |

**Với cả GPG và SSH**, Atlassian liệt kê các nguyên nhân Unverified phổ biến: **email không khớp**, **key dùng ký chưa được thêm vào tài khoản Bitbucket**, hoặc **key không hợp lệ/không hỗ trợ/đã xóa/thu hồi**.

**No Signature không luôn đồng nghĩa nhân viên đã “tắt signing”:** Commit trước khi áp dụng signing, commit chỉnh file trực tiếp trên Bitbucket web và một số merge strategies có thể không mang chữ ký user. Nếu **signed system commits** được bật, Bitbucket có thể **tự tạo chữ ký hệ thống** cho những commit do nó tạo. Phải phân biệt **chữ ký người dùng** và **chữ ký nền tảng**.

### 10.3. Dấu Verified không thay phân tích source

Giả sử commit `A` được Verified, reviewer xem code và approve. Developer rebase tạo commit `B` (SHA khác). `A` vẫn có thể Verified, nhưng **không chứng minh B đã được ký hoặc review**. Với một PR sau force push, phải đối chiếu:

~~~text
PR source SHA tại lúc review: ...
PR source SHA hiện tại: ...
Signer/status của các commits hiện tại: ...
Required Pipelines build status trên latest SHA: ...
Reviewer approval có còn hợp lệ sau thay đổi không: ...
Merge policy có thực sự chặn khi thiếu điều kiện không: ...
~~~

Nhóm không được dùng một screenshot Verified của `A` làm bằng chứng cho release build trên `B`.

### 10.4. Khi local Verified nhưng Bitbucket Unverified

Với **GPG**, máy local có thể có public key được import nên `git verify-commit` thành công, nhưng Bitbucket vẫn chưa biết public key đó thuộc account nào. Với **SSH**, local `allowed_signers` có thể tin key do người dùng tự thêm, trong khi Bitbucket cần public key/account/email mapping riêng. Vì vậy:

1. So SHA local và remote.
2. Kiểm tra `git config user.email`/author/committer email tương ứng.
3. Kiểm tra public key ở **đúng personal Bitbucket account**.
4. Kiểm tra fingerprint thực trên máy và account, trạng thái key/expiry/revocation.
5. Xem commit có thực sự mang signature không bằng `git verify-commit`/`git cat-file -p`.
6. Không “sửa” bằng cách cấp admin hoặc tắt require signed commits.

Nguồn: [Atlassian — GPG signature statuses](https://support.atlassian.com/bitbucket-cloud/docs/use-gpg-keys-to-sign-commits/), [SSH signature statuses](https://support.atlassian.com/bitbucket-cloud/docs/use-ssh-keys-to-sign-commits/) và [Git commits from unknown users](https://support.atlassian.com/bitbucket-cloud/kb/git-commits-from-unknown-users-in-bitbucket-cloud/).

## 11. Signed system commits: commit do chính Bitbucket tạo

### 11.1. Vì sao có chữ ký “Bitbucket system”?

Bitbucket Cloud có thể tự tạo một số commit khi:

- Merge PR theo một chiến lược tạo commit ở phía nền tảng.
- Chỉnh sửa file qua giao diện web.
- Chấp nhận code suggestion trong comment.

Nếu workspace admin bật **Automatically sign commits made through Bitbucket**, hệ thống ký các commit này bằng **GPG key hệ thống** của Bitbucket và chúng có thể hiển thị **Verified**. Điều đó **khác** với chữ ký GPG/SSH của developer đã đăng ký ở tài khoản cá nhân.

**Nhận định đúng:** Một system-signed merge commit xác minh **commit được Bitbucket tạo** theo quy tắc hệ thống, không chứng minh người đề xuất code ban đầu đã ký mọi commit trong PR.

### 11.2. Cấu hình tại workspace khi được cho phép

Theo Atlassian:

1. Người có **Workspace admin** vào **Workspace settings**.
2. Tìm khu vực **Signed commits**.
3. Bật **Automatically sign commits made through Bitbucket** nếu tính năng hiện có và chính sách nhóm yêu cầu.
4. Lưu cấu hình bằng **Update workspace**.
5. Thử một merge/web edit **trên repo lab**, so trạng thái chữ ký với commit hệ thống thực tế.

Không bật/tắt trên workspace công ty chỉ để làm bài. Nếu UI/plan không có chức năng, ghi **NOT RUN** và tham khảo entitlement/settings thực tế.

### 11.3. Xác minh chữ ký hệ thống trên máy local

Atlassian công bố endpoint để lấy **Bitbucket workspace system GPG public key**:

~~~text
https://api.bitbucket.org/2.0/workspaces/{workspace}/settings/gpg/public-key/
~~~

Người kiểm tra có thể dùng public key từ endpoint chính thức, đối chiếu fingerprint/issuer qua kênh đáng tin và import vào **GPG keyring được quản lý** để verify commit do hệ thống ký. Không coi tải một public key từ URL giả mạo hoặc từ một PR comment là bằng chứng key hợp pháp.

**Không có private key trong endpoint này.** Đó là public key phục vụ xác minh, không phải GPG token của người dùng.

### 11.4. Merge strategy tương tác với chính sách chữ ký

Atlassian nêu giới hạn khi bật **Automatically sign commits made through Bitbucket** đồng thời với chế độ **Require verified signature on all commits pushed from outside Bitbucket**: các chiến lược **Rebase Fast-Forward** và **Rebase merge** không được hỗ trợ trong cấu hình được mô tả. Khi nhóm dùng rebase để giữ history tuyến tính, phải thử trên repo lab và **thống nhất merge strategy trước khi bật enforcement**.

Không tự sửa main branch history/merge strategy để qua một gate bị fail. Cần owner repository xác định cách xử lý rewrite/merge commits và yêu cầu compliance.

Nguồn: [Atlassian — Signed system commits and requiring signed commits](https://support.atlassian.com/bitbucket-cloud/docs/signed-system-commits/).

## 12. Bắt buộc verified signatures trong Bitbucket Cloud Premium

### 12.1. Ba phạm vi enforcement

Theo tài liệu hiện hành, **Require verified signature for pushed commits** là tính năng của **Bitbucket Cloud Premium** do admin được phân quyền cấu hình. Có thể áp dụng ở:

| Cấp | Chủ thể quản trị | Ý nghĩa |
| --- | --- | --- |
| **Workspace** | Workspace admin. | Đặt chính sách với commits push từ bên ngoài Bitbucket theo phạm vi workspace. |
| **Project** | Project admin. | Yêu cầu verified signatures cho commits được push vào repos trong project. |
| **Repository** | Repository admin. | Yêu cầu verified signatures cho commits được push vào repo cụ thể. |

**Kiểm tra entitlement và chính sách chồng nhau** trước khi thay đổi. Một người có thể không thấy option trong UI vì gói/role không phù hợp. Không suy mọi Standard/Free workspace đều có server-side requirement giống Premium.

### 12.2. Hướng cấu hình tại repository

Với **repository lab** và quyền Admin hợp lệ:

1. Mở repository → **Repository settings**.
2. Chọn **General → Repository details → Advanced**.
3. Tìm phần **Signed commits**.
4. Bật **Require all commits to have a verified signature** nếu được phê duyệt.
5. Lưu và **thử trên nhánh lab** với commit GPG/SSH đã ký hợp lệ.
6. Thử một commit **unsigned giả lập** trong một local branch khác nếu được người quản trị cho phép; xác minh push bị remote từ chối.
7. Kiểm tra thêm PR merges, web edits, bot commits và signed system commits. Đừng bật enforcement mà chưa tính tới các nguồn commit tự động.

**Cần nhớ:** Policy này kiểm tra **khi push** — không tự retroactively ký hoặc xóa **historical commits** đã có trước khi bật. Nếu một push chứa nhiều commits, các commits thuộc push cần thỏa điều kiện, không chỉ HEAD. Một signed tip không cứu được commits unsigned nằm trước trong cùng thay đổi lịch sử nếu policy xét chúng.

### 12.3. Ví dụ phản hồi khi push bị chặn

~~~text
remote: Commit signature verification failed
! [remote rejected] feature/example -> feature/example (pre-receive hook declined)
error: failed to push some refs
~~~

**Đọc đúng lỗi:** Nhánh có thể chứa commit **chưa ký hoặc signature không được Bitbucket xác minh**, không nhất thiết người push thiếu Write permission. Nếu chưa kiểm tra lịch sử, không kết luận lỗi do Git server/SSH transport.

### 12.4. Phải phối hợp với các biện pháp khác

| Kiểm soát | Chặn điều gì? | Không chặn điều gì? |
| --- | --- | --- |
| **Require verified signatures** | Commits được push mà thiếu chữ ký verified theo policy. | Bug/secret/logic xấu trong commit được ký hợp lệ. |
| **Branch restrictions** | Push/merge trái quyền lên nhánh quan trọng. | Người có quyền vẫn có thể ký code kém chất lượng. |
| **PR approvals / merge checks** | Merge khi thiếu review/tests/conditions đã cấu hình. | Chiếm private signing key hoặc dữ liệu đã leak. |
| **Pipelines CI/security scan** | Phát hiện lỗi trong phạm vi tests/scanners. | Không chứng minh tác giả thật nếu signing identity sai. |
| **Deployment permissions/IAM** | Quyền triển khai và tài nguyên môi trường. | Không đảm bảo source SHA đã được ký nếu quy trình thiếu bước verify. |

Không biến việc ký commit thành một **bài kiểm tra compliance hình thức**. Khi một team có nhiều automation commits, cần thiết kế danh tính ký bot và đường merge chính xác trước khi bật server-side enforcement.

Nguồn: [Require signed commits for a repository](https://support.atlassian.com/bitbucket-cloud/docs/require-signed-commits), [Require signed commits for a project](https://support.atlassian.com/bitbucket-cloud/docs/require-signed-commits-for-a-project/), [Signed system commits](https://support.atlassian.com/bitbucket-cloud/docs/signed-system-commits/).

## 13. Rebase, amend, cherry-pick và merge: chữ ký thuộc commit nào?

### 13.1. Git rewrite tạo commit SHA mới

~~~mermaid
flowchart LR
    B["main commit A"] --> X["Source B — signed"]
    X --> Y["Source C — signed"]
    B --> N["main D — update"]
    N --> BX["Rebase B' — new SHA"]
    BX --> CX["Rebase C' — new SHA"]
    X -. "recreate" .-> BX
    Y -. "recreate" .-> CX
~~~

Các thao tác sau có thể tạo **commit objects mới**:

| Thao tác | Tác động lên SHA/chữ ký | Cần làm |
| --- | --- | --- |
| `git commit --amend` | Tạo commit mới thay commit cũ; chữ ký cũ không tự được chuyển thành chữ ký hợp lệ cho nội dung mới. | Ký lại theo cấu hình/`-S`, verify SHA mới. |
| `git rebase` | Recreate commits, đổi parent/committer/time và SHA. | Dùng signing policy đúng trong quá trình rebase, verify toàn bộ commits mới. |
| `git cherry-pick` | Tạo commit mới mang changes, author có thể được giữ nhưng committer/SHA đổi. | Ký commit mới, không tin chữ ký nguồn áp dụng cho object mới. |
| **Merge commit local** | Tạo một commit merge mới khi cần. | Ký merge commit theo Git config/`git merge -S` nếu được policy yêu cầu. |
| **Bitbucket web merge** | Có thể tạo system commit hoặc rewrite tùy merge strategy. | Kiểm tra signed system commits, workspace policy và status sau merge. |
| **Squash merge** | Tạo một commit tổng hợp khác từng commits trong PR. | Không lấy badge trên commits gốc để kết luận squash commit đã ký. |
| **Fast-forward** | Chỉ di chuyển ref đến commit tồn tại. | Các signatures gốc vẫn gắn đúng commit object; kiểm tra từng SHA cần thiết. |

Git có cờ ký ở nhiều lệnh nhưng cú pháp/behavior thay đổi theo phiên bản; kiểm tra `git help commit`, `git help merge`, `git help rebase` trên môi trường thật trước khi tự động hóa.

### 13.2. Không tự động force push lên nhánh đang được review

Nếu signed-commit policy được bật sau khi PR chứa nhiều unsigned commits, người phát triển có thể phải **tái tạo lịch sử có chữ ký**. Đây là **history rewrite** nên có nguy cơ ảnh hưởng review/comments, clones, automation và downstream branches.

Quy trình an toàn:

1. Ghi PR ID, old source SHA, new target SHA và mức ảnh hưởng.
2. Thông báo reviewer và thành viên đang làm việc trên nhánh.
3. Tạo backup branch/tag theo chính sách, không chỉnh lịch sử production không có approval.
4. Ký lại commits trong **repo lab**/branch được phép với đúng identity.
5. Xác minh **tất cả SHA mới**, local và (nếu được) Bitbucket UI.
6. Nếu phải push rewrite, dùng `--force-with-lease` theo policy, không dùng `--force` tùy tiện.
7. Mở lại review / kiểm tra CI trên SHA mới, không reuse approval/screenshot cũ.

**Không có lệnh “thêm chữ ký vào commit cũ mà không đổi SHA”** theo mô hình Git signed commit thông thường. Nếu bạn tạo commit có signature mới, đó là object mới. Hãy phân biệt với việc **thêm public key vào account Bitbucket**, vốn có thể giúp nền tảng xác minh chữ ký đã tồn tại mà không cần sửa commit.

### 13.3. Commit chữ ký hợp lệ ở PR chưa đủ chứng minh release

Một release thường cần chuỗi evidence:

~~~text
Developer local signing key
  ↓ Signed source commit SHA
Bitbucket PR + code review
  ↓ Approved merged revision
CI successful build on intended SHA
  ↓ Artifact digest / provenance (nếu có)
Release tag / deployment record
  ↓ Actual deployed version
~~~

Khi một nhánh đã merge mà CI xây từ SHA khác, signature ở source commit không tự xác nhận artifact đã phát hành. Reviewers cần đối chiếu **merged source, build logs, artifact digest và deployment environment** theo quy trình của nhóm.

Nguồn: [Git — git-rebase](https://git-scm.com/docs/git-rebase), [Git — git-cherry-pick](https://git-scm.com/docs/git-cherry-pick), [Atlassian — Signed system commits](https://support.atlassian.com/bitbucket-cloud/docs/signed-system-commits/).

## 14. CI, bot, runner và quản trị signing key

### 14.1. Không chia sẻ private developer key cho CI

Một cách làm sai thường gặp là export private GPG/SSH key của maintainer vào `bitbucket-pipelines.yml` hoặc một secured variable rồi để mọi PR step có thể sử dụng. Khi agent/runner/script bị sửa hoặc dependency độc hại, **người khác có thể ký với danh tính của maintainer** mà không cần trực tiếp đăng nhập tài khoản Git của người đó.

**Không dùng**:

~~~text
- Private GPG/SSH key của nhân viên làm credential dùng chung mọi Pipeline step.
- Ghi nội dung private key vào Git, PR description, Jira, README hoặc artifacts.
- Dùng cùng private signing key cho bot CI, developer và release maintainer.
- In passphrase, key material hoặc toàn bộ environment trong CI logs.
- Bỏ passphrase và mở full workspace repo access chỉ để job "khỏi hỏi".
- Chạy untrusted PR script trên self-hosted runner có key production.
~~~

Đánh dấu biến `Secured` trong Pipelines **giúp giảm lộ vô ý trên UI/log**, nhưng **không chặn** script chạy trong step sử dụng secret mà nó được cấp. Muốn ký tự động, dùng **service identity/signing key riêng**, quyền tối thiểu, branch/actor policy, secret manager hoặc key hardware-backed phù hợp; cần quy trình rotation/revoke.

### 14.2. Phân công bot commit và system commit

| Tình huống | Thiết kế nên xem xét |
| --- | --- |
| Developer tạo commit cá nhân | GPG/SSH signing key thuộc **developer**, public key gắn account. |
| Bot tự sửa tài liệu từ pipeline | Bot/service identity riêng, scope Git tối thiểu và cơ chế ký được duyệt. |
| Bitbucket tạo merge/web commit | Tính năng **signed system commits** nếu workspace sử dụng; kiểm tra strategy/entitlement. |
| Release tool tạo tag | Release key được quản lý riêng, tag signed/commit verified và approval. |
| Runner build code từ PR | **Chỉ verify** commit/signature và chạy tests; không cần private signing key của reviewer. |

Trước khi tự động tạo commit từ CI, hỏi: **Job nào có quyền quyết định nội dung commit? Ai có thể sửa YAML/script? Key nằm ở đâu và ai revoke?** Một signed bot commit có thể bị giả mạo về **ý nghĩa phê duyệt** nếu mọi developer có thể chạy script ký bằng bot key.

### 14.3. Verify trên CI không cần private key

**Nguyên tắc:** Dịch vụ chỉ xác minh commit dùng **public keys và trust store**, không cần private signing key. Với GPG có thể import public key được chủ sở hữu xác nhận vào GPG keyring của CI; với SSH có thể dùng allowed signers đã được quản trị. Nếu nguồn public keys được lấy từ **chính PR đang được kiểm tra** mà không qua review/trust root, attacker có thể tự thêm key và làm bài test giả PASS.

Pseudo-workflow:

~~~text
1. Lấy SHA của source tip và base đã được Pipelines xác định.
2. Fetch đúng commits cần xét (CI clone mặc định có thể shallow).
3. Lấy public keys từ trust store đã được phê duyệt.
4. Kiểm tra tất cả commits nằm trong phạm vi policy.
5. Fail nếu một commit không hợp lệ/unsigned khi policy yêu cầu.
6. Lưu danh sách SHA/status ở log; không log private credentials.
7. CI status gắn với revision thực sự đã test.
8. Reviewer kiểm tra Bitbucket UI và CI trên SHA hiện tại.
~~~

Một pipeline chỉ gọi `git verify-commit HEAD` có thể bỏ sót unsigned commits trước HEAD, hoặc kiểm tra **synthetic merge commit** không phải source tip khi PR pipeline mô phỏng merge. Do đó phải xác định chính xác **tập commits** theo nguồn mà policy áp dụng.

### 14.4. Ví dụ custom CI kiểm tra local trust store (minh họa)

Nếu một tổ chức **đã có CI image**, trust store public keys và Git refs phù hợp:

~~~bash
# Pseudocode POSIX: CI đã được cung cấp trust store an toàn.
git fetch origin main
BASE="$(git merge-base origin/main HEAD)"

for sha in $(git rev-list "$BASE"..HEAD); do
  echo "Checking commit $sha"
  git verify-commit "$sha" || exit 1
done
~~~

**Cảnh báo:** Đây **không phải cấu hình đủ để chạy trên mọi Bitbucket PR Pipeline**:

- Bitbucket PR steps có thể tạo **merge result**, nên `HEAD` trong step không nhất thiết là SHA của source branch.
- Git clone depth/fetch policy có thể thiếu commits để tính `merge-base`.
- Bạn phải có **public-key trust store đúng**, nhất là với SSH.
- Policy có thể cần bao gồm **merge commits, signed system commits hoặc tags**, không chỉ dải trên.
- Phải kiểm tra **đúng latest source SHA** và người đã approve bản sửa.

Nếu repo đã bật **Require verified signatures** của Bitbucket Premium, server-side push enforcement là lớp riêng; không coi một custom CI script chưa được kiểm chứng là tương đương hoàn toàn.

### 14.5. Audit và bảo vệ key theo vòng đời

| Giai đoạn | Biện pháp |
| --- | --- |
| **Tạo** | Dùng thuật toán được chấp thuận; lưu private key trên máy/token an toàn, đặt passphrase/expiry. |
| **Đăng ký** | Chỉ upload **public key** vào đúng account Bitbucket; ghi fingerprint, owner và ngày cấp. |
| **Sử dụng** | Giới hạn repo/tool; không trộn developer và bot signing identities. |
| **Xoay vòng** | Tạo key mới, thêm public key, chuyển config, thử verify, thu hồi key cũ theo lịch. |
| **Offboarding** | Thu hồi access quyền, key và token của người/bot rời nhóm; kiểm tra các repo còn phụ thuộc. |
| **Mất/chiếm private key** | Mở incident, thu hồi key trên Bitbucket/trust store, xác minh lịch sử ký bất thường, thay key và key liên quan. |
| **Key hết hạn** | Gia hạn/đổi theo chính sách, không tắt enforcement; kiểm tra lại kết quả UI/local. |
| **Audit** | Ghi commit SHA, signer fingerprint, key state, PR approval, build IDs và người chịu trách nhiệm. |

Nếu SSH signing key có thể bị sao chép, **đăng ký public key mới mà không thu hồi private key cũ** chưa chấm dứt rủi ro. Với SSH, Git hỗ trợ `gpg.ssh.revocationFile` để đánh dấu key không còn được tin cậy trong local verification; Bitbucket còn có quản lý key trên account riêng.

**Không tuyên bố sau khi xóa key sẽ “xóa mọi commit lịch sử”**: Git commit objects và SHA vẫn tồn tại trừ khi có thay đổi history riêng; điều thay đổi là khả năng **xác minh và chính sách tin cậy** của các bên.

Nguồn: [Git — SSH revocation/allowedSignersFile](https://git-scm.com/docs/git-config), [Atlassian — Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/), [Atlassian — Runners](https://support.atlassian.com/bitbucket-cloud/docs/runners/).

## 15. Chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| `error: cannot run gpg: No such file or directory` | GnuPG chưa cài hoặc Git không tìm thấy executable. | Cài GPG, kiểm tra `gpg --version`, `gpg.program`. |
| `gpg failed to sign the data` | Key sai, hết hạn, gpg-agent/pinentry hoặc passphrase problem. | Kiểm tra `gpg --list-secret-keys`, key expiry, agent/TTY và tool config. |
| Chỉ thấy `No Secret Key` | Máy không có GPG private key tương ứng. | Không dùng public key để ký; truy cập key an toàn hoặc tạo key mới. |
| Git dùng sai GPG key | `user.signingkey` trỏ key ID cũ hoặc global config override. | Kiểm tra `git config --show-origin --get user.signingkey` và fingerprint. |
| `No signature` sau `git commit -m` | Chưa dùng `-S` và `commit.gpgsign` không bật. | Ký commit mới hoặc bật local config sau khi kiểm tra. |
| SSH signing không hoạt động | Git cũ hơn 2.34, OpenSSH thiếu tính năng. | Nâng Git/OpenSSH theo IT policy, kiểm tra `gpg.format ssh`. |
| `Couldn't load public key` hoặc SSH signing fail | Sai path `user.signingkey`, private key tương ứng không có. | Kiểm tra `.pub` và private key/ssh-agent trong phạm vi cho phép. |
| `sign_and_send_pubkey: signing failed` | SSH agent hoặc keychain không truy cập key. | Kiểm tra SSH agent, passphrase, quyền file; không tắt chính sách ký. |
| SSH `git log --show-signature` báo `No principal matched` | Chưa có `gpg.ssh.allowedSignersFile` hoặc principal/key không khớp. | Tạo allowed_signers từ public key/fingerprint đã được xác nhận. |
| `git verify-commit` có `gpgsig` nhưng fail | Signature/key/trust store không hợp lệ hoặc key bị thu hồi. | Đối chiếu Git config, key fingerprint và chính sách tin cậy. |
| Local GPG verify thành công nhưng Bitbucket Unverified | Public GPG key chưa upload đúng account hoặc email mismatch. | Kiểm tra **Personal Bitbucket settings → GPG keys** và email. |
| Local SSH verify thành công nhưng Bitbucket Unverified | Key chỉ có ở local allowed_signers, chưa có ở personal Bitbucket SSH keys. | Đăng ký đúng **public key cá nhân**; kiểm tra email. |
| Key được thêm vào repo access keys nhưng không hiện Verified | Access key dùng cho Git access, không phải signing identity của user. | Thêm public key vào **personal account** theo hướng dẫn signing. |
| Bitbucket báo `No Signature` với commit web | Web edit/merge tạo system commit chưa bật auto signing. | Kiểm tra **signed system commits**, plan và merge strategy. |
| Signed commit tự nhiên thành Unverified sau thời gian | Key expired/deleted/revoked hoặc account mapping đổi. | Kiểm tra lifecycle/owner, không sửa lịch sử không có approval. |
| Push bị `Commit signature verification failed` | Server-side enforcement Premium, một hoặc nhiều commit không Verified. | Kiểm tra **toàn bộ commits trong push**, email/key và policy. |
| Commit tip ký hợp lệ mà push vẫn bị chặn | Có commit khác trong cùng push unsigned/unverified. | `git log --show-signature` trên dải commits thật, sửa theo policy. |
| Push thành công nhưng commit unsigned | Repo không bật enforcement hoặc push nằm ngoài phạm vi gate. | Xác minh workspace/project/repo policy, không suy server luôn bắt buộc ký. |
| Commit `A` Verified nhưng PR hiện là `B` | Rebase/amend/cherry-pick làm thay đổi SHA. | Ký/verify commits mới, review và chạy CI lại trên B. |
| Signed tag Verified local nhưng commit unsigned | Tag và commit có chữ ký **độc lập**. | Kiểm tra cả `git verify-tag` và `git verify-commit` theo policy. |
| CI verify thiếu public key | Trust store chưa được cài, clone không có đủ data hoặc SSH allowed_signers trống. | Cấp public keys tin cậy và fetch refs đúng, không import key từ PR unreviewed. |
| Bot signed commit nhưng user name không như mong đợi | Bot/service signing identity tách author, committer và pusher. | Đối chiếu credential/bot owner/commit metadata và audit. |
| Merge strategy Rebase không dùng được khi yêu cầu chữ ký | Signed system commits + enforcement có hạn chế merge modes. | Xem cấu hình workspace và docs, chọn chiến lược được phê duyệt. |
| Email mapping Unknown user | Commit author email không gắn verified Bitbucket account. | Kiểm tra author/committer email và account aliases; đừng nhầm với push auth. |
| Mất key nhưng vẫn muốn giữ badge | Public key/key history đã thay đổi, cần chính sách thu hồi. | Không giả mạo key; thiết kế rotation và xác minh lại. |
| Private key bị lộ | Máy/CI/artifact/secret store bị xâm nhập. | Thu hồi, cô lập, audit, rotate và điều tra incident; không chỉ xóa log. |

### 15.1. Quy trình 6 bước khi thấy Unverified

1. **Xác định SHA thật** trên Bitbucket và Git local: `git rev-parse HEAD`.
2. **Kiểm tra commit có signature**: `git log -1 --show-signature` và `git cat-file -p HEAD`.
3. **Xác định định dạng ký**: `git config --get gpg.format` (nếu không đặt, Git mặc định OpenPGP).
4. **Kiểm tra key/trust local**: GPG public keyring hoặc SSH allowed_signers, fingerprint và status.
5. **Kiểm tra Bitbucket account**: key cá nhân đã upload, email/alias phù hợp, key chưa bị thu hồi.
6. **Kiểm tra policy/UI**: signed system commits, require signed commits và merge strategy; chỉ sửa trong repo lab có quyền.

Nếu không có quyền xem account owner hoặc workspace settings, ghi **BLOCKED — permissions** thay vì kết luận sai rằng chữ ký chắc chắn giả mạo.

### 15.2. Quy trình khi push bị reject

Trong branch lab:

~~~bash
git fetch origin
git log --show-signature --oneline origin/main..HEAD
git config --show-origin --get gpg.format
git config --show-origin --get user.signingkey
~~~

Nếu phát hiện unsigned commit trong dải, **không force push hoặc rewrite mã đang dùng chung** mà chưa thông báo. Với repo production, cần phê duyệt kế hoạch signing/rebase và rollback; chỉ ký lại tại nhánh được phép. Không thêm exception vào Premium policy chỉ để vượt một lỗi cấu hình cá nhân.

Nguồn: [Atlassian — Troubleshoot GPG signing](https://support.atlassian.com/bitbucket-cloud/kb/troubleshooting-common-bitbucket-cloud-gpg-key-issues-to-use-signed-commits/), [Bitbucket — SSH signing](https://support.atlassian.com/bitbucket-cloud/docs/use-ssh-keys-to-sign-commits/), [Git commits from unknown users](https://support.atlassian.com/bitbucket-cloud/kb/git-commits-from-unknown-users-in-bitbucket-cloud/).

## 16. Bài thực hành: ký commit, kiểm chứng local và trên Bitbucket

### 16.1. Môi trường bài lab

Người học có thể sử dụng:

~~~text
Workspace giả định: training-team
Repository lab: commit-signing-lab
Default branch: main
Account email ví dụ: lan@example.com
Phương án A: GPG signing
Phương án B: SSH signing
Tag tùy chọn: v0.1.0
Input: file Markdown không chứa dữ liệu nhạy cảm
~~~

**Nguyên tắc:** Chọn **một trong hai** phương án A hoặc B để hoàn thành tối thiểu; nếu muốn so sánh cả hai, dùng **hai branches khác nhau** và kiểm tra cấu hình trước mỗi branch. Không đăng ký/đẩy private key, token thật hoặc passphrase lên Bitbucket. Nếu không có repo remote được phép, làm lab **local** và ghi `NOT RUN — Bitbucket UI unavailable`.

### 16.2. Phần A — Kiểm kê và xác định identity

1. Chạy `git --version`, `git config --show-origin --get user.email`, `git config --show-origin --get gpg.format`.
2. Kiểm tra tài khoản Bitbucket có email verified phù hợp.
3. Chọn loại key và giải thích vì sao SSH transport authentication **khác** SSH commit signing.
4. Kiểm tra bạn có quyền **Write** trên repo lab hay không, nếu muốn push.
5. Kiểm tra repository/workspace có policy **Require verified signature** hoặc **signed system commits** không; không tự thay policy.
6. Ghi expected signer identity và fingerprint/public key metadata, không ghi private material.

### 16.3. Phần B — Tạo key và đăng ký public key

**Lựa chọn A — GPG:**

1. GPG được cài; kiểm tra `gpg --list-secret-keys --keyid-format LONG`.
2. Nếu chưa có key được phép dùng, tạo bằng `gpg --full-generate-key`.
3. Xuất **public key** bằng `gpg --armor --export FINGERPRINT`.
4. Thêm public key vào **Personal Bitbucket settings → GPG keys**.
5. Cấu hình `gpg.format openpgp`, `user.signingkey` với fingerprint thật.

**Lựa chọn B — SSH:**

1. Xác nhận **Git ≥ 2.34**, OpenSSH/ssh-agent.
2. Tạo key Ed25519 **riêng** trong lab với passphrase.
3. Đăng ký **public SSH key** trong **Personal Bitbucket settings → SSH keys**.
4. Đặt `gpg.format ssh`, `user.signingkey` là path đến `.pub` đúng và bật agent cho private key.
5. Thiết lập `gpg.ssh.allowedSignersFile` bằng public key/identity đã được kiểm chứng để verify local.

**Đầu ra cần ghi:** Loại key, fingerprint, Bitbucket account đã thêm public key và phạm vi config `--local`. Không chụp màn hình GPG agent đang hỏi passphrase.

### 16.4. Phần C — Ký commit

Trong branch lab mới:

~~~bash
git switch -c feature/LAB-503-signature
printf 'This file is only for signing practice.\n' > signature-lab.md
git add signature-lab.md
git commit -S -m "docs: add safe commit signing example"

git rev-parse HEAD
git log -1 --show-signature
git verify-commit HEAD
~~~

Nếu bạn đã tạo branch từ bài trước, chọn tên branch khác. `git commit -S` phải thành công; nếu fail, **xử lý key/agent** thay vì bỏ cờ `-S` để tạo commit unsigned rồi báo PASS.

### 16.5. Phần D — Xác minh Bitbucket UI

Nếu có repo lab remote và được phép:

1. Push branch mới bằng `git push -u origin feature/LAB-503-signature`.
2. Mở **Repository → Commits**, tìm SHA ghi ở phần C.
3. Xem trạng thái Verified/Unverified/No Signature; mở chi tiết signer khi UI cho phép.
4. Nếu Unverified, đối chiếu account email/key, không tự tắt Premium enforcement.
5. Mở PR vào `main` (nếu policy cho phép), kiểm tra **tất cả commits** của PR.
6. Ghi CI/test và reviewer status riêng; không coi Verified là approval.
7. **Không cần merge PR** để hoàn thành lab, tránh tạo system commit ngoài chủ đích.

Nếu không có quyền push, vẫn hoàn thành phần local và ghi rõ `REMOTE_UI=NOT RUN`.

### 16.6. Phần E — Kiểm chứng trường hợp khác nhau mà không gây rủi ro

| Case | Thao tác lab an toàn | Expected |
| --- | --- | --- |
| **GPG ký đúng** | `git verify-commit` trên máy có public key. | Có signature và local verification thành công. |
| **SSH ký đúng** | `git verify-commit` với allowed_signers hợp lệ. | Có trusted SSH signature local. |
| **SSH thiếu allowed_signers** | Giải thích trên giấy hoặc thử với local config tạm trong repo lab. | Local verify có thể fail do **trust mapping**, không đồng nghĩa Bitbucket key sai. |
| **Email không khớp** | Phân tích ví dụ metadata giả, không sửa identity người khác. | Bitbucket có thể Unverified dù signature cryptographically valid. |
| **Unsigned commit** | Tạo trong **repo local riêng** nếu cần, không push lên repo bị enforcement. | `git verify-commit` không PASS cho unsigned commit. |
| **Commit amend/rebase** | Vẽ hai SHA trước/sau hoặc thử trên branch lab chưa chia sẻ. | Commit object mới phải được verify/ ký lại. |
| **Tag signed** | Dùng `git tag -s` trong lab; không push tag release thật. | `git verify-tag` riêng với commit signature. |
| **System-signed merge commit** | Kiểm tra UI/giải thích policy, không merge production. | Có thể Verified bởi Bitbucket system nếu tính năng bật. |

### 16.7. Phần F — Kiểm tra điều kiện bảo mật và xử lý sai lệch

1. Tài liệu lab **không** chứa private signing key, password, keychain export hay secret token.
2. Public key đăng ký đúng **user account**, không nhầm repository access key.
3. Kết quả Bitbucket UI và local không bị gộp làm một; ghi nếu chúng khác nhau.
4. Kiểm tra signed system commits/Premium policy trên giấy hoặc UI có quyền.
5. Nếu muốn một CI verify step, mô tả trust store và tập commits cần kiểm tra; **không thêm private key developer vào CI**.
6. Nếu key bị giả định lộ, nêu quy trình **revoke, rotate, incident response và audit**.
7. Reviewer thấy **SHA, signature status và CI** chứ không chỉ ảnh Verified.

### 16.8. Mẫu biên bản

~~~text
Workspace/repository (lab): ...
Language/module: COLLABORATION_BITBUCKET / vi
User account/email verified: YES / NO / NOT RUN
Signing method: GPG / SSH
Git version / GPG or OpenSSH tool version: ...
Key fingerprint or public key ID: ... (không có private key)
Public key added to personal Bitbucket account: YES / NO / NOT RUN
Git config scope: --local / --global (reason)
Commit SHA (full): ...
git commit -S: PASS / FAIL / NOT RUN
git verify-commit: PASS / FAIL / NOT RUN
git log --show-signature: ... (summary only)
Bitbucket signature badge: Verified / Unverified / No Signature / NOT RUN
Reason if local and Bitbucket differ: ...
Source branch / PR ID if applicable: ...
CI/build status on current SHA: PASS / FAIL / NOT RUN
Human review/approval: PASS / FAIL / NOT RUN
Signed system commits setting: Enabled / Disabled / Unknown
Premium Require verified signatures: Enabled / Disabled / Not available / Unknown
Signed tag verification (optional): PASS / FAIL / NOT RUN
Bot/runner private key exposure risk: ...
Blockers and owner: ...
Decision: safe lab completed / needs investigation
~~~

### 16.9. Tiêu chí hoàn thành

| Tiêu chí | Đạt khi |
| --- | --- |
| **Cơ chế** | Giải thích private/public key và tính toàn vẹn commit. |
| **Phân biệt identity** | Không nhầm author/committer/pusher/signer/reviewer. |
| **Thiết lập** | Cấu hình đúng một trong hai GPG hoặc SSH, public key đúng account. |
| **Ký thực tế** | `git commit -S` tạo commit có signature. |
| **Kiểm tra** | Có `git verify-commit` cùng SHA, ghi kết quả local rõ ràng. |
| **Dấu Bitbucket** | Biết ba trạng thái và nêu điều kiện khi không chạy UI. |
| **Tính nhất quán** | Hiểu rewrite SHA, signed tags và commit hệ thống. |
| **Enforcement** | Biết Premium require verified signatures ở các cấp, không tự bật trên production. |
| **Bảo mật** | Không lộ key/passphrase, không dùng private developer key trong CI. |
| **Bằng chứng** | Ghi SHA, key fingerprint, status, PR/CI review và `NOT RUN` trung thực. |

## 17. Checklist nhóm trước khi bật bắt buộc commit Verified

- [ ] Các developer/bot có **email/account identity được xác minh** và quyền repo rõ ràng.
- [ ] Đã chọn GPG/SSH signing key được phê duyệt; Git/SSH tool versions phù hợp.
- [ ] Public keys đúng tài khoản cá nhân hoặc bot, có owner/expiry/rotation.
- [ ] Không chia sẻ **private signing key** qua CI variables, source hoặc artifacts.
- [ ] Git `user.email` và `user.signingkey` đúng trên từng repository/identity.
- [ ] Developer thực sự tạo **signed commits**, không chỉ đăng nhập Git bằng SSH.
- [ ] Có quy trình xác minh **local** với public key trust store được phê duyệt.
- [ ] Biết cách xem **Verified/Unverified/No Signature** trên Bitbucket theo SHA.
- [ ] Có quy trình xử lý **email/key mismatch**, key hết hạn và mất thiết bị.
- [ ] Kiểm tra **Git rewrite** (rebase/amend/cherry-pick) và PR review bị ảnh hưởng.
- [ ] Đã chọn rõ **system-signed commits** cho web edits/merges theo khả năng workspace.
- [ ] Kiểm tra merge strategies hỗ trợ nếu bật system signing + enforcement.
- [ ] Gói Bitbucket Cloud **Premium** và admin quyền phù hợp đã được xác nhận trước khi bật require verified signatures.
- [ ] Đã thử một signed push và tình huống unsigned push bị reject **trong repo lab**.
- [ ] Các automation bots/CI generated commits có **signing identity riêng**.
- [ ] Đã xem toàn bộ source commits, không chỉ PR HEAD, nếu policy yêu cầu.
- [ ] Branch restrictions/merge checks và code review vẫn vận hành đúng, không coi signature là approval.
- [ ] Release tag/commit/artifact provenance được đối chiếu, không bỏ kiểm tra test.
- [ ] Có incident runbook cho key compromise/rotation/revocation và audit lịch sử.
- [ ] Có hướng dẫn cho developer mới, multi-account, Windows/GPG agent và SSH allowed_signers.
- [ ] Có owner theo dõi tình trạng Unverified/No Signature và pipeline bị chặn khi policy rollout.

## 18. Ghi nhớ

- **Ký commit bằng GPG hoặc SSH** chứng minh người sở hữu private signing key đã ký **commit object cụ thể**; không chứng minh code an toàn, reviewer đã chấp thuận hay người push chính là author.
- **Git author, committer, pusher, signer và reviewer là các vai trò khác nhau**; cần đối chiếu khi audit.
- **GPG:** tạo key bằng `gpg --full-generate-key`, thêm **public key** vào **Personal Bitbucket settings → GPG keys**, cấu hình `gpg.format openpgp` và `user.signingkey`.
- **SSH:** cần **Git 2.34+**, public SSH key gắn **personal account**, `gpg.format ssh`, `user.signingkey` và `gpg.ssh.allowedSignersFile` để local verify; SSH push authentication không tự ký commit.
- Dùng **`git commit -S`**, `git log --show-signature` và **`git verify-commit SHA`**; lưu full SHA. Một tag được ký dùng `git tag -s` và được kiểm tra riêng với `git verify-tag`.
- **Bitbucket Verified, Unverified, No Signature** là kết quả nền tảng; **local verify PASS không đảm bảo badge Verified** khi account/email/key mapping chưa phù hợp.
- **Signed system commits** cho phép Bitbucket ký GPG các commit do web/merge hệ thống tạo khi workspace bật; không đồng nhất với chữ ký cá nhân developer.
- **Require verified signatures** khi push trên Bitbucket Cloud **Premium** có thể áp dụng ở workspace/project/repository; **không retroactively thay đổi historical commits** và cần phối hợp merge strategy/automation.
- **Rebase/amend/cherry-pick/merge** có thể tạo commit SHA mới cần được ký và kiểm tra lại; đừng dùng badge/build của commit cũ để phê duyệt commit mới.
- **Private key, passphrase và token phải được bảo vệ**; bot/CI nên có identity riêng và CI verification chỉ cần public trust store.
- Ký commit là **một lớp bảo mật trong Git collaboration**, cần kết hợp branch restrictions, PR review, merge checks, tests, artifact provenance và incident response.

## Tài liệu tham khảo chính thức

- [Atlassian — Use GPG keys to sign commits](https://support.atlassian.com/bitbucket-cloud/docs/use-gpg-keys-to-sign-commits/)
- [Atlassian — Use SSH keys to sign commits](https://support.atlassian.com/bitbucket-cloud/docs/use-ssh-keys-to-sign-commits/)
- [Atlassian — Signed system commits and requiring signed commits](https://support.atlassian.com/bitbucket-cloud/docs/signed-system-commits/)
- [Atlassian — Require signed commits for a repository](https://support.atlassian.com/bitbucket-cloud/docs/require-signed-commits)
- [Atlassian — Require signed commits for a project](https://support.atlassian.com/bitbucket-cloud/docs/require-signed-commits-for-a-project/)
- [Atlassian — Troubleshooting common Bitbucket Cloud GPG signing issues](https://support.atlassian.com/bitbucket-cloud/kb/troubleshooting-common-bitbucket-cloud-gpg-key-issues-to-use-signed-commits/)
- [Atlassian — Git commits from unknown users](https://support.atlassian.com/bitbucket-cloud/kb/git-commits-from-unknown-users-in-bitbucket-cloud/)
- [Atlassian — Git push rejected with SSH key and branch restrictions](https://support.atlassian.com/bitbucket-cloud/kb/git-push-is-rejected-using-ssh-key-with-branch-restrictions/)
- [Atlassian — Configure SSH and two-step verification](https://support.atlassian.com/bitbucket-cloud/docs/configure-ssh-and-two-step-verification/)
- [Atlassian — Branch permissions](https://support.atlassian.com/bitbucket-cloud/docs/use-branch-permissions/)
- [Atlassian — Suggest or require checks before merging](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/)
- [Atlassian — Check build status in a pull request](https://support.atlassian.com/bitbucket-cloud/docs/check-build-status-in-a-pull-request/)
- [Atlassian — Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/)
- [Atlassian — Bitbucket Pipelines runners](https://support.atlassian.com/bitbucket-cloud/docs/runners/)
- [Git — git-commit](https://git-scm.com/docs/git-commit)
- [Git — git-config (gpg.format, user.signingkey, allowedSignersFile)](https://git-scm.com/docs/git-config)
- [Git — git-verify-commit](https://git-scm.com/docs/git-verify-commit)
- [Git — git-verify-tag](https://git-scm.com/docs/git-verify-tag)
- [Git — git-tag](https://git-scm.com/docs/git-tag)
- [Git — git-rebase](https://git-scm.com/docs/git-rebase)
- [Git — git-cherry-pick](https://git-scm.com/docs/git-cherry-pick)
