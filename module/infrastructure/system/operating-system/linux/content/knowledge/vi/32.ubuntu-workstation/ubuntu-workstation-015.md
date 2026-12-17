# Dựng máy trạm lập trình Ubuntu từ danh sách gói, phiên bản công cụ và cấu hình người dùng đã tách bí mật

## 1. Mục tiêu và phạm vi

Một máy “đã cài đủ phần mềm” chưa chắc là một máy trạm có thể dựng lại. Khi đổi máy, cần biết cài **gói nào, từ nguồn nào, theo chính sách phiên bản nào**, cấu hình nào có thể chia sẻ và dữ liệu nào phải khôi phục riêng.

Bài này thuộc phần **Máy trạm Ubuntu** của module quản trị Linux. Sau bài học, bạn có thể:

- Mô tả môi trường mong muốn bằng danh sách gói và điều kiện nền tảng.
- Phân biệt phiên bản do dự án yêu cầu với phiên bản thực sự đang chạy.
- Cài công cụ hệ thống bằng APT mà không thay thế Python hệ thống.
- Áp dụng cấu hình người dùng có kiểm soát, không sao chép cả thư mục home.
- Tách bí mật khỏi kho cấu hình, kiểm tra chức năng và ghi nhận sai lệch khi dựng máy thứ hai.

Ví dụ sử dụng **Ubuntu Desktop 24.04 LTS, kiến trúc amd64, Bash**, với Git, bộ biên dịch C và Python 3.12. Đây là nền tảng thực hành được chọn, không phải khẳng định bản Ubuntu mới nhất. Không thực hiện nâng cấp LTS, đổi nhân, chỉnh Netplan hoặc cài driver trong quy trình này. Những thay đổi đó cần kế hoạch riêng, đặc biệt trên máy đang dùng để làm việc.

> Thực hành trên máy ảo hoặc tài khoản thử nghiệm có quyền sudo. Các lệnh trong bài là hướng dẫn để người học chạy, không phải báo cáo rằng chúng đã được chạy trên một máy Ubuntu cụ thể.

## 2. Tách bốn lớp thay vì sao chép một “máy mẫu”

| Lớp | Ví dụ | Cách quản lý |
|---|---|---|
| Nền tảng | Ubuntu 24.04, amd64 | Điều kiện đầu vào; kiểm tra trước khi cài |
| Công cụ hệ thống | Git, GCC, Python từ kho Ubuntu | Danh sách gói khai báo; nhận cập nhật theo chính sách |
| Môi trường dự án | Python 3.12, thư viện ứng dụng | Kiểm tra runtime; môi trường ảo và tệp khóa của từng dự án |
| Người dùng | Tùy chọn Git, trình soạn thảo, token | Chia cấu hình dùng chung và dữ liệu riêng |

Cần thêm hai loại hồ sơ:

- **Trạng thái mong muốn**: các đầu vào đã được duyệt, dùng để dựng máy.
- **Trạng thái quan sát được**: phiên bản, đường dẫn và kết quả kiểm thử sau khi dựng.

Một tệp ghi nhận phiên bản không tự động trở thành tệp khóa cài đặt. Một máy có cùng tên gói nhưng khác nguồn kho, kiến trúc hoặc thời điểm cập nhật có thể nhận các bản khác nhau.

### 2.1. Mức tái lập phải được nói rõ

Trong bài này, mục tiêu là **tái lập chức năng trên cùng dòng Ubuntu**, đồng thời cho phép gói hệ thống nhận bản vá. Không hứa tái tạo toàn bộ máy giống từng byte.

Có thể tăng mức kiểm soát theo nhu cầu:

1. Danh sách gói: công cụ hiện diện, dùng phiên bản ứng viên của kho.
2. Ràng buộc runtime: ví dụ ứng dụng phải chạy Python 3.12, không chấp nhận 3.10.
3. Khóa phụ thuộc dự án: ghi chính xác các phụ thuộc trực tiếp, gián tiếp và thông tin kiểm tra phù hợp với hệ sinh thái.
4. Môi trường đóng băng: ảnh máy ảo hoặc kho snapshot có quản trị và quy trình cập nhật riêng.

Không nên giữ nguyên mọi gói hệ thống vô thời hạn chỉ để tránh thay đổi. Khi cần runtime khác mặc định Ubuntu, dùng môi trường riêng được hỗ trợ và được nhóm duyệt, thay vì đổi liên kết `/usr/bin/python3` hoặc trộn kho của nhiều bản Ubuntu.

## 3. Thiết kế bộ đầu vào

