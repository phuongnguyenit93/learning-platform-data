# Khôi phục môi trường lập trình trên máy mới và kiểm tra bằng bản dựng cùng bộ kiểm thử của dự án mẫu

## Mục tiêu và phạm vi

Trong chương **Máy trạm Ubuntu** của module **OPERATING_SYSTEM_LINUX**, khôi phục môi trường lập trình không chỉ là cài lại trình soạn thảo. Đích đến là một máy Ubuntu mới có thể lấy đúng mã nguồn, tạo bản dựng mới và chạy đúng bộ kiểm thử mà dự án yêu cầu.

Sau bài này, bạn có thể:

- Phân biệt dữ liệu cần mang sang với dữ liệu nên tái tạo.
- Lập danh sách công cụ, phiên bản và điều kiện hệ thống để phục hồi.
- Dùng APT cài bộ công cụ nền trên Ubuntu.
- Chuyển một dự án mẫu bằng Git bundle, đối chiếu commit và tính toàn vẹn.
- Dựng từ thư mục đầu ra mới, chạy kiểm thử và giữ bằng chứng nghiệm thu.

Bài thực hành dùng **Ubuntu 24.04 LTS**, terminal Bash, tài khoản thường có quyền sudo và một dự án C nhỏ với GCC, CMake, CTest. Ví dụ không cần máy chủ Git, không tải thư viện từ Internet trong lúc dựng, không mở cổng mạng và không cài chương trình mẫu vào hệ thống. Internet chỉ cần cho bước cài công cụ qua APT.

Các đầu ra trong bài là **kết quả dự kiến để tự đối chiếu**, không phải biên bản chạy trên máy của bạn. Đây là phục hồi ở mức tương đương chức năng, không phải cam kết tạo tệp nhị phân giống nhau từng byte.

## 1. Xác định thế nào là khôi phục thành công

Một môi trường lập trình có nhiều lớp:

| Lớp | Cần biết hoặc giữ lại | Cách xác nhận trên máy mới |
|---|---|---|
| Hệ điều hành | Bản Ubuntu, kiến trúc CPU, yêu cầu đặc biệt | Đọc thông tin hệ điều hành và kiến trúc |
| Công cụ nền | Trình biên dịch, công cụ dựng, Git, nguồn cài | Ghi đường dẫn và phiên bản thực tế |
| Mã nguồn | Kho, nhánh, commit đã kiểm chứng | Đối chiếu commit; cây làm việc sạch |
| Phụ thuộc | Tệp khai báo, tệp khóa nếu có, thư viện hệ thống | Cài theo khai báo, không theo trí nhớ |
| Cấu hình | Biến môi trường và cấu hình không bí mật | Kiểm tra riêng từng cấu hình cần dùng |
| Dữ liệu và bí mật | Dữ liệu mẫu, thông tin đăng nhập cần cấp lại | Tách khỏi kho mã, dùng quyền tối thiểu |
| Hành vi | Lệnh dựng, kiểm thử, chạy thử tối thiểu | Tất cả trả về thành công và có log |

**Cài xong công cụ chưa đủ.** Trình biên dịch có thể chạy được nhưng mã nguồn sai commit. Bản dựng có thể thành công nhưng kiểm thử bị tắt. Chương trình có thể in một dòng đúng nhưng các trường hợp biên vẫn sai.

Chuỗi nghiệm thu nên là:

~~~text
Đúng đầu vào
    → đúng công cụ
    → cấu hình dựng mới
    → biên dịch và liên kết
    → phát hiện đủ kiểm thử
    → chạy kiểm thử
    → chạy thử chương trình
    → lưu bằng chứng
~~~

Đổi từ amd64 sang arm64 cần dựng lại cho kiến trúc mới. Không mang tệp thực thi cũ sang rồi coi việc chạy được hoặc không chạy được là kết luận về toàn bộ môi trường.

## 2. Chuẩn bị trước khi bỏ máy cũ

### 2.1. Giữ đầu vào, tái tạo đầu ra

