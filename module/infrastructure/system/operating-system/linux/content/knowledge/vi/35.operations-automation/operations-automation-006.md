# Quản lý cấu hình bằng Git và bảo vệ dữ liệu bí mật

## 1. Mục tiêu và phạm vi

Một máy Ubuntu có thể vẫn chạy bình thường nhưng không ai biết vì sao cấu hình hiện tại khác bản đã thống nhất. Khi thay đổi thủ công trên nhiều máy, việc truy lại nguyên nhân, tái tạo môi trường và hoàn tác trở nên khó khăn. Git giúp lưu trạng thái cấu hình mong muốn và lịch sử thay đổi; nó không tự bảo đảm rằng máy đang chạy đúng trạng thái ấy.

Sau bài này, bạn có thể:

- Chọn phần cấu hình Linux phù hợp để đưa vào Git.
- Dùng vùng chờ, diff và commit để kiểm soát thay đổi trước khi triển khai.
- Tách cấu hình thông thường khỏi mật khẩu, token và khóa riêng.
- Phân biệt hoàn tác cấu hình với xử lý một bí mật đã lộ.
- Thiết kế quy trình tự động hóa có kiểm tra, phê duyệt và xác minh sau thay đổi.

Bài thực hành duy nhất dùng repository cục bộ trong thư mục riêng của người học. Không cần `sudo`, không thêm remote, không gửi dữ liệu ra mạng và không sửa cấu hình đang hoạt động trong `/etc`. Các giá trị liên quan đến token đều là dữ liệu giả.

## 2. Git quản lý điều gì trong vận hành Linux?

### 2.1. Ba trạng thái phải phân biệt

| Trạng thái | Ý nghĩa | Bằng chứng cần kiểm tra |
| --- | --- | --- |
| Mong muốn | Cấu hình đã được review và lưu trong một commit | Mã commit, diff, kết quả kiểm tra |
| Đã triển khai | Tệp đã được đặt vào máy đích với chủ sở hữu và quyền phù hợp | Nội dung tệp, đường dẫn đích, owner, mode |
| Đang có hiệu lực | Tiến trình hoặc hệ thống thực sự sử dụng cấu hình đó | Kiểm tra hành vi, trạng thái dịch vụ, log đã che dữ liệu nhạy cảm |

Commit thành công không có nghĩa là đã triển khai. Sao chép tệp thành công không có nghĩa dịch vụ đã đọc lại tệp. Một dịch vụ báo đang chạy cũng chưa chứng minh mọi yêu cầu nghiệp vụ đều đúng.

**Configuration drift** là sự lệch giữa trạng thái đã phê duyệt và trạng thái thực tế. Khi phát hiện drift, cần biết đó là sửa khẩn cấp có chủ đích, công cụ quản trị khác ghi đè, hay thay đổi chưa được cho phép. Không tự động ghi đè mọi drift khi chưa xác định nguồn gốc.

### 2.2. Đưa bản khai cấu hình vào Git, không chụp toàn bộ máy

Repository nên chứa các tệp cấu hình hoặc mẫu đã chọn lọc, script kiểm tra, mô tả đích triển khai và hướng dẫn phục hồi. Không nên chạy `git init` rồi thêm toàn bộ `/etc`, thư mục home hay thư mục gốc hệ thống.

| Dữ liệu trên Ubuntu/Linux | Cách xử lý đề xuất |
| --- | --- |
| Cấu hình công khai của dịch vụ, systemd unit hoặc drop-in đã rà soát | Có thể quản lý bằng Git |
| Mẫu Netplan không chứa bí mật | Có thể lưu, nhưng phải kiểm tra riêng theo máy đích |
| Netplan có mật khẩu Wi-Fi | Tách hoặc bảo vệ phần bí mật trước khi lưu |
| Danh sách gói APT/Snap cần có | Có thể lưu bản khai; không coi đó là toàn bộ bản sao máy |
| `/etc/apt/auth.conf`, khóa SSH riêng, khóa riêng TLS | Không lưu bản rõ trong repository |
| `/etc/shadow`, dữ liệu tài khoản, bản dump chứa thông tin cá nhân | Không đưa vào repository cấu hình thông thường |
| Log, cache, tệp runtime, dữ liệu ứng dụng | Loại khỏi repository; dùng quy trình lưu trữ riêng |
| Kernel, gói nhị phân, toàn bộ `/boot` | Quản lý bằng cơ chế gói và sao lưu phù hợp, không thay bằng Git |