Một bộ dựng máy tối thiểu nên có cấu trúc như sau:

~~~text
ubuntu-dev-blueprint/
├── manifests/
│   ├── platform.tsv       # Ubuntu, bản phát hành, kiến trúc, Python minor
│   └── apt.list           # Một tên gói mỗi dòng
├── user/
│   └── git.conf           # Cấu hình không chứa bí mật
├── scripts/
│   ├── packages.sh        # Kiểm tra nền tảng, xem trước, áp dụng
│   └── verify.sh          # Kiểm tra công cụ, runtime, chức năng
├── demo/                  # Mã thử vô hại, không cần tài khoản mạng
├── reports/               # Bằng chứng cục bộ, không mặc định chia sẻ
└── .gitignore
~~~

Bên ngoài kho này có thể có:

~~~text
~/.config/ubuntu-dev-lab/       # Cấu hình đã triển khai cho người dùng
~/.local/state/ubuntu-dev-lab/  # Bản sao lưu cấu hình cá nhân
~/.ssh/                       # Khóa riêng, không đưa vào blueprint
~~~

**Không thu thập mọi thứ để “cho đầy đủ”.** Không cần xuất toàn bộ biến môi trường, lịch sử shell, tệp cấu hình cloud, cookie trình duyệt hoặc thông tin mạng để chứng minh GCC và Python hoạt động.

### 3.1. Quy tắc đối với đầu vào

- Dùng tên gói thực, không dùng lệnh shell trong danh sách.
- Đầu vào từ đồng nghiệp hay Internet vẫn phải được đọc và duyệt trước khi chạy.
- Tránh `curl ... | sudo bash`, kho PPA không rõ trách nhiệm và script cài đặt tự chọn “latest”.
- Một công cụ nên có một nguồn cài đặt chính. Nếu APT, Snap và bộ quản lý runtime cùng cung cấp một tên lệnh, phải kiểm tra thứ tự `PATH`.
- Tệp chứa dữ liệu không được tự động `source` như mã shell. Ngoại lệ trong ví dụ là `/etc/os-release` của chính hệ điều hành đã tin cậy, để lấy thông tin nền tảng.

## 4. Tình huống thực hành: máy trạm C và Python tối thiểu

### 4.1. Đầu vào và tiêu chí chấp nhận

Nhóm cần dựng máy cho một lập trình viên với các điều kiện:

| Điều kiện | Giá trị |
|---|---|
| Hệ điều hành | Ubuntu 24.04 LTS |
| Kiến trúc gói | amd64 |
| Python được ứng dụng hỗ trợ | Nhánh 3.12 |
| Công cụ | Git, GCC/Make, Python venv, CA certificates |
| Cấu hình dùng chung | Nhánh Git mới tên main; editor là nano |
| Bí mật | Không cần cho bài kiểm thử |
| Kiểm thử | Biên dịch chương trình C; chạy kiểm thử Python trong venv |