| Nên sao lưu có chọn lọc | Nên tái tạo trên máy mới |
|---|---|
| Mã nguồn đã commit, nhánh cần thiết, bản thay đổi chưa commit được xử lý riêng | Thư mục build, tệp đối tượng, tệp thực thi |
| Tệp khai báo phụ thuộc và tệp khóa | Bộ nhớ đệm tải gói |
| Lệnh dựng/kiểm thử và cấu hình dự án | Môi trường ảo có đường dẫn tuyệt đối |
| Dữ liệu mẫu đã làm sạch thông tin riêng tư | Chỉ mục của IDE và cache ngôn ngữ |
| Cấu hình shell, editor đã xem xét | Cấu hình phần cứng, driver theo máy cũ |

Không chép đè toàn bộ /etc, /usr hoặc thư mục nhà để “cho giống máy cũ”. Cách đó dễ đưa sang đường dẫn hết hiệu lực, quyền sở hữu sai, thiết lập mạng không phù hợp và bí mật không cần thiết.

Một kho Git hoặc Git bundle **không tự chứa mọi thứ của dự án**: thay đổi chưa commit, tệp bị bỏ qua, dữ liệu ngoài kho, đối tượng Git LFS và mã nguồn của submodule cần phương án riêng. Dự án mẫu trong bài không dùng các thành phần này. Git bundle chuyển đối tượng và tham chiếu Git; có thể clone từ bundle mà không cần máy chủ Git. Xem [tài liệu Git bundle](https://git-scm.com/docs/git-bundle).

### 2.2. Bản kê là bằng chứng, không phải lệnh cài lại mù quáng

Một bản kê hữu ích ghi:

- Bản Ubuntu, kiến trúc, ngày thu thập.
- Công cụ nào do APT cung cấp, công cụ nào do Snap hoặc cơ chế riêng cung cấp.
- Phiên bản thực tế và đường dẫn thực thi.
- Commit nguồn, lệnh dựng, cờ dựng, số kiểm thử và kết quả.
- Tên biến môi trường cần thiết, nhưng không ghi giá trị token hoặc mật khẩu.

Danh sách mọi gói trên máy cũ có thể chứa driver, nhân Linux và phần mềm không liên quan. Chỉ dùng nó để tra cứu. Ưu tiên danh sách công cụ trực tiếp của dự án, rồi để trình quản lý gói giải quyết phụ thuộc.

Nếu dự án thật cần đúng một phiên bản công cụ, phải có nguồn cài được duy trì hoặc môi trường đã chốt phiên bản. Danh sách phiên bản cũ không bảo đảm APT hôm nay còn cung cấp chúng. Cũng không nên hạ phiên bản hệ thống hoặc ngừng cập nhật bảo mật chỉ để làm hai bản kê giống nhau.

### 2.3. Xử lý thông tin đăng nhập riêng

Không đưa khóa SSH riêng, token, mật khẩu, tệp .env thật hoặc dữ liệu khách hàng vào commit hay gói bàn giao của bài thực hành. Với dự án thật, cấp lại thông tin truy cập trên máy mới theo chính sách của nhóm. Tệp cấu hình mẫu chỉ nên chứa tên biến và giá trị giả.

Trước khi chuyển máy, xác nhận có bản sao đọc được. Chưa xóa máy cũ hoặc bản sao lưu khi máy mới chưa vượt qua kiểm tra độc lập.

## 3. Cài công cụ nền trên Ubuntu

Thực hiện bước này **trên máy chuẩn bị dự án và trên máy Ubuntu mới**. Nếu chỉ dùng một máy để học, hai thư mục độc lập có thể mô phỏng khâu bàn giao, nhưng không chứng minh khả năng phục hồi trên một hệ điều hành mới cài.

Kiểm tra nền tảng:

~~~bash
cat /etc/os-release
dpkg --print-architecture
uname -r
~~~

Trong bài này, thông tin hệ điều hành cần xác nhận Ubuntu 24.04. Ghi lại kiến trúc, không đoán từ tên máy.

Cài công cụ bằng hai lệnh tương tác:

~~~bash
sudo apt update
sudo apt install build-essential cmake git
~~~

Đọc kết quả của lệnh đầu trước khi chạy lệnh sau. Nếu có lỗi kho hoặc lỗi xác thực, dừng để sửa nguyên nhân. Khi cài, xem danh sách gói APT đề xuất trước khi xác nhận.

APT update làm mới chỉ mục gói; nó không phải lệnh nâng cấp bản Ubuntu. Bài này không yêu cầu đổi bản LTS, thêm PPA hoặc thay nguồn kho. Quy trình cập nhật chỉ mục và cài gói dựa trên [hướng dẫn quản lý gói chính thức của Ubuntu](https://ubuntu.com/server/docs/how-to/software/package-management/).

Gói build-essential kéo theo các thành phần nền như GCC, Make và header phát triển thư viện C. CMake được cài riêng. Có thể kiểm tra quan hệ phụ thuộc trên [trang gói build-essential của Ubuntu 24.04](https://packages.ubuntu.com/noble/build-essential).

Kiểm tra công cụ thực tế:

~~~bash
command -v git gcc cmake ctest make
git --version
gcc --version
cmake --version
ctest --version
~~~

Dự án mẫu yêu cầu **CMake từ 3.28 trở lên**. Nếu công cụ không tồn tại hoặc bị một bản khác trong thư mục người dùng che khuất, giải quyết trước khi dựng. Script kiểm tra bên dưới cố ý dùng bộ công cụ hệ thống trong /usr/bin và /bin để không phụ thuộc alias hoặc môi trường kích hoạt từ shell cá nhân.

## 4. Ví dụ xuyên suốt: phục hồi dự án giới hạn giá trị số nguyên

### 4.1. Hợp đồng và tiêu chí nghiệm thu

Dự án **restore-demo** cung cấp hàm clamp_int: giới hạn một số nguyên vào đoạn đóng từ minimum đến maximum.

Điều kiện đầu vào của hàm: minimum không lớn hơn maximum. Đây là tiền điều kiện của API, không phải chức năng kiểm tra lỗi trong ví dụ.

| Tên kiểm thử | Dữ kiện | Kết quả đúng |
|---|---|---|
| clamp.inside | Giá trị 40, khoảng 0 đến 100 | 40 |
| clamp.below | Giá trị -5, khoảng 0 đến 100 | 0 |
| clamp.above | Giá trị 125, khoảng 0 đến 100 | 100 |
| clamp.boundaries | Hai giá trị 0 và 100, cùng khoảng 0 đến 100 | Giữ nguyên cả hai |

Chương trình chạy thử gọi hàm với 125 và in ra 100. Bộ kiểm thử có **bốn mục CTest**, trong đó mục boundaries kiểm tra cả hai đầu đoạn.

Tiêu chí hoàn tất trên máy mới:

1. Gói bàn giao nguyên vẹn và commit khớp giá trị đã ghi ở máy cũ.
2. Mã nguồn không có thay đổi chưa commit.
3. Cấu hình và dựng trong thư mục đầu ra mới thành công.
4. CTest phát hiện đúng bốn kiểm thử; cả bốn đều đạt.
5. Chương trình chạy thử in đúng 100.
6. Có log công cụ, cấu hình, dựng và kiểm thử.

### 4.2. Tạo đầu vào có thể bàn giao trên máy chuẩn bị

Đoạn sau tạo **một dự án mẫu duy nhất**. Chạy bằng tài khoản thường, không thêm sudo. Nó dừng nếu thư mục dự án đã tồn tại, thay vì ghi đè dữ liệu cũ.

~~~bash
bash <<'BASH'
set -euo pipefail
repo="$HOME/restore-demo-origin"
test ! -e "$repo"
mkdir -p "$repo/src" "$repo/tests"
cd "$repo"
git init -b main

cat > .gitignore <<'EOF'
/runs/
EOF

cat > CMakeLists.txt <<'EOF'
cmake_minimum_required(VERSION 3.28)
project(restore_demo VERSION 1.0 LANGUAGES C)
set(CMAKE_C_STANDARD 11)
set(CMAKE_C_STANDARD_REQUIRED ON)
set(CMAKE_C_EXTENSIONS OFF)

add_library(clamp STATIC src/clamp.c)
target_include_directories(clamp PUBLIC src)

add_executable(restore_demo src/main.c)
target_link_libraries(restore_demo PRIVATE clamp)

include(CTest)
if(BUILD_TESTING)
    add_executable(clamp_tests tests/test_clamp.c)
    target_link_libraries(clamp_tests PRIVATE clamp)
    add_test(NAME clamp.inside COMMAND clamp_tests inside)
    add_test(NAME clamp.below COMMAND clamp_tests below)
    add_test(NAME clamp.above COMMAND clamp_tests above)
    add_test(NAME clamp.boundaries COMMAND clamp_tests boundaries)
endif()
EOF

cat > src/clamp.h <<'EOF'
#ifndef CLAMP_H
#define CLAMP_H
/* Precondition: minimum <= maximum. */
int clamp_int(int value, int minimum, int maximum);
#endif
EOF

cat > src/clamp.c <<'EOF'
#include "clamp.h"

int clamp_int(int value, int minimum, int maximum)
{
    if (value < minimum) return minimum;
    if (value > maximum) return maximum;
    return value;
}
EOF

cat > src/main.c <<'EOF'
#include <stdio.h>
#include "clamp.h"

int main(void)
{
    printf("%d\n", clamp_int(125, 0, 100));
    return 0;
}
EOF

cat > tests/test_clamp.c <<'EOF'
#include <stdio.h>
#include <string.h>
#include "clamp.h"

static int expect_equal(int actual, int expected)
{
    if (actual == expected) return 0;
    fprintf(stderr, "expected=%d actual=%d\n", expected, actual);
    return 1;
}

int main(int argc, char **argv)
{
    if (argc != 2) return 2;
    if (strcmp(argv[1], "inside") == 0)
        return expect_equal(clamp_int(40, 0, 100), 40);
    if (strcmp(argv[1], "below") == 0)
        return expect_equal(clamp_int(-5, 0, 100), 0);
    if (strcmp(argv[1], "above") == 0)
        return expect_equal(clamp_int(125, 0, 100), 100);
    if (strcmp(argv[1], "boundaries") == 0) {
        int failures = expect_equal(clamp_int(0, 0, 100), 0);
        failures += expect_equal(clamp_int(100, 0, 100), 100);
        return failures != 0;
    }
    return 2;
}
EOF

cat > verify.sh <<'EOF'
#!/usr/bin/env bash
set -euo pipefail
export PATH=/usr/bin:/bin
export LC_ALL=C
unset CC CFLAGS CPPFLAGS LDFLAGS

cd -- "$(dirname -- "$0")"
test "$#" -eq 1
case "$1" in
    baseline|restored) run_name="$1" ;;
    *) printf 'Use: bash ./verify.sh baseline|restored\n' >&2; exit 2 ;;
esac

if test -n "$(git status --porcelain)"; then
    printf 'Working tree is not clean; stop.\n' >&2
    exit 1
fi

run_dir="$PWD/runs/$run_name"
if test -e "$run_dir"; then
    printf 'Run directory already exists; keep its evidence.\n' >&2
    exit 1
fi
mkdir -p "$run_dir/logs"
build_dir="$run_dir/build"
logs_dir="$run_dir/logs"

{
    date -u '+%Y-%m-%dT%H:%M:%SZ'
    cat /etc/os-release
    dpkg --print-architecture
    uname -r
    git rev-parse HEAD
    command -v git gcc cmake ctest make
    gcc --version
    cmake --version
    ctest --version
    dpkg-query -W build-essential gcc libc6-dev make cmake git
} > "$logs_dir/environment.txt"

cmake -S . -B "$build_dir" -G "Unix Makefiles" \
    -DCMAKE_C_COMPILER=/usr/bin/gcc \
    -DCMAKE_BUILD_TYPE=Debug -DBUILD_TESTING=ON \
    2>&1 | tee "$logs_dir/configure.txt"

cmake --build "$build_dir" --parallel 2 \
    2>&1 | tee "$logs_dir/build.txt"

ctest --test-dir "$build_dir" -N \
    2>&1 | tee "$logs_dir/test-list.txt"
grep -Eq '^[[:space:]]*Total Tests: 4[[:space:]]*$' \
    "$logs_dir/test-list.txt"

ctest --test-dir "$build_dir" --output-on-failure --no-tests=error \
    2>&1 | tee "$logs_dir/test.txt"

"$build_dir/restore_demo" | tee "$logs_dir/smoke.txt"
test "$(cat "$logs_dir/smoke.txt")" = '100'
sha256sum "$build_dir/restore_demo" > "$logs_dir/artifact.sha256"

printf 'PASS\nBuild: %s\nLogs: %s\n' "$build_dir" "$logs_dir"
EOF

git add .gitignore CMakeLists.txt src tests verify.sh
git -c user.name='Restore Lab' -c user.email='restore-lab@example.invalid' \
    commit -m "Add self-contained workstation restore sample"

bash ./verify.sh baseline
BASH
~~~

Danh tính Git giả chỉ áp dụng cho commit mẫu bằng cờ -c; đoạn lệnh không đổi cấu hình Git toàn cục của bạn.

**Giải thích các lựa chọn quan trọng:**

- Cấu hình CMake mô tả thư viện, chương trình chính và chương trình kiểm thử. CMake sinh hệ thống dựng, còn bước build thực hiện biên dịch và liên kết.
- Đầu ra nằm dưới runs, không nằm lẫn trong src. CMake khuyến nghị tách cây mã nguồn và cây dựng; xem [giao diện dòng lệnh CMake](https://cmake.org/cmake/help/v3.28/manual/cmake.1.html).
- include(CTest) cung cấp lựa chọn BUILD_TESTING. Các bài kiểm tra được khai báo rõ trong nhánh bật kiểm thử, theo [tài liệu module CTest](https://cmake.org/cmake/help/v3.28/module/CTest.html).
- Kiểm thử trả mã khác 0 khi sai. Không dùng assert cho tiêu chí nghiệm thu vì assert có thể bị vô hiệu hóa ở một số cấu hình dựng.
- Script kiểm tra số lượng kiểm thử trước khi chạy. Tùy chọn --no-tests=error chặn trường hợp không tìm thấy kiểm thử; --output-on-failure đưa chi tiết lỗi vào log, theo [tài liệu ctest](https://cmake.org/cmake/help/v3.28/manual/ctest.1.html).
- pipefail làm lỗi của CMake hoặc CTest không bị lệnh tee phía sau che mất. Chỉ xuất PASS sau toàn bộ chuỗi.
- Các biến cờ biên dịch từ shell được bỏ trong tiến trình script, không sửa shell đang mở. Với dự án thật cần cờ đặc biệt, hãy khai báo chúng trong cấu hình có quản lý phiên bản, không bỏ qua một cách máy móc.

### 4.3. Đóng gói đầu vào và kết quả chuẩn

Sau khi bước baseline đạt, tạo thư mục bàn giao mới:

~~~bash
bash <<'BASH'
set -euo pipefail
cd "$HOME/restore-demo-origin"
handoff="$HOME/restore-demo-handoff"
test ! -e "$handoff"
test -z "$(git status --porcelain)"
mkdir "$handoff"

git rev-parse HEAD > "$handoff/commit.txt"
git bundle create "$handoff/restore-demo.bundle" main
git bundle verify "$handoff/restore-demo.bundle"

cp runs/baseline/logs/environment.txt "$handoff/baseline-environment.txt"
cp runs/baseline/logs/test.txt "$handoff/baseline-test.txt"
cp runs/baseline/logs/smoke.txt "$handoff/baseline-smoke.txt"

cd "$handoff"
sha256sum restore-demo.bundle commit.txt baseline-*.txt > SHA256SUMS
printf 'Handoff directory: %s\n' "$handoff"
BASH
~~~

Giữ cả kết quả kiểm tra baseline gốc ở máy chuẩn bị. Gói bàn giao gồm sáu tệp: bundle, commit.txt, ba bản log chuẩn và SHA256SUMS. Không sao chép thư mục runs hoặc tệp thực thi vào máy mới.

Bundle trên chứa nhánh main và lịch sử liên quan; không dùng phạm vi commit tăng dần nên không yêu cầu máy đích có sẵn một phần lịch sử. Lệnh verify kiểm tra cấu trúc bundle và điều kiện lịch sử, không xác thực danh tính tác giả.

Chuyển sáu tệp sang thư mục **$HOME/restore-demo-inbox** trên máy mới bằng phương tiện được phép của bạn. Dùng kênh tin cậy và hạn chế quyền truy cập.

**Lưu ý về checksum:** SHA256SUMS giúp phát hiện lỗi truyền hoặc thay đổi so với bản kê. Nếu kẻ khác sửa được cả tệp và bản kê thì kiểm tra vẫn có thể đạt. Với bàn giao thật, đối chiếu giá trị băm hoặc chữ ký qua nguồn đáng tin cậy độc lập. Không chạy script dựng từ một kho chưa xác định được nguồn.

### 4.4. Phục hồi trên máy mới

Trước tiên, hoàn thành mục 3 trên máy mới. Chỉ sau khi đã tin cậy nguồn bàn giao, chạy:

~~~bash
bash <<'BASH'
set -euo pipefail
inbox="$HOME/restore-demo-inbox"
cd "$inbox"
sha256sum --check SHA256SUMS

mkdir -p "$HOME/src"
destination="$HOME/src/restore-demo"
test ! -e "$destination"
git clone --branch main "$inbox/restore-demo.bundle" "$destination"
cd "$destination"

git bundle verify "$inbox/restore-demo.bundle"
expected_commit=$(cat "$inbox/commit.txt")
test "$(git rev-parse HEAD)" = "$expected_commit"
test -z "$(git status --porcelain)"
git status --short

# Đọc mã và script trước khi thực thi.
cat CMakeLists.txt src/clamp.h src/clamp.c src/main.c
cat tests/test_clamp.c verify.sh
BASH
~~~

Cây làm việc sạch khiến git status --short không in dòng thay đổi nào. Điều đó bình thường, nhưng phải kết hợp với kiểm tra commit phía trên, không chỉ nhìn sự im lặng.

Sau khi xem đúng nội dung dự án mẫu, chạy riêng bước kiểm chứng:

~~~bash
cd "$HOME/src/restore-demo"
bash ./verify.sh restored
~~~

Script tạo **runs/restored** chưa từng tồn tại. Vì không có cache hoặc nhị phân cũ, kết quả phản ánh khả năng dựng trên máy mới, không phải tái sử dụng đầu ra của máy cũ.

Remote origin lúc này trỏ tới bundle cục bộ. Bundle không phải nơi có thể push và cũng không tự cập nhật. Khi đưa dự án thật trở lại làm việc nhóm, xác nhận URL kho chính thức và quyền truy cập trước khi cấu hình lại remote.

### 4.5. Đối chiếu kết quả

Kết quả cốt lõi dự kiến của CTest:

~~~text
Total Tests: 4

100% tests passed, 0 tests failed out of 4
~~~

Chương trình chạy thử phải in:

~~~text
100
~~~

Cuối cùng script in PASS cùng đường dẫn thư mục dựng và log. Đường dẫn, thời gian chạy, nội dung thông báo biên dịch và số phiên bản cụ thể có thể khác giữa hai máy.

Xem bằng chứng:

~~~bash
cd "$HOME/src/restore-demo"
cat runs/restored/logs/environment.txt
cat runs/restored/logs/test-list.txt
cat runs/restored/logs/test.txt
cat runs/restored/logs/smoke.txt

diff -u "$HOME/restore-demo-inbox/baseline-environment.txt" \
    runs/restored/logs/environment.txt
~~~

Lệnh diff có thể trả mã 1 vì khác thời gian, kernel, kiến trúc hoặc phiên bản gói. Đây là bước xem xét khác biệt, không phải tiêu chí yêu cầu hai tệp giống hệt. Nếu khác trình biên dịch hoặc thư viện hệ thống, ghi rõ điều đó trong biên bản nghiệm thu và đối chiếu với yêu cầu dự án.

Không dùng hai dòng “100%” ở máy cũ và máy mới làm bằng chứng duy nhất. Kiểm tra cả commit, danh sách bốn tên test, mã thoát của script và log dựng thành công.

Hash của chương trình mới lưu trong artifact.sha256 dùng để nhận diện đầu ra của **lần dựng này**. Không yêu cầu nó bằng hash của máy cũ: phiên bản toolchain, đường dẫn tuyệt đối trong thông tin debug và nền tảng có thể làm các tệp khác nhau dù chúng vượt qua cùng kiểm thử.

## 5. Chẩn đoán theo bước đầu tiên thất bại

| Hiện tượng | Điều cần kiểm tra trước | Cách xử lý phù hợp |
|---|---|---|
| APT không tải được chỉ mục | Mạng, DNS, đồng hồ, kho cấu hình và thông báo lỗi | Sửa nguyên nhân; không tắt kiểm tra chữ ký để đi tiếp |
| Không tìm thấy GCC hoặc Make | Kết quả cài build-essential, đường dẫn công cụ | Cài đúng gói nền, không chép nhị phân từ máy cũ |
| CMake báo phiên bản quá thấp | Phiên bản thật và bản Ubuntu đang dùng | Dùng nền tảng bài yêu cầu; không sửa yêu cầu tối thiểu chỉ để né lỗi |
| Cấu hình không thấy CMakeLists.txt | Thư mục đang đứng và mã nguồn đã clone | Quay về thư mục gốc dự án |
| Script báo cây làm việc không sạch | git status --short và git diff | Xem thay đổi; không reset hoặc xóa mù quáng |
| Thư mục runs/restored đã có | Có lần chạy trước, kể cả lần thất bại | Giữ log; dùng bản clone mới ở đường dẫn khác để chạy sạch |
| Biên dịch hoặc liên kết lỗi | Dòng lỗi đầu tiên trong build.txt | Phân biệt lỗi mã, thiếu header và thiếu thư viện |
| Không phát hiện đủ bốn test | BUILD_TESTING, thư mục dựng, cấu hình CMake | Sửa cấu hình/phát hiện test; không coi 0 test là đạt |
| Một test thất bại | Tên test, actual/expected, commit và cờ dựng | Đọc test.txt, đối chiếu mã và môi trường trước khi thay đổi |
| Chương trình cũ chạy, bản mới không dựng được | Có đang dùng nhị phân mang sang không | Dựng lại từ nguồn; nhị phân cũ không chứng minh phục hồi |

Các lệnh xem lại khi một test thất bại:

~~~bash
cd "$HOME/src/restore-demo"
cat runs/restored/logs/configure.txt
cat runs/restored/logs/build.txt
ctest --test-dir runs/restored/build -V -R '^clamp\.above$'
~~~

Chỉ chạy lệnh CTest này nếu bước dựng đã tạo được chương trình kiểm thử. Đây là chẩn đoán một mục thất bại, không thay thế lần chạy toàn bộ bốn kiểm thử để nghiệm thu.

Không thêm sudo vào lệnh dựng để chữa lỗi quyền. Nếu vô tình dựng bằng root, dừng và kiểm tra quyền sở hữu đúng thư mục dự án trước khi sửa có chọn lọc. Không dùng quyền ghi toàn cục cho cả thư mục nhà.

## 6. Áp dụng quy trình cho dự án thật

Ví dụ chỉ có phụ thuộc hệ thống và mã C nội bộ, nên không có tệp khóa thư viện ứng dụng. Không nên suy ra mọi dự án đều đơn giản như vậy.

Khi thay bằng dự án đang làm, giữ nguyên nguyên tắc nhưng điều chỉnh đầu vào:

1. **Chốt mã:** dùng commit/tag đã xác minh, lấy đủ submodule hoặc dữ liệu cần thiết.
2. **Chốt công cụ:** ghi phiên bản runtime/compiler mà dự án hỗ trợ, nguồn cài và cách kiểm tra.
3. **Khôi phục phụ thuộc:** dùng tệp khai báo và tệp khóa của hệ sinh thái; không tiện tay cập nhật mọi thư viện trong lần di chuyển.
4. **Cấp cấu hình:** tạo tệp cấu hình cục bộ từ mẫu, lấy bí mật qua kênh riêng.
5. **Tạo dịch vụ kiểm thử:** nếu có cơ sở dữ liệu hoặc dịch vụ phụ trợ, dùng dữ liệu thử và tài nguyên riêng, không trỏ mặc định vào production.
6. **Dựng mới và chạy đủ kiểm tra:** so sánh cả số kiểm thử, các mục bị bỏ qua và kết quả.
7. **Khôi phục tiện ích sau cùng:** editor, extension, phím tắt và ứng dụng Snap phục vụ công việc; không để chúng thay thế tiêu chí dự án chạy được.

Đọc tệp build, script cài đặt và cấu hình trước khi thực thi vì chúng là mã có thể chạy lệnh. Khôi phục môi trường không phải lý do để chạy một script tải từ mạng với quyền quản trị.

Nếu nhóm cần **tái lập từng byte**, cần quy trình mạnh hơn: chốt đầy đủ toolchain và phụ thuộc, chuẩn hóa đầu vào, xử lý đường dẫn/thời gian trong sản phẩm và kiểm tra khả năng tái lập. Bộ kiểm thử đạt chỉ chứng minh các hành vi đã kiểm tra, không bảo đảm tính đúng cho mọi đầu vào hoặc an toàn của toàn bộ phần mềm.

## 7. Bài tự kiểm tra và đáp án đối chiếu

### Câu hỏi

1. Máy mới cài đủ GCC và CMake nhưng CTest báo không có test. Có thể ghi “khôi phục xong” không?
2. Vì sao không chép thư mục build từ máy cũ?
3. Commit khớp nhưng tệp .env thật biến mất sau khi clone. Git bundle có hỏng không?
4. Hai máy cùng vượt qua bốn kiểm thử nhưng hash tệp thực thi khác nhau. Kết luận đúng là gì?
5. SHA256SUMS đạt có đủ để tin một gói bàn giao từ nguồn lạ không?

### Đối chiếu

1. **Không.** Chưa có bằng chứng chạy hành vi dự án. Phải tìm đủ các test dự kiến và chạy chúng.
2. Build có thể chứa đường dẫn, cache và mã máy gắn với môi trường cũ. Đầu ra mới kiểm tra được khả năng dựng thực sự.
3. Chưa thể kết luận bundle hỏng. Tệp không được quản lý bởi Git không tự được phục hồi; bí mật cần được cấp riêng.
4. Hai bản dựng đã vượt qua bộ kiểm tra chức năng được nêu. Chưa thể nói chúng giống nhau từng byte, cũng chưa thể nói một bản sai chỉ vì hash khác.
5. **Không.** Bản kê băm có thể bị thay cùng dữ liệu. Cần xác thực nguồn qua kênh hoặc chữ ký đáng tin cậy.

## 8. Checklist nghiệm thu

- [ ] Đã xác nhận bản Ubuntu và kiến trúc của máy mới.
- [ ] Công cụ được cài từ nguồn đã chọn và có ghi phiên bản thực tế.
- [ ] Gói bàn giao đã được xác thực nguồn và kiểm tra toàn vẹn.
- [ ] Commit nguồn khớp bản chuẩn, cây làm việc sạch.
- [ ] Không mang sang cache, nhị phân hoặc bí mật ngoài phạm vi cần thiết.
- [ ] Cấu hình và dựng trong thư mục mới bằng tài khoản thường.
- [ ] Phát hiện đúng bốn kiểm thử, cả bốn đều đạt.
- [ ] Chương trình chạy thử in 100 và script kết thúc thành công.
- [ ] Có log để giải thích khác biệt giữa máy cũ và máy mới.
- [ ] Bản sao lưu và máy cũ vẫn được giữ cho tới khi nghiệm thu xong.

**Điểm cần nhớ:** Khôi phục thành công là dựng và kiểm chứng lại từ đầu vào có thể giải thích được. Giao diện editor giống máy cũ là tiện nghi; mã nguồn đúng, bản dựng mới và bộ kiểm thử thực sự chạy mới là bằng chứng.