Ngay cả hostname, địa chỉ nội bộ và khóa công khai cũng có thể nhạy cảm trong một tổ chức. “Không phải mật khẩu” chưa đủ để kết luận “được công khai”.

Git cũng không phải bản sao lưu đầy đủ của hệ thống tệp: không dựa vào nó để phục hồi owner, group, ACL, extended attributes hay mọi quyền Unix. Quy trình triển khai phải đặt lại các thuộc tính này một cách rõ ràng. Việc nâng cấp Ubuntu LTS, đổi phiên bản dịch vụ hoặc đổi kernel còn cần kiểm tra tương thích cấu hình và kế hoạch phục hồi ngoài repository.

## 3. Mô hình thay đổi có thể kiểm soát

Git phân biệt thư mục làm việc, vùng chờ và commit. `git add` chọn nội dung hiện tại để đưa vào vùng chờ; nếu tiếp tục sửa tệp sau đó, phần sửa mới chưa tự đi vào vùng chờ. Vì vậy cần review đúng nội dung sẽ commit, không chỉ nội dung đang mở trong trình soạn thảo. Xem [tài liệu chính thức về git add](https://git-scm.com/docs/git-add).

| Lệnh | Câu hỏi nó giúp trả lời |
| --- | --- |
| `git status --short` | Tệp nào đang thay đổi hoặc chưa được theo dõi? |
| `git diff -- config/report.conf` | Nội dung đã theo dõi nào thay đổi nhưng chưa stage? |
| `git diff --cached` | Nội dung nào đã stage và sẽ vào commit tiếp theo? |
| `git diff --cached --check` | Diff đã stage có lỗi khoảng trắng hoặc dấu conflict thuộc phạm vi kiểm tra của Git không? |

`git diff` thông thường không hiển thị nội dung tệp untracked. `--check` cũng không phải trình kiểm tra cú pháp cấu hình, kiểm tra bí mật hay kiểm tra khả năng khởi động dịch vụ. Các dạng so sánh được mô tả trong [tài liệu git diff](https://git-scm.com/docs/git-diff).

Một quy trình vận hành nên đi theo các cổng kiểm tra:

1. **Xác định phạm vi:** máy nào, dịch vụ nào, thay đổi nào được phép.
2. **Sửa trong bản làm việc:** không sửa trực tiếp hệ thống thật rồi mặc định coi đó là bản chuẩn.
3. **Kiểm tra:** cú pháp, giá trị hợp lệ, dữ liệu bí mật và tương thích phiên bản.
4. **Review:** xem diff, tác động, cách xác minh và phương án quay lui.
5. **Ghi nhận phiên bản:** commit nhỏ, thông điệp nêu lý do thay đổi.
6. **Triển khai có giới hạn:** dùng đúng commit đã duyệt, không lấy mơ hồ “bản mới nhất”.
7. **Xác minh:** kiểm tra nội dung, quyền, trạng thái và hành vi thực tế.
8. **Ghi nhận kết quả:** máy đích, mã commit, thời điểm, kết quả và người chịu trách nhiệm.

Với nhóm làm việc, nhánh thay đổi và yêu cầu review giúp phân tách người đề xuất với người duyệt. Chỉ gộp nhánh hoặc chỉ có commit ký số chưa chứng minh cấu hình đúng; vẫn cần kiểm tra kỹ thuật và quyền triển khai.

## 4. Ranh giới bảo vệ dữ liệu bí mật

### 4.1. Bí mật không được trở thành nội dung của Git

Token API, mật khẩu cơ sở dữ liệu, khóa riêng và thông tin xác thực repository đều là bí mật. Không đặt chúng trong:

- Tệp cấu hình được commit, kể cả repository private.
- Thông điệp commit, tên nhánh, tên tag hoặc URL remote.
- Issue, nội dung review, ảnh chụp, log CI hay đầu ra chẩn đoán.
- Script có chuỗi token được ghi cứng hoặc lệnh làm token xuất hiện trong lịch sử shell.

Repository private là biện pháp hạn chế người truy cập, không phải mã hóa dữ liệu bí mật. Người có quyền clone, máy chạy CI, bản sao lưu hoặc máy trạm bị xâm nhập vẫn có thể giữ lại lịch sử.

### 4.2. Giới hạn của .gitignore

`.gitignore` giúp tránh thêm các tệp **chưa được theo dõi** phù hợp với mẫu. Nó không loại tệp đã tracked, không xóa commit cũ và không ngăn người dùng cố ý thêm bằng `git add -f`. Mẫu có dấu `/` đầu được hiểu theo vị trí tệp ignore; `/private/` trong `.gitignore` ở gốc repository dùng cho thư mục private tại gốc đó. Xem [tài liệu gitignore](https://git-scm.com/docs/gitignore).

Do đó phải kết hợp:

- Quy ước tách thư mục bí mật và mẫu cấu hình.
- Stage theo danh sách tệp chủ đích, thay vì thêm mọi thứ một cách máy móc.
- Kiểm tra tên tệp và nội dung trong vùng chờ trước commit.
- Quét bí mật bằng công cụ đã được tổ chức phê duyệt.
- Hạn chế quyền đọc repository, quyền của CI và phạm vi của token.

Quét tự động chỉ là một lớp bảo vệ. Kết quả “không phát hiện” không chứng minh không có bí mật, đặc biệt với chuỗi không theo mẫu phổ biến.

### 4.3. Tách giá trị, mẫu và nơi cung cấp

Một mẫu có thể mô tả tên trường bắt buộc, giá trị mặc định không nhạy cảm và cách lấy bí mật. Không điền token thật vào mẫu rồi dự định “xóa trước khi commit”.

| Thành phần | Được lưu ở đâu? | Lưu ý |
| --- | --- | --- |
| Cấu hình không nhạy cảm | Git | Review và kiểm tra trước triển khai |
| Mẫu với placeholder | Git | Placeholder phải rõ ràng, không phải giá trị đang dùng |
| Bí mật bản rõ khi chạy | Ngoài Git, quyền đọc tối thiểu | Hạn chế thời gian tồn tại và bản sao |
| Bí mật được mã hóa | Chỉ lưu trong Git nếu có chính sách phù hợp | Khóa giải mã không nằm cùng repository |
| Quyền truy cập kho bí mật | Hệ thống định danh được quản lý riêng | Cần kiểm soát cấp quyền, thu hồi và kiểm toán |

Mã hóa không giải quyết việc ứng dụng ghi bí mật ra log hoặc máy đích bị chiếm quyền. Nếu lưu bản mã trong lịch sử Git, phải tính cả rủi ro khóa giải mã bị lộ trong tương lai. Đừng tự sáng tạo thuật toán mã hóa hoặc dùng Base64 như một biện pháp bảo mật.

## 5. Thực hành tập trung: quản lý cấu hình ops-report cục bộ

### 5.1. Tình huống và điều kiện

Giả sử nhóm vận hành có thành phần nội bộ tên **ops-report**. Nó có cấu hình ngưỡng cảnh báo dung lượng đĩa. Bài này chỉ mô phỏng vòng đời tệp cấu hình, không cài đặt hay chạy thành phần đó.

Quy ước của tình huống:

- `warn_percent=80` là ngưỡng ban đầu; thay đổi thử nghiệm là 85.
- `delivery=local` nghĩa là không gửi báo cáo ra ngoài.
- Nếu tương lai có chức năng gửi API, token phải được cấp riêng. Bài này chỉ tạo một token giả để kiểm tra cơ chế loại trừ.
- `config/report.conf` là bản mong muốn; `runtime/report.conf` mô phỏng bản đã triển khai.

Dùng Bash trên Ubuntu với Git hỗ trợ `git init -b` và `git restore`. Có thể kiểm tra bằng `git --version` và trợ giúp cục bộ. Git 2.28 trở lên đáp ứng các lệnh này. Nếu thiếu Git, chuẩn bị công cụ theo quy trình cài gói của môi trường trước khi thực hành.

Chạy từng khối theo thứ tự, chỉ tiếp tục khi khối trước thành công. Nếu thư mục lab đã tồn tại, chọn một tên mới rồi dùng tên đó nhất quán; không ghi đè bài thực hành cũ.

### 5.2. Khởi tạo repository riêng

```bash
mkdir "$HOME/linux-config-git-lab" &&
cd "$HOME/linux-config-git-lab"
```

Nếu lệnh trên thất bại thì dừng, không chạy tiếp ở thư mục hiện tại. Khi đã vào đúng thư mục:

```bash
pwd
git init -b main
git config --local user.name "Linux Config Lab"
git config --local user.email "lab@example.invalid"
mkdir config templates runtime
```

Danh tính trên là dữ liệu minh họa cho repository cục bộ, không sửa cấu hình Git toàn cục và không dùng để giả danh trong repository của tổ chức.

Tạo các tệp công khai của lab:

```bash
cat > .gitignore <<'EOF'
/private/
/runtime/
*.swp
*~
EOF

cat > config/report.conf <<'EOF'
report_name=disk-check
warn_percent=80
delivery=local
EOF

cat > templates/report-token.example <<'EOF'
# Mau tai lieu, khong chua token that.
# Cap token bang kenh bi mat rieng neu ung dung can.
REPORT_TOKEN=REPLACE_ME
EOF
```

Tạo dữ liệu giả trong thư mục private với quyền hạn chế ngay từ lúc tạo:

```bash
(
  umask 077
  mkdir private
  printf '%s\n' 'LAB_DUMMY_NOT_A_REAL_TOKEN' > private/api-token
)
```

Trong lab, `private` dự kiến có mode `700`, tệp `api-token` có mode `600`, thuộc người học. `umask` trong subshell không thay đổi umask của terminal bên ngoài. Với dữ liệu thật, ưu tiên đặt ngoài cây repository và dùng kênh cấp bí mật được quản lý, thay vì dựa hoàn toàn vào thư mục ignore.

### 5.3. Kiểm tra ranh giới trước commit

```bash
git check-ignore -v -- private/api-token
git status --short --ignored
git ls-files -- private
stat -c '%a %n' private private/api-token
```

Tự kiểm tra:

- `git check-ignore` chỉ ra mẫu `/private/` trong `.gitignore`.
- `git status --short --ignored` hiển thị private là nội dung bị bỏ qua; các tệp công khai chưa được theo dõi.
- `git ls-files -- private` chưa trả về đường dẫn nào. Đây là kiểm tra index hiện tại, không phải quét toàn bộ lịch sử.
- `stat` xác nhận các quyền đã dự kiến, không cần in nội dung token.

Kiểm tra hai giá trị bắt buộc của bộ dữ liệu lab:

```bash
grep -qx 'warn_percent=80' config/report.conf &&
grep -qx 'delivery=local' config/report.conf &&
printf '%s\n' 'Lab values OK'
```

Các lệnh grep này chỉ đối chiếu những dòng đã biết trong ví dụ. Chúng không phải validator đầy đủ: chưa kiểm tra mọi khóa, khóa trùng hoặc quy tắc nghiệp vụ. Dịch vụ thật cần công cụ kiểm tra cấu hình của chính nó và kiểm thử thích hợp.

Stage đúng ba tệp đã xem:

```bash
git add -- .gitignore config/report.conf templates/report-token.example
git diff --cached --name-status
git diff --cached --check
git diff --cached
```

Danh sách staged phải chỉ có ba tệp trên. Đọc diff trong terminal tin cậy, không trong bản ghi công khai. Khi chắc chắn không có token hoặc tệp ngoài phạm vi:

```bash
git commit -m "Add reviewed local report configuration"
git ls-files
git status --short
```

Kết quả mong đợi: commit đầu tiên được tạo, danh sách tracked không có `private/api-token`, và `git status --short` không có thay đổi. Đừng dùng kết quả sạch này để kết luận thư mục làm việc không có dữ liệu bí mật; chính tệp bị ignore vẫn đang tồn tại.

### 5.4. Mô phỏng triển khai và phát hiện drift

Triển khai vào thư mục runtime của lab, không phải `/etc`:

```bash
install -m 0644 config/report.conf runtime/report.conf
cmp -s config/report.conf runtime/report.conf &&
printf '%s\n' 'Desired and runtime match'
git rev-parse --short HEAD
```

`install` đặt mode cho bản sao cấu hình không nhạy cảm. Mã commit in ra là phiên bản cần ghi nhận kèm kết quả triển khai. Đây chưa phải bằng chứng có dịch vụ thực đang sử dụng tệp.

Bây giờ thay đổi ngưỡng:

```bash
sed -i 's/^warn_percent=80$/warn_percent=85/' config/report.conf
git diff -- config/report.conf

if cmp -s config/report.conf runtime/report.conf; then
  printf '%s\n' 'Desired and runtime match'
else
  printf '%s\n' 'Drift detected: runtime still has the previous value'
fi
```

Vì chỉ sửa bản mong muốn, bản runtime vẫn giữ 80. Đây là sự lệch có chủ đích trong lúc chuẩn bị triển khai, không nhất thiết là một sự cố.

Review và ghi nhận thay đổi:

```bash
grep -qx 'warn_percent=85' config/report.conf &&
grep -qx 'delivery=local' config/report.conf &&
printf '%s\n' 'Lab values OK'

git add -- config/report.conf
git diff --cached --check
git diff --cached -- config/report.conf
```

Chỉ tiếp tục nếu kiểm tra thành công và diff đúng một thay đổi ngưỡng:

```bash
git commit -m "Raise lab disk warning threshold to 85 percent"
install -m 0644 config/report.conf runtime/report.conf
cmp -s config/report.conf runtime/report.conf &&
printf '%s\n' 'Reviewed change deployed in the lab'
```

Trong hệ thống thật, việc copy có thể cần thêm kiểm tra cú pháp, quyền, owner, thay thế tệp an toàn và nạp lại dịch vụ. Không lấy khối lab này làm script triển khai tổng quát cho máy chủ.

### 5.5. Hoàn tác bằng một commit mới

Giả sử nhóm quyết định quay lại ngưỡng 80. Trong lịch sử lab ở thời điểm này, commit mới nhất chỉ thay ngưỡng từ 80 thành 85. Kiểm tra trước:

```bash
git status --short
git log --oneline -2
git show --stat HEAD
```

Chỉ khi cây làm việc sạch và HEAD đúng là commit thay ngưỡng, thực hiện:

```bash
git revert --no-edit HEAD
grep -qx 'warn_percent=80' config/report.conf &&
printf '%s\n' 'Desired value is back to 80'
```

`git revert` tạo commit mới đảo tác động của commit được chọn; nó không xóa commit cũ. Đây là cách giữ dấu vết quyết định trong lịch sử chung. Nếu có conflict, dừng để xử lý và review, không tự ép ghi đè. Xem [tài liệu git revert](https://git-scm.com/docs/git-revert).

Lúc này runtime còn 85. Hoàn tác trong Git chưa hoàn tác trạng thái đã triển khai:

```bash
install -m 0644 config/report.conf runtime/report.conf
cmp -s config/report.conf runtime/report.conf &&
printf '%s\n' 'Rollback deployed in the lab'

git log --oneline -3
git ls-files -- private
git status --short
```

Kết quả cần đạt:

1. Lịch sử có commit ban đầu, commit tăng ngưỡng và commit revert.
2. Bản mong muốn và runtime đều trở về 80.
3. Tệp token giả không xuất hiện trong index.
4. Không có thao tác mạng hoặc thay đổi dịch vụ hệ thống.

Không dùng `git reset --hard`, `git clean` hoặc viết lại lịch sử để thay thế quy trình hoàn tác này. Đặc biệt, các lệnh dọn tệp có thể làm mất dữ liệu chưa commit hoặc dữ liệu bị ignore nếu dùng tùy chọn tương ứng.

## 6. Từ lab sang máy Ubuntu thật

### 6.1. Quyền hệ thống phải được triển khai riêng

Với cấu hình công khai, mode `0644` có thể phù hợp nếu ứng dụng và chính sách cho phép. Với bí mật, không sao chép theo mode của tệp cấu hình công khai. Chọn owner, group, mode và quyền truy cập các thư mục cha theo đúng tài khoản dịch vụ.

Ví dụ về quyết định quyền, không phải lệnh triển khai:

- Tệp nguồn chỉ để quản trị viên cấp bí mật đọc: có thể cần `root:root`, mode `0600`.
- Nếu dịch vụ không chạy bằng root và phải đọc tệp trực tiếp, cần cơ chế cấp quyền phù hợp; đặt `root:root 0600` một cách máy móc sẽ làm dịch vụ không đọc được.
- Nếu dùng nhóm riêng cho dịch vụ, kiểm soát thành viên nhóm và quyền đi xuyên thư mục. Không “sửa lỗi permission” bằng `chmod 777`.
- Quyền tệp không ngăn được root hoặc ứng dụng đã được phép đọc bí mật sử dụng sai dữ liệu.

Git commit không thay thế việc kiểm tra các quyền này sau triển khai.

### 6.2. Cấp bí mật cho dịch vụ systemd

Trên máy có phiên bản systemd hỗ trợ và ứng dụng đọc được bí mật từ tệp, cân nhắc `LoadCredential=` thay cho nhúng token vào unit hoặc biến môi trường. systemd cung cấp dữ liệu qua tệp cho tiến trình của unit; biến `CREDENTIALS_DIRECTORY` chỉ vị trí thư mục chứa credential. Bản nguồn trên đĩa vẫn cần bảo vệ.

Tài liệu systemd cảnh báo không dùng biến môi trường để truyền bí mật. `EnvironmentFile=` không biến môi trường thành kho bí mật. Không dùng `SetCredential=` để nhúng giá trị bí mật bản rõ. Xem [systemd.exec, phần Environment và Credentials](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html).

Kiểm tra `systemd --version` và `man systemd.exec` trên chính Ubuntu đích trước khi chọn chỉ thị; tài liệu upstream mới nhất có thể mô tả tính năng mà bản đang cài chưa có. Bài này không cài unit hay restart dịch vụ.

### 6.3. Giới hạn tự động hóa

Tự động hóa an toàn nên bắt đầu bằng kiểm tra chỉ đọc và báo diff. Nếu được phép triển khai, công cụ cần:

- Danh sách máy và đường dẫn đích cố định, được phê duyệt.
- Commit đầu vào rõ ràng, kiểm tra cây làm việc và kết quả kiểm thử.
- Quyền tối thiểu, không mặc định chạy cả quy trình bằng root.
- Cơ chế khóa hoặc điều phối để tránh hai tác vụ đồng thời ghi cùng cấu hình.
- Dừng khi kiểm tra thất bại; không tiếp tục restart dịch vụ với cấu hình chưa hợp lệ.
- Log đủ cho kiểm toán nhưng không ghi nội dung bí mật.
- Phương án phục hồi cả cấu hình và trạng thái đã triển khai.

Không tự động chạy `git pull` rồi ghi đè toàn bộ `/etc`. Cấu hình Netplan, SSH hoặc tường lửa có thể làm mất kết nối; các thay đổi đó cần cửa sổ phù hợp và đường phục hồi đã chuẩn bị. Những thay đổi qua giao diện tự động hóa vẫn phải nằm trong phạm vi được chủ hệ thống cho phép.

## 7. Nếu vô tình đưa bí mật vào Git

### 7.1. Phân loại đúng trạng thái

| Tình huống | Hướng xử lý |
| --- | --- |
| Chỉ có trong tệp untracked, chưa truyền đi | Di chuyển ra ngoài repository, bảo vệ quyền và kiểm tra đường sao chép khác |
| Đã stage nhưng chưa commit | Bỏ khỏi vùng chờ, giữ tệp cục bộ nếu cần, bổ sung ignore rồi kiểm tra lại |
| Đã commit dù chưa push | Coi lịch sử và các đối tượng Git cục bộ là nơi có thể giữ bản sao; đánh giá phạm vi tiếp cận |
| Đã push, vào CI hoặc chia sẻ | Thu hồi/đổi bí mật trước, sau đó xử lý các bản sao và lịch sử theo quy trình sự cố |

Trong repository đã có HEAD, `git restore --staged -- private/api-token` có thể bỏ tệp đã thêm nhầm khỏi vùng chờ mà giữ tệp trên đĩa. Nếu tệp đã được commit, việc ngừng theo dõi cần một thay đổi khác. `git rm --cached -- private/api-token` bỏ đường dẫn khỏi index, giữ bản làm việc; commit sau đó chỉ ghi nhận việc ngừng theo dõi, không tẩy lịch sử cũ. Xem [tài liệu git rm](https://git-scm.com/docs/git-rm).

Các đường dẫn trên minh họa cho lab, không phải yêu cầu chủ động thêm rồi xóa token giả. Với repository thật, xác định trạng thái và đường dẫn chính xác trước khi thao tác; không dùng `-f` để bỏ qua cảnh báo một cách máy móc.

### 7.2. Ưu tiên chặn việc sử dụng bí mật đã lộ

Nếu bí mật có thể đã rời phạm vi tin cậy:

1. **Thu hồi hoặc xoay vòng:** vô hiệu token/khóa cũ ở nơi phát hành và cấp mới qua kênh an toàn. Việc này có thể cần phối hợp để tránh gián đoạn dịch vụ.
2. **Xác định phạm vi:** ai có quyền truy cập, repository/nhánh/tag nào, CI artifact, log, bản sao lưu, clone và bản chia sẻ nào có thể chứa nó.
3. **Loại khỏi phiên bản hiện tại:** thay bằng tham chiếu hoặc placeholder, sửa quy trình cấp bí mật.
4. **Xử lý lịch sử có điều phối:** làm theo quy trình của hệ thống lưu trữ Git và tổ chức; không tự force-push trong repository chung.
5. **Xác minh:** khóa cũ không còn dùng được, dịch vụ sử dụng khóa mới, các kênh phát tán đã được xử lý trong khả năng kiểm soát.
6. **Ngăn tái diễn:** bổ sung kiểm tra, phân quyền và hướng dẫn triển khai.

Xóa một dòng, thêm `.gitignore`, revert commit hoặc đổi repository từ public sang private không đủ để thu hồi bí mật. Viết lại lịch sử cũng không bảo đảm xóa được bản sao mà người khác đã giữ. Vì vậy “đã dọn Git” và “bí mật cũ đã hết hiệu lực” là hai kết quả khác nhau.

Không dán bí mật thật vào câu lệnh tìm kiếm, ticket hay tin nhắn để hỏi hỗ trợ. Khi báo sự cố, dùng mã định danh, vị trí tệp và thông tin đã che; chỉ đưa dữ liệu cần thiết vào kênh được cho phép.

## 8. Chẩn đoán các lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra và sửa an toàn |
| --- | --- | --- |
| Thêm ignore nhưng tệp vẫn xuất hiện trong commit | Tệp đã tracked | Kiểm tra index; ngừng theo dõi có chủ đích và đánh giá lịch sử |
| `git diff` trống dù tệp đã sửa | Nội dung đã stage hoặc tệp chưa tracked | Xem status, cached diff và danh sách tệp |
| Commit không chứa sửa đổi mới nhất | Sửa tiếp sau lần add | Review lại cả working tree và vùng chờ, stage lại phần đã duyệt |
| Tệp không xuất hiện để add | Bị ignore bởi mẫu khác | Dùng `git check-ignore -v`; không vội dùng add force |
| Tệp đúng trong repository nhưng máy vẫn chạy cấu hình cũ | Chưa triển khai hoặc chưa nạp lại | So sánh bản đích, kiểm tra đúng tiến trình và đúng môi trường |
| Dịch vụ không đọc được bí mật | Owner/mode, quyền thư mục cha hoặc cơ chế cấp sai | Kiểm tra bằng tài khoản phù hợp, không mở quyền cho tất cả |
| CI in ra token | Script debug, output lệnh hoặc artifact chứa dữ liệu | Dừng phát tán, thu hồi nếu cần và sửa nguồn log |
| Clone lại bị mất bí mật | Đó là kết quả đúng của việc không lưu bí mật trong Git | Cấp lại qua kênh được quản lý, không đưa token vào commit |

Không gửi toàn bộ output chẩn đoán cho một dịch vụ bên ngoài khi chưa rà soát. Diff cấu hình và log có thể chứa thông tin mạng nội bộ hoặc dữ liệu xác thực.

## 9. Tự đối chiếu sau bài học

### Câu hỏi

1. Trong lab, sau khi revert nhưng trước lần copy cuối, Git và runtime có giống nhau không?
2. Vì sao `git status --short` sạch mà `private/api-token` vẫn tồn tại?
3. Nếu token thật đã nằm trong một commit được push, thêm ignore có đủ không?
4. Vì sao không lấy repository cấu hình làm bản sao lưu đầy đủ của máy Ubuntu?
5. Một lần kiểm tra cú pháp thành công còn thiếu bằng chứng nào để kết luận triển khai thành công?

### Gợi ý tự kiểm tra

1. Không. Bản mong muốn đã về 80 nhưng runtime vẫn là 85 cho đến khi triển khai lại.
2. Vì tệp bị ignore không thuộc tập thay đổi mà lệnh status mặc định hiển thị. Nó vẫn là dữ liệu trên đĩa.
3. Không. Phải xử lý hiệu lực của token và các bản sao đã phát tán; ignore chỉ hỗ trợ tránh thêm lại trong tương lai.
4. Repository không bao phủ toàn bộ dữ liệu, trạng thái, thuộc tính hệ thống tệp và kế hoạch khôi phục.
5. Cần xác nhận đúng commit, đúng máy, đúng đường dẫn/quyền, dịch vụ đã nhận cấu hình và hành vi mong đợi đạt yêu cầu.

## 10. Checklist trước khi kết thúc một thay đổi

- [ ] Đã phân loại dữ liệu và loại bí mật bản rõ khỏi nội dung Git.
- [ ] Đã review danh sách staged và diff thực sự sẽ commit.
- [ ] Đã kiểm tra cấu hình bằng công cụ đúng với phiên bản trên máy đích.
- [ ] Đã ghi nhận commit, phạm vi máy và điều kiện triển khai được phép.
- [ ] Đã đặt owner, group, mode và cơ chế cấp bí mật đúng nhu cầu.
- [ ] Đã xác minh trạng thái có hiệu lực, không chỉ trạng thái tệp.
- [ ] Có phương án quay lui và biết bước nào cần triển khai lại.
- [ ] Log, artifact, bản sao lưu và quy trình hỗ trợ không làm lộ bí mật.

**Nguyên tắc cốt lõi:** Git lưu lịch sử cấu hình đã chọn lọc; cơ chế triển khai biến nó thành trạng thái thực; quản lý bí mật kiểm soát ai có thể sử dụng dữ liệu xác thực. Ba phần này phối hợp với nhau, không thay thế cho nhau.