Gói `python3` của Ubuntu Noble thuộc dòng Python 3.12. Số bản vá và phiên bản gói Debian có thể thay đổi; vì thế bài kiểm tra nhánh runtime và ghi nhận số phiên bản thực tế, không chép cứng một số bản vá từ tài liệu. [Thông tin gói Python của Ubuntu Noble](https://packages.ubuntu.com/noble/amd64/python3).

### 4.2. Kiểm tra trước khi tạo đầu vào

Mở Terminal bằng người dùng bình thường. Chạy khối sau bằng Bash:

~~~bash
bash <<'BASH'
set -euo pipefail
if [ "$EUID" -eq 0 ]; then
    echo "Không chạy toàn bộ quy trình bằng root." >&2
    exit 1
fi
. /etc/os-release
printf 'OS: %s %s\n' "$ID" "$VERSION_ID"
printf 'Kiến trúc gói: %s\n' "$(dpkg --print-architecture)"
test "$ID" = ubuntu
test "$VERSION_ID" = 24.04
test "$(dpkg --print-architecture)" = amd64
echo "PASS: đúng nền tảng của bài."
BASH
~~~

Nếu kiểm tra thất bại, dừng và chọn máy đúng nền tảng. Không sửa thông tin nhận diện hệ điều hành để vượt kiểm tra. Với máy arm64, cần bộ đầu vào riêng đã kiểm chứng, không chỉ đổi tên kiến trúc rồi coi như tương đương.

Trước thay đổi gói, nên có snapshot máy ảo hoặc bản sao lưu phù hợp. Snapshot và sao lưu cấu hình giải quyết các rủi ro khác nhau; ghi lại phiên bản không thay thế được cả hai.

### 4.3. Tạo thư mục mới, không ghi đè bài cũ

Các khối tiếp theo được chạy lần lượt trong **cùng một Terminal Bash**. Thư mục ngẫu nhiên giúp tránh đè lên một bộ cấu hình đang có:

~~~bash
WORKSHOP=$(mktemp -d "$HOME/ubuntu-dev-blueprint.XXXXXX")
cd "$WORKSHOP"
mkdir manifests user scripts reports demo

printf 'ubuntu\t24.04\tamd64\t3.12\n' > manifests/platform.tsv

cat > manifests/apt.list <<'EOF'
build-essential
ca-certificates
git
nano
python3
python3-venv
EOF

cat > user/git.conf <<'EOF'
[init]
    defaultBranch = main
[core]
    editor = nano
EOF

cat > .gitignore <<'EOF'
/reports/
/demo/.venv/
/demo/build/
/demo/.git/
.env
.env.*
!.env.example
*.local
EOF

printf 'Thư mục bài thực hành: %s\n' "$WORKSHOP"
~~~

`platform.tsv` có đúng một dòng, bốn trường phân cách bằng tab theo thứ tự: ID hệ điều hành, phiên bản Ubuntu, kiến trúc, Python major.minor. Đây là định dạng nhỏ dành cho ví dụ, không phải chuẩn phổ quát.

Bộ gói cố ý nhỏ: `build-essential` cung cấp bộ công cụ biên dịch cơ bản; `python3-venv` phục vụ tạo môi trường dự án. Không cài database, dịch vụ SSH server hoặc container daemon nếu nhu cầu chưa đòi hỏi chúng.

## 5. Cài đặt theo hai pha: xem trước và áp dụng

### 5.1. Vì sao không dùng bản xuất toàn bộ gói làm đầu vào chính?

`dpkg` biết những gói đang có, nhưng một danh sách toàn bộ máy có thể chứa driver, thư viện phụ thuộc, gói cũ và phần mềm không liên quan. Danh sách **gói trực tiếp cần thiết** giúp giải thích được ý định; bản kê toàn bộ chỉ nên là bằng chứng bổ sung khi thật sự cần.

APT quản lý phụ thuộc và cài gói từ các nguồn đã cấu hình. Trước khi cài, cập nhật chỉ mục và xem nguồn ứng viên. Việc cập nhật chỉ mục không đồng nghĩa nâng cấp toàn bộ máy. [Hướng dẫn quản lý gói Ubuntu](https://ubuntu.com/server/docs/how-to/software/package-management/).

### 5.2. Script có giới hạn rõ ràng

Tạo `scripts/packages.sh`:

~~~bash
cat > scripts/packages.sh <<'BASH'
#!/usr/bin/env bash
set -euo pipefail

cd -- "$(dirname -- "$0")/.."
mode="$1"
if [ "$mode" != plan ] && [ "$mode" != apply ]; then
    echo "Cách dùng: bash scripts/packages.sh plan|apply" >&2
    exit 2
fi
if [ "$EUID" -eq 0 ]; then
    echo "Chạy script bằng user thường; chỉ APT mới dùng sudo." >&2
    exit 1
fi

IFS=$'\t' read -r wanted_id wanted_os wanted_arch wanted_python \
    < manifests/platform.tsv
. /etc/os-release
test "$ID" = "$wanted_id"
test "$VERSION_ID" = "$wanted_os"
test "$(dpkg --print-architecture)" = "$wanted_arch"

mapfile -t packages < manifests/apt.list
test "${#packages[@]}" -gt 0
for package in "${packages[@]}"; do
    # Định dạng hẹp của bài: không option, wildcard, phiên bản hay dòng trống.
    if [[ ! "$package" =~ ^[a-z0-9][a-z0-9-]*[a-z0-9]$ ]]; then
        printf 'Tên gói không hợp lệ: %s\n' "$package" >&2
        exit 1
    fi
done

if [ "$mode" = plan ]; then
    apt-cache policy "${packages[@]}"
    apt-get --simulate --no-remove install "${packages[@]}"
else
    sudo apt-get --no-remove install "${packages[@]}"
fi
BASH
~~~

Đọc lại script trước khi chạy. Trong phiên Bash này:

~~~bash
sudo apt-get -o APT::Update::Error-Mode=any update
bash scripts/packages.sh plan
~~~

Chỉ tiếp tục nếu chỉ mục cập nhật thành công. Đọc kế hoạch: gói nào được cài mới, gói nào được nâng cấp, dung lượng và nguồn kho. Nếu thấy kho bên thứ ba ngoài dự kiến, lỗi chữ ký, xung đột hay đề xuất bất thường, dừng để xử lý nguyên nhân.

Sau khi duyệt:

~~~bash
bash scripts/packages.sh apply
~~~

Script không dùng `-y` nên APT vẫn hỏi xác nhận khi cần. `--no-remove` chặn kế hoạch cần gỡ gói, nhưng không biến cài đặt thành thao tác không có tác dụng phụ: gói và phụ thuộc vẫn có thể được cài hoặc nâng cấp.

Trong script, ưu tiên `apt-get`/`apt-cache` thay vì phân tích đầu ra giao diện tương tác `apt`. Đây cũng là hướng dẫn của tài liệu APT về sử dụng trong script. [apt(8)](https://manpages.debian.org/bookworm/apt/apt.8.en.html).

### 5.3. Chạy lại có an toàn tuyệt đối không?

Không. Script có tính lặp lại ở mức gửi cùng yêu cầu gói, nhưng kho có thể thay đổi giữa hai lần chạy. Nếu gói đã có bản mới, lần chạy sau có thể nâng cấp chúng. Kế hoạch mô phỏng cũng không khóa trạng thái kho cho lần áp dụng sau đó.

“Idempotent” không có nghĩa là:

- Hoàn nguyên được mọi thay đổi.
- Không cần xem kế hoạch.
- Môi trường không thay đổi theo thời gian.
- Có thể chạy một script chưa đọc với quyền quản trị.

Nếu APT hoặc `dpkg` đang bị tiến trình cập nhật khác sử dụng, chờ tiến trình đó hoàn tất. Không xóa tệp khóa để ép chạy song song.

## 6. Kiểm tra phiên bản và chức năng trước khi cấu hình cá nhân

### 6.1. Tạo kiểm thử không cần dịch vụ ngoài

~~~bash
cat > demo/hello.c <<'EOF'
#include <stdio.h>

int main(void) {
    puts("ubuntu-dev-ok");
    return 0;
}
EOF

cat > demo/test_runtime.py <<'EOF'
import sys
import unittest

class WorkstationTest(unittest.TestCase):
    def test_python_branch(self):
        self.assertEqual(sys.version_info[:2], (3, 12))

    def test_small_calculation(self):
        self.assertEqual(sum([2, 3, 5]), 10)

if __name__ == "__main__":
    unittest.main()
EOF
~~~

Tạo `scripts/verify.sh`:

~~~bash
cat > scripts/verify.sh <<'BASH'
#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")/.."

IFS=$'\t' read -r wanted_id wanted_os wanted_arch wanted_python \
    < manifests/platform.tsv
. /etc/os-release
test "$ID" = "$wanted_id"
test "$VERSION_ID" = "$wanted_os"
test "$(dpkg --print-architecture)" = "$wanted_arch"

for command in git gcc make python3 nano; do
    command -v "$command"
done

# Chủ động dùng interpreter do Ubuntu quản lý trong ví dụ này.
actual_python=$(/usr/bin/python3 -c \
    'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")')
test "$actual_python" = "$wanted_python"

/usr/bin/git --version
/usr/bin/gcc --version
/usr/bin/make --version
/usr/bin/python3 --version

mkdir -p demo/build
/usr/bin/gcc -Wall -Wextra -Werror demo/hello.c -o demo/build/hello
test "$(demo/build/hello)" = ubuntu-dev-ok

if [ ! -e demo/.venv ]; then
    /usr/bin/python3 -m venv demo/.venv
fi
test -x demo/.venv/bin/python
demo/.venv/bin/python -c \
    'import sys; assert sys.prefix != sys.base_prefix'
demo/.venv/bin/python demo/test_runtime.py

echo "PASS: nền tảng, bộ biên dịch và Python venv."
BASH

bash scripts/verify.sh
~~~

Kết quả đạt yêu cầu gồm chương trình C trả đúng chuỗi, kiểm thử Python báo `OK` và dòng `PASS` cuối cùng. Không coi chỉ `python3 --version` hoặc mã thoát của APT là đủ.

Script dùng đường dẫn `/usr/bin` cho các công cụ chính để tránh một runtime khác trong `PATH` vô tình che khuất bản Ubuntu. Đồng thời, `command -v` cho biết người dùng gõ tên lệnh trần sẽ gọi tới đâu. Nếu hai đường dẫn khác nhau, cần giải thích được trước khi làm việc với dự án.

### 6.2. Không sao chép venv sang máy mới

Môi trường ảo được tạo từ interpreter nền và chứa các đường dẫn gắn với môi trường đó. Không commit `.venv` hoặc sao chép nó như một runtime độc lập; dựng lại tại đường dẫn đích. Không bắt buộc kích hoạt môi trường nếu gọi trực tiếp `demo/.venv/bin/python` như ví dụ. [Tài liệu Python venv](https://docs.python.org/3.12/library/venv.html).

Bài thực hành chỉ dùng thư viện chuẩn nên không tải gói từ PyPI. Với dự án thật:

- Khóa phụ thuộc bằng cơ chế phù hợp của dự án.
- Ghi rõ phiên bản interpreter, không chỉ danh sách thư viện.
- Cài trong venv bằng `python -m pip` của chính môi trường đó.
- Không dùng `sudo pip install` để sửa thư viện Python hệ thống.
- Không giả định `pip freeze` là mô tả đầy đủ hệ điều hành, compiler hoặc thư viện native.

Nếu venv đã tồn tại nhưng sai nhánh Python, dừng và kiểm tra. Chỉ xóa hoặc đổi tên **đúng thư mục môi trường đã xác minh** rồi dựng lại; không xóa cây thư mục dự án để “làm sạch”.

## 7. Triển khai cấu hình người dùng mà không đưa bí mật vào kho

### 7.1. Cấu hình dùng chung khác danh tính và thông tin xác thực

`user/git.conf` chỉ chứa quy ước làm việc. Không đặt vào đó:

- Token, mật khẩu, khóa riêng SSH.
- URL remote chứa tên đăng nhập và token.
- Cấu hình proxy có thông tin xác thực.
- Đường dẫn riêng của một máy được giả định tồn tại trên mọi máy.

Tên và email tác giả Git không phải mật khẩu, nhưng vẫn là dữ liệu cá nhân. Không chép danh tính của người tạo blueprint cho mọi thành viên. Mỗi người đặt danh tính phù hợp tại phạm vi cá nhân hoặc dự án.

Git hỗ trợ tệp cấu hình ở nhiều phạm vi và cơ chế include. Ví dụ dưới đây triển khai một tệp riêng và thử nó **chỉ trên repository demo**, tránh thay đổi ngay mọi repository của người dùng. [git-config](https://git-scm.com/docs/git-config).

### 7.2. Triển khai một tệp riêng, từ chối ghi đè khác biệt

Chạy khối sau từ thư mục blueprint:

~~~bash
bash <<'BASH'
set -euo pipefail
config_dir="${XDG_CONFIG_HOME:-$HOME/.config}/ubuntu-dev-lab"
config_file="$config_dir/git.conf"

mkdir -p -- "$config_dir"
if [ -e "$config_file" ] || [ -L "$config_file" ]; then
    if [ -L "$config_file" ] || ! cmp -s user/git.conf "$config_file"; then
        echo "Đích đã có dữ liệu khác hoặc là symlink; dừng để so sánh." >&2
        exit 1
    fi
else
    install -m 0644 user/git.conf "$config_file"
fi

git -c include.path="$config_file" init demo
git -C demo config --local include.path "$config_file"

test "$(git -C demo config --get core.editor)" = nano
test "$(git -C demo symbolic-ref --short HEAD)" = main
echo "PASS: cấu hình người dùng được áp dụng cho demo."
BASH
~~~

Với đích giống hệt, lần chạy lại không ghi đè. Với đích khác, dừng để quyết định giữ bản nào. Chính sách này phù hợp giai đoạn đầu khi chưa có bộ quản lý dotfiles.

Nếu cấu hình Git sẵn có chứa `includeIf` hoặc giá trị local ghi đè, kiểm tra nguồn của **đúng khóa liên quan**:

~~~bash
git -C demo config --show-origin --get core.editor
git -C demo config --show-origin --get init.defaultBranch
~~~

Tránh xuất và chia sẻ toàn bộ cấu hình Git vì các khóa khác có thể chứa dữ liệu riêng.

### 7.3. Khi muốn dùng cho mọi repository

Đây là bước tùy chọn, không cần để hoàn thành bài. Trước tiên:

1. Sao lưu riêng các tệp cấu hình global đang có, thường là `~/.gitconfig` và/hoặc `$XDG_CONFIG_HOME/git/config`.
2. Giữ bản sao lưu ngoài repository, quyền truy cập chỉ dành cho người dùng.
3. So sánh các khóa trùng và hiểu rằng local config có thể ưu tiên hơn global.
4. Chỉ thêm include nếu đường dẫn chưa có; không ghi đè toàn bộ tệp global.

Lệnh tích hợp sau dùng Git để cập nhật cấu hình, không nối một khối văn bản tùy ý vào `.bashrc`:

~~~bash
config_file="${XDG_CONFIG_HOME:-$HOME/.config}/ubuntu-dev-lab/git.conf"
if ! git config --global --get-all include.path | grep -Fxq -- "$config_file"; then
    git config --global --add include.path "$config_file"
fi
~~~

Khối này không tự tạo sao lưu, nên chỉ chạy sau khi đã hoàn thành bước sao lưu ở trên. Nếu không cần thay đổi phạm vi toàn cục, giữ cấu hình demo như phần trước.

Với cấu hình shell hoặc editor, áp dụng cùng nguyên tắc: quản lý một phần nhỏ có tên rõ ràng, tránh ghi đè cấu hình cá nhân và không tự nạp một tệp lạ chỉ vì nó có đuôi `.env`.

## 8. Bí mật phải có vòng đời riêng

### 8.1. Tách bí mật không chỉ là thêm .gitignore

`.gitignore` chủ yếu ngăn các tệp chưa được theo dõi bị đưa vào Git theo cách thông thường. Nó không bảo vệ tệp đã tracked, không mã hóa dữ liệu và không thu hồi bí mật trong commit cũ. [gitignore](https://git-scm.com/docs/gitignore).

Mô hình nên dùng:

| Loại dữ liệu | Lưu trong blueprint? | Cách đưa sang máy mới |
|---|---|---|
| Tên biến cần có, mô tả cách đăng nhập | Có | Tài liệu hoặc mẫu không có giá trị thật |
| Tùy chọn editor, alias vô hại | Có, sau khi rà soát | Cấu hình có phiên bản |
| Khóa riêng, token API | Không | Kho bí mật hoặc kênh cấp phát được phê duyệt |
| Cấu hình người dùng chứa địa chỉ nội bộ | Không mặc định | Bản riêng theo chính sách của nhóm |
| Báo cáo có hostname, đường dẫn cá nhân | Không mặc định | Rà soát, giảm thông tin trước khi chia sẻ |

Không chọn `credential.helper store` chỉ vì muốn dựng máy nhanh: helper này lưu thông tin xác thực dạng văn bản thuần. Dùng cơ chế xác thực và kho lưu trữ an toàn được tổ chức hỗ trợ. [git-credential-store](https://git-scm.com/docs/git-credential-store).

### 8.2. Quyền tệp và kênh lộ thường gặp

Nếu một ứng dụng buộc phải dùng tệp bí mật cục bộ, để tệp ngoài repository, thư mục riêng tư và quyền phù hợp, thường là thư mục `0700`, tệp `0600`. Đây không phải mã hóa và không ngăn được người dùng có quyền quản trị.

Không:

- Gõ token trực tiếp trong lệnh có thể vào history.
- Bật `set -x` khi xử lý thông tin xác thực.
- Ghi token vào log hoặc đính kèm cả `.env` để nhờ hỗ trợ.
- Dùng `env`/`printenv` làm báo cáo dựng máy rồi commit.
- Sao lưu cả `~/.ssh` vào một kho cấu hình dùng chung.

Nếu phát hiện bí mật đã vào Git, ưu tiên **thu hồi hoặc xoay vòng tại nơi phát hành**. Xóa dòng ở commit mới không làm bí mật cũ mất hiệu lực. Sau đó xử lý lịch sử và các bản sao theo quy trình của nhóm.

Trong bài này, không cần tạo token giả lẫn token thật. Cách an toàn nhất cho một kiểm thử không cần bí mật là không đưa bí mật vào luồng làm việc.

## 9. Ghi nhận phiên bản thực tế và phát hiện sai lệch

Sau khi cài và kiểm thử thành công, tạo báo cáo tối thiểu:

~~~bash
bash <<'BASH'
set -euo pipefail
mkdir -p reports
report_dir=$(mktemp -d "$PWD/reports/run.XXXXXX")

{
    date -u '+checked_at_utc=%Y-%m-%dT%H:%M:%SZ'
    . /etc/os-release
    printf 'os=%s\nversion=%s\n' "$ID" "$VERSION_ID"
    printf 'architecture=%s\n' "$(dpkg --print-architecture)"
    printf 'kernel=%s\n' "$(uname -r)"
    /usr/bin/git --version
    /usr/bin/gcc -dumpfullversion
    /usr/bin/python3 --version
    demo/.venv/bin/python -m pip --version
} > "$report_dir/tools.txt"

mapfile -t packages < manifests/apt.list
LC_ALL=C dpkg-query -W \
    -f='${binary:Package}\t${Version}\t${Architecture}\t${db:Status-Status}\n' \
    "${packages[@]}" | LC_ALL=C sort > "$report_dir/packages.tsv"

bash scripts/verify.sh > "$report_dir/verify.log" 2>&1
sha256sum manifests/platform.tsv manifests/apt.list user/git.conf \
    scripts/packages.sh scripts/verify.sh demo/hello.c demo/test_runtime.py \
    > "$report_dir/inputs.sha256"

printf 'Báo cáo cục bộ: %s\n' "$report_dir"
BASH
~~~

`dpkg-query -W` cho phép chọn các trường dữ liệu phục vụ bản kê; khác với đầu ra bảng dành cho người đọc. Bản kê trên chỉ lấy gói trực tiếp được khai báo, **không phải khóa toàn bộ cây phụ thuộc**. [dpkg-query(1)](https://manpages.debian.org/bookworm/dpkg/dpkg-query.1.en.html).

Không ghi nhận số phiên bản hư cấu trong tài liệu. Hãy giữ kết quả đo của chính máy và thời điểm kiểm tra. Nếu bước verify thất bại, khối dừng trước khi in vị trí báo cáo thành công; mở `verify.log` trong thư mục run mới tạo để chẩn đoán.

Khi dựng máy thứ hai:

1. Dùng cùng phiên bản bộ đầu vào, kiểm tra nền tảng.
2. Xem trước và áp dụng gói từ kho đã duyệt.
3. Dựng lại venv, không mang venv máy cũ sang.
4. Chạy kiểm thử, tạo báo cáo mới.
5. So sánh `packages.tsv`, `tools.txt` và checksum đầu vào.
6. Phân loại khác biệt: bản vá được phép, runtime không được phép, nguồn cài bất thường hoặc kiểm thử thất bại.

Không tự cập nhật “bản chuẩn” chỉ để làm biến mất khác biệt. Bản chuẩn phải có người hoặc quy trình chịu trách nhiệm chấp nhận thay đổi.

### 9.1. Muốn cài đúng một phiên bản APT thì sao?

APT hỗ trợ cú pháp `tên-gói=phiên-bản`, nhưng phiên bản đó phải có trong nguồn phù hợp và phải giải được phụ thuộc. Đừng suy số phiên bản gói từ `git --version` vì phiên bản Debian có thể chứa epoch và hậu tố Ubuntu. [apt-get(8)](https://manpages.debian.org/bookworm/apt/apt-get.8.en.html).

Trước khi áp dụng chính sách khóa, cần trả lời:

- Kho có giữ các phiên bản đó đủ lâu không?
- Có giữ đúng kiến trúc và các phụ thuộc đi kèm không?
- Ai kiểm thử, mở khóa và nhận bản vá bảo mật?
- Nếu phiên bản không còn, quy trình phải dừng hay được đổi phiên bản?

Bản kê quan sát không giải quyết các câu hỏi đó. Không dùng `apt-mark hold` cho toàn bộ hệ điều hành như một cách thay thế quản trị phiên bản.

### 9.2. Nếu nhóm cần ứng dụng Snap

Ví dụ chính không thêm Snap. Nếu bổ sung IDE hoặc ứng dụng đóng gói Snap, mô tả riêng tên snap, publisher, channel/track, confinement và chính sách cập nhật đã được duyệt.

Phân biệt:

- **Version**: nhãn phiên bản do publisher cung cấp.
- **Revision**: nhận diện bản upload của snap.
- **Channel**: luồng phát hành được theo dõi, không phải khóa một bản bất biến.

Có thể ghi nhận `snap list` cục bộ và xem `snap info tên-snap` trước khi chọn nguồn. Snaps tự cập nhật; cùng channel không bảo đảm cùng revision ở hai thời điểm. Không tắt cập nhật lâu dài chỉ để báo cáo hai máy giống nhau. [Channels](https://snapcraft.io/docs/channels/), [revisions](https://snapcraft.io/docs/explanation/how-snaps-work/revisions/), [quản lý cập nhật Snap](https://snapcraft.io/docs/how-to-guides/manage-snaps/manage-updates/).

## 10. Bảng chẩn đoán nhanh

| Hiện tượng | Kiểm tra trước | Cách xử lý phù hợp |
|---|---|---|
| Sai bản Ubuntu hoặc kiến trúc | `/etc/os-release`, `dpkg --print-architecture` | Dừng; dùng nền tảng đúng hoặc duyệt bộ đầu vào mới |
| Không tìm thấy gói | Tên trong manifest, kết quả update, kho được bật | Sửa nguyên nhân, không thêm PPA ngẫu nhiên |
| APT muốn gỡ gói | Kế hoạch mô phỏng, xung đột và nguồn kho | Dừng để phân tích; không bỏ `--no-remove` cho qua |
| Lệnh gõ tay khác bản đã kiểm thử | `command -v`, `type -a`, phiên shell đang mở | Xác định nguồn cài và thứ tự PATH |
| Tạo venv lỗi | Gói `python3-venv`, đúng interpreter, dung lượng | Bổ sung đúng gói Ubuntu; không sửa Python hệ thống |
| Venv sai Python | `.venv/bin/python --version` | Dựng lại đúng môi trường sau khi xác minh đường dẫn |
| Cấu hình đích khác blueprint | `cmp`, diff riêng trên máy | Sao lưu và hợp nhất; không ghi đè im lặng |
| Git dùng editor khác | `--show-origin --get core.editor` | Kiểm tra ghi đè ở phạm vi local/include |
| Hai máy khác bản vá | Bản kê, nguồn kho, ngày dựng | Đánh giá theo chính sách; chạy kiểm thử lại |
| Bí mật đã bị commit | Phạm vi lộ và nơi cấp token | Thu hồi/xoay vòng trước, xử lý lịch sử sau |

Nếu thay đổi cấu hình gây lỗi, khôi phục bản sao lưu đã xác minh hoặc bỏ chính include được thêm cho bài. Nếu thay đổi gói gây lỗi, không tự gỡ mọi thứ trong `apt.list`: một số gói có thể đã tồn tại và đang được phần mềm khác sử dụng. Xem kế hoạch, nhật ký APT và snapshot thay vì coi danh sách gói là danh sách an toàn để xóa.

## 11. Bài tập tự thực hành

### Đề bài

Dùng một máy ảo Ubuntu 24.04 amd64 sạch và bộ đầu vào của bài:

1. Giải thích vì sao `apt.list` và `packages.tsv` không có cùng vai trò.
2. Dựng máy, áp dụng cấu hình Git cho demo và chạy kiểm thử.
3. Chạy lại pha plan. Ghi nhận có thay đổi được đề xuất hay không, không giả định trước kết quả.
4. Thay `3.12` trong đầu vào nền tảng thành `3.10` rồi chạy verify. Không thay interpreter hệ thống.
5. Khôi phục đầu vào đúng, sửa riêng tệp cấu hình đã triển khai để khác mẫu rồi thử lại bước triển khai.
6. Chỉ ra những dữ liệu được phép và không được phép đưa vào một kho dùng chung.
7. Viết ngắn chính sách: cập nhật gói hệ thống, runtime chấp nhận, bằng chứng cần có khi đổi phiên bản.

### Tự đối chiếu

- `apt.list` là ý định cài đặt; `packages.tsv` là quan sát theo thời điểm, kiến trúc và kho.
- Ca sai phiên bản phải bị chặn; cài đặt xong nhưng runtime sai vẫn không đạt.
- Script triển khai phải dừng khi cấu hình đích khác, không tự làm mất chỉnh sửa cá nhân.
- Bài kiểm thử không cần token hoặc tài khoản ngoài.
- Không chia sẻ reports một cách mặc định; rà soát nội dung trước khi gửi.
- Cấu hình có thể dựng lại, venv có thể tạo lại, còn bí mật được cấp lại hoặc khôi phục bằng quy trình riêng.
- Mục tiêu là một máy làm việc đúng yêu cầu và còn bảo trì được, không phải đóng băng một máy đã cũ.

## 12. Checklist nghiệm thu

- [ ] Nền tảng và kiến trúc khớp bộ đầu vào.
- [ ] Danh sách gói ngắn, có lý do, nguồn kho đã được xem xét.
- [ ] Pha xem trước không có thay đổi ngoài dự kiến.
- [ ] Không chạy toàn bộ bootstrap bằng root.
- [ ] Runtime Python đúng nhánh; không thay `/usr/bin/python3`.
- [ ] C và Python vượt kiểm thử chức năng.
- [ ] Cấu hình người dùng được áp dụng đúng phạm vi, không ghi đè khác biệt.
- [ ] Bí mật, venv và báo cáo riêng không nằm trong bộ đầu vào chia sẻ.
- [ ] Có bản kê phiên bản và dấu vết kiểm thử của lần dựng.
- [ ] Có cách xử lý thay đổi và khôi phục trước khi mở rộng sang máy thật.

