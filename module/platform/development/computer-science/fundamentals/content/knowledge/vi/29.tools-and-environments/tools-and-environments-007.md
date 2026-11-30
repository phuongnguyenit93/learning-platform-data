# Công cụ build, đồ thị phụ thuộc và tạo tác đầu ra

Một chương trình hiếm khi được tạo ra bằng một thao tác duy nhất. Mã nguồn có thể phải được biên dịch, liên kết với thư viện, kiểm thử, đóng gói và đưa vào một thư mục phân phối. Khi dự án lớn lên, làm thủ công các bước này vừa chậm vừa dễ bỏ sót. **Công cụ build** mô tả và thực thi những công việc cần thiết để biến đầu vào thành các **tạo tác đầu ra** (build artifacts), dựa trên một **đồ thị phụ thuộc** (dependency graph).

Chủ đề này thuộc chương *Công cụ và môi trường* trong nền tảng khoa học máy tính. Nó nối kiến thức về chương trình, thuật toán đồ thị, hệ điều hành, hệ thống tệp và độ phức tạp với quy trình phát triển phần mềm thực tế.

## 1. Kết quả học tập

Sau bài này, người học có thể:

- Phân biệt trình biên dịch, trình liên kết, công cụ build, trình quản lý gói và hệ thống CI.
- Đọc một đồ thị phụ thuộc và xác định đúng thứ tự xây dựng, những công việc có thể chạy song song và những công việc phải chạy lại khi đầu vào thay đổi.
- Nhận biết đầu ra trung gian, đầu ra cuối cùng và metadata phục vụ truy vết một bản build.
- Sử dụng một Makefile nhỏ để biên dịch nhiều tệp C, xử lý phụ thuộc vào tệp header và thực hiện build tăng dần.
- Giải thích vai trò của cache, tính tái lập, tính cô lập môi trường và các bước xác minh tạo tác.

## 2. Build là gì?

**Build** là quá trình biến các đầu vào của dự án thành những đầu ra có thể chạy, sử dụng, kiểm thử hoặc phân phối. Đầu vào không chỉ có mã nguồn mà còn có thư viện, tệp cấu hình, tài nguyên, tùy chọn biên dịch và đôi khi cả phiên bản bộ công cụ.

Một pipeline đơn giản cho chương trình viết bằng ngôn ngữ biên dịch có thể là:

~~~text
Mã nguồn + tệp header + cấu hình
                 |
                 v
           Biên dịch từng tệp
                 |
                 v
            Tệp đối tượng
                 |
                 v
          Liên kết thư viện
                 |
                 v
           Chương trình chạy
                 |
                 v
       Kiểm thử / đóng gói / phát hành
~~~

Không phải hệ sinh thái nào cũng có chính xác các bước này. Với Java, trình biên dịch thường sinh bytecode rồi đóng gói JAR; với ứng dụng web, bundler biến nhiều mô-đun JavaScript, CSS và tài nguyên thành các tệp phân phối; với Python, quá trình đóng gói có thể tạo wheel mà không cần biên dịch toàn bộ mã ứng dụng thành mã máy.

### Phân biệt những công cụ thường đi cùng nhau

| Thành phần | Vai trò chính | Ví dụ |
|---|---|---|
| **Trình biên dịch** (compiler) | Dịch mã nguồn hoặc biểu diễn trung gian thành dạng đích | GCC, Clang, javac, rustc |
| **Trình liên kết** (linker) | Ghép các tệp đối tượng và thư viện, giải quyết tham chiếu ký hiệu | ld, lld |
| **Công cụ build** (build tool/system) | Quản lý tác vụ, quan hệ phụ thuộc, thứ tự chạy và đầu ra | Make, Ninja, Gradle, Bazel |
| **Công cụ cấu hình/sinh build** | Tạo cấu hình hay tệp điều khiển cho build system | CMake (thường sinh Makefile hoặc cấu hình Ninja) |
| **Trình quản lý gói** | Tải, lựa chọn và quản lý phiên bản phụ thuộc bên ngoài | npm, Maven, Cargo, pip |
| **CI** (continuous integration) | Tự động chạy build, kiểm thử và kiểm tra trên máy thực thi | GitHub Actions, GitLab CI |

Ranh giới có thể giao nhau: Gradle quản lý phụ thuộc; Cargo vừa quản lý gói vừa tổ chức build; một lệnh npm script có thể gọi bundler. Tuy nhiên, **cài gói**, **biên dịch**, **đóng gói** và **chạy pipeline CI** vẫn là những công việc có mục đích khác nhau.

## 3. Đồ thị phụ thuộc: mô hình lõi của quá trình build

Một **đồ thị phụ thuộc** biểu diễn những gì cần có trước khi xây dựng một thành phần. Ta có thể mô hình hóa:

- **Đỉnh**: tệp đầu vào/đầu ra, hoặc tác vụ như biên dịch, liên kết, kiểm thử.
- **Cạnh có hướng A → B**: B cần kết quả của A; vì thế A phải hoàn thành trước B.
- **Đích (target)**: đầu ra hoặc công việc cần đạt được, chẳng hạn tạo chương trình, chạy kiểm thử hoặc đóng gói.

Ví dụ, chương trình C có hai tệp nguồn **main.c**, **calc.c** và một tệp khai báo chung **calc.h**:

~~~mermaid
flowchart LR
    A["main.c"] --> C["Biên dịch main"]
    H["calc.h"] --> C
    B["calc.c"] --> D["Biên dịch calc"]
    H --> D
    C --> E["main.o"]
    D --> F["calc.o"]
    E --> G["Liên kết"]
    F --> G
    G --> I["app"]
    I --> K["Đóng gói"]
    K --> L["Gói phân phối"]
~~~

Đây là một ví dụ về **đồ thị có hướng không chu trình** (directed acyclic graph, DAG). DAG cho phép tìm **thứ tự topo**: các bước được sắp sao cho mọi điều kiện tiên quyết đều hoàn thành trước khi tác vụ phụ thuộc bắt đầu.

Trong ví dụ, hai tác vụ biên dịch có thể chạy song song sau khi đã có mã nguồn và header. Tác vụ liên kết chỉ được chạy khi cả hai tệp đối tượng đã tạo xong. Việc đóng gói đợi chương trình hoàn chỉnh. Trình tự hợp lệ có thể khác nhau ở thứ tự hai tác vụ biên dịch.

**Vì sao không được có chu trình?** Nếu A cần B, B lại cần C, còn C cần A, không tác vụ nào có thể hoàn thành trước các tác vụ còn lại. Hệ thống build thông thường báo lỗi vòng phụ thuộc để người phát triển sửa cách tổ chức mô-đun hoặc quy tắc.

### Có nhiều loại phụ thuộc

| Loại | Ví dụ | Hậu quả khi thay đổi |
|---|---|---|
| Phụ thuộc mã nguồn | main.o cần main.c | Phải biên dịch lại main.o nếu mã nguồn đổi |
| Phụ thuộc khai báo | main.o cần calc.h nếu mã nguồn include header này | Thay chữ ký hàm trong header có thể buộc biên dịch lại nhiều tệp |
| Phụ thuộc tác vụ | Bước liên kết đợi các bước biên dịch | Phải bảo đảm đúng thứ tự chạy |
| Phụ thuộc công cụ/cấu hình | Đầu ra phụ thuộc trình biên dịch, cờ tối ưu, kiến trúc đích | Có thể cần build lại dù tệp nguồn không đổi |
| Phụ thuộc thư viện | Chương trình dùng một thư viện bên ngoài | Phiên bản và cách liên kết ảnh hưởng bản build |

**Phụ thuộc trực tiếp** là cạnh nối ngay hai thành phần. **Phụ thuộc bắc cầu** là quan hệ qua một hoặc nhiều đỉnh: nếu gói A cần B và B cần C thì A gián tiếp cần C. Không đưa phụ thuộc bắc cầu vào mô hình có thể khiến build thành công tình cờ trên máy cá nhân nhưng thất bại ở môi trường sạch.

Đồ thị còn phản ánh hai cấp độ khác nhau: đồ thị *phụ thuộc tệp* nói đầu ra cần tệp nào, còn đồ thị *phụ thuộc tác vụ* nói tác vụ nào cần hoàn tất trước. Một build system hiện đại có thể kết hợp hai cấp độ và biểu diễn cả đầu vào ẩn như tùy chọn lệnh hoặc công cụ tạo mã.

## 4. Build tăng dần, thứ tự topo và thực thi song song

Build lại mọi thứ sau mỗi lần sửa một dòng mã thường lãng phí. **Build tăng dần** (incremental build) chỉ chạy lại những tác vụ có kết quả không còn hợp lệ và những bước phụ thuộc vào kết quả đó.

Giả sử đã build thành công ví dụ trên:

| Thay đổi | Những đầu ra có thể cần tạo lại | Lý do |
|---|---|---|
| Chỉ sửa main.c | main.o, app, gói phân phối nếu có | calc.o không phụ thuộc main.c |
| Chỉ sửa calc.c | calc.o, app, gói phân phối nếu có | main.o không phụ thuộc calc.c |
| Sửa calc.h mà cả hai tệp C đều include | main.o, calc.o, app, gói phân phối nếu có | Cả hai bước biên dịch đều dùng header |
| Chỉ sửa tài liệu không tham gia build | Không có đầu ra mã thực thi nào bắt buộc phải build lại | Không có cạnh phụ thuộc từ tài liệu đến mã thực thi |
| Đổi tùy chọn biên dịch | Có thể phải tạo lại tất cả object và liên kết | Kết quả phụ thuộc cả cờ biên dịch |

Một thuật toán khái quát:

~~~text
Xác định target cần tạo
Tìm tất cả các điều kiện tiên quyết của target
Phát hiện chu trình; nếu có thì báo lỗi
Sắp tác vụ theo thứ tự topo
Với mỗi tác vụ đã đến lượt:
    Nếu đầu ra thiếu hoặc đầu vào/cấu hình/công cụ đã thay đổi:
        Thực thi tác vụ
    Ngược lại:
        Tái sử dụng đầu ra hợp lệ
~~~

Trong triển khai thực tế, hệ thống còn cần xử lý việc một tác vụ sinh nhiều tệp, đầu vào được phát hiện động, lỗi giữa chừng và tác vụ chạy đồng thời.

**Thực thi song song** khai thác những nhánh không phụ thuộc lẫn nhau. Nếu biên dịch 100 tệp nguồn độc lập, hệ thống có thể sử dụng nhiều lõi CPU để chạy các bước biên dịch cùng lúc. Tuy nhiên, tăng số tác vụ không bảo đảm tăng tốc tuyến tính: CPU, RAM, đĩa, khả năng khóa tệp, bước liên kết và đường găng của DAG đều giới hạn tốc độ.

Với **V** tác vụ và **E** cạnh, duyệt đồ thị và tìm thứ tự topo có thể thực hiện với độ phức tạp **O(V + E)**. Đó là chi phí lập lịch theo mô hình; thời gian build thực tế phần lớn nằm ở biên dịch, I/O, cache và các tác vụ trên đường găng.

## 5. Ví dụ thực hành: xây dựng chương trình C bằng Make

Ví dụ này dùng **Make** và một bộ biên dịch C tương thích GCC hoặc Clang. Tạo ba tệp nguồn và một Makefile trong cùng thư mục:

~~~text
demo-build/
├── main.c
├── calc.c
├── calc.h
└── Makefile
~~~

Nội dung **calc.h** khai báo hàm và dùng include guard để tránh khai báo lặp khi một đơn vị biên dịch nạp header nhiều lần:

~~~c
#ifndef CALC_H
#define CALC_H

int add(int a, int b);

#endif
~~~

Nội dung **calc.c** cung cấp phần định nghĩa:

~~~c
#include "calc.h"

int add(int a, int b) {
    return a + b;
}
~~~

Nội dung **main.c** gọi hàm đã khai báo:

~~~c
#include <stdio.h>
#include "calc.h"

int main(void) {
    printf("%d\n", add(2, 3));
    return 0;
}
~~~

Tạo **Makefile** sau. **Lưu ý:** các dòng lệnh bên dưới mỗi quy tắc phải bắt đầu bằng **ký tự Tab**, không phải các dấu cách.

~~~makefile
CC := cc
CFLAGS := -std=c11 -Wall -Wextra -O2 -MMD -MP
SOURCES := main.c calc.c
OBJECTS := $(SOURCES:.c=.o)
DEPS := $(OBJECTS:.o=.d)
TARGET := app

.PHONY: all clean

all: $(TARGET)

$(TARGET): $(OBJECTS)
	$(CC) $(OBJECTS) -o $@

%.o: %.c
	$(CC) $(CFLAGS) -c $< -o $@

-include $(DEPS)

clean:
	$(RM) $(TARGET) $(OBJECTS) $(DEPS)
~~~

Trong Makefile:

- **all** là đích mặc định vì nó là quy tắc đầu tiên; nó yêu cầu tạo **app**.
- Quy tắc **app: main.o calc.o** biểu diễn phụ thuộc của bước liên kết.
- Quy tắc **%.o: %.c** là quy tắc mẫu để biên dịch một tệp nguồn thành một tệp đối tượng.
- **$@** là tên target của quy tắc đang chạy; **$<** là điều kiện tiên quyết đầu tiên.
- **-MMD** yêu cầu bộ biên dịch sinh tệp phụ thuộc **.d** cho những header không thuộc hệ thống; **-MP** bổ sung các đích giả giúp xử lý header bị xóa hoặc đổi tên thuận tiện hơn. **-include** nạp các tệp **.d** khi chúng tồn tại và bỏ qua khi chưa được tạo.
- **.PHONY** khai báo **all** và **clean** là tên tác vụ, tránh nhầm với các tệp cùng tên.
- **clean** xóa đầu ra của ví dụ; nó không phải dependency bắt buộc để build bình thường.

Ví dụ chạy trong môi trường có **make** và **cc** (nếu máy chỉ có GCC, có thể thay **CC := gcc**):

~~~sh
make
./app
make
make -n
make -j2
make clean
~~~

Lần **make** đầu sẽ biên dịch main.c, calc.c rồi liên kết app. Lệnh **./app** trên hệ Unix-like sẽ in:

~~~text
5
~~~

Lần **make** thứ hai thường không cần biên dịch thêm vì các đầu ra đã cập nhật. **make -n** in các lệnh Make dự định chạy mà không thực hiện các recipe thông thường; **make -j2** cho phép tối đa hai tác vụ chạy đồng thời. Sau **make clean**, lần build tiếp theo phải tạo lại đầu ra. Trên Windows, tên chương trình và cách chạy có thể là **app.exe**; nếu dùng Make với toolchain tạo hậu tố đó, hãy đặt **TARGET := app.exe**.

Sau khi biên dịch, thư mục thường xuất hiện:

~~~text
main.o   calc.o     # đầu ra trung gian của trình biên dịch
main.d   calc.d     # metadata theo dõi phụ thuộc header
app                  # chương trình đã liên kết (trên hệ Unix-like)
~~~

Thử sửa chỉ **calc.c** rồi chạy lại **make**: thường Make chỉ biên dịch calc.c và liên kết app. Tiếp theo sửa **calc.h**: vì hai tệp C đều include header này và có thông tin trong các tệp **.d**, cả hai tệp đối tượng phải được cập nhật. Đây là cách kiểm chứng thực nghiệm của các cạnh trong đồ thị.

### Vì sao chỉ ghi phụ thuộc .c là chưa đủ?

Một Makefile tối giản có quy tắc **%.o: %.c** nhưng không nạp phụ thuộc header sẽ không tự biết rằng **main.o** cần **calc.h**. Nếu nội dung calc.h thay đổi, Make có thể dùng lại main.o cũ và tạo một bản build không nhất quán. Điều này thường dẫn đến lỗi khó tìm khi chữ ký hàm, kiểu dữ liệu hoặc macro thay đổi.

Trong dự án khác, công cụ có thể tự phát hiện phụ thuộc thông qua bộ phân tích ngôn ngữ, bản kê đầu vào, lockfile hoặc cấu hình build. Nguyên tắc chung là **mọi đầu vào ảnh hưởng đến đầu ra phải được biểu diễn hoặc theo dõi đầy đủ**.

## 6. Tạo tác đầu ra là gì?

**Artifact** là một tệp hoặc tập tệp do một bước trong quá trình build tạo ra. Có thể phân chia theo vai trò:

| Nhóm artifact | Ví dụ | Mục đích |
|---|---|---|
| **Trung gian** | .o, .obj, mã được sinh tự động, bytecode tạm | Phục vụ các bước build kế tiếp |
| **Có thể chạy/sử dụng** | File thực thi, thư viện .a/.so/.dll, JAR, wheel | Chạy hoặc tích hợp vào phần mềm khác |
| **Phân phối** | Gói ZIP, APK, Docker/OCI image, bundle web trong dist/ | Đưa lên môi trường sử dụng hoặc phát hành |
| **Kiểm thử và chất lượng** | Báo cáo test, coverage, thông tin lint | Chứng minh kết quả kiểm tra |
| **Metadata của build** | Danh sách phụ thuộc, manifest, checksum, SBOM, thông tin phiên bản | Hỗ trợ tái hiện, so sánh, truy vết |

Ví dụ trong dự án web, các tệp JavaScript/CSS đã được bundle và rút gọn là artifact; còn trong dự án C, tệp đối tượng và chương trình đã liên kết là artifact. Không phải artifact nào cũng nên đưa vào Git: nhiều tệp build có thể tái tạo từ mã nguồn và cấu hình, nên thường được loại khỏi version control theo quy ước dự án.

**Artifact khác source:** source là đầu vào do người hoặc công cụ tạo ra để mô tả chương trình; artifact là kết quả của bước xử lý. Tuy nhiên, một bước có thể sinh mã nguồn cho bước kế tiếp, nên cùng một tệp có thể là *artifact của bước trước* và *đầu vào của bước sau*.

Đối với sản phẩm phát hành, cần biết bản nào đã được tạo từ commit, cấu hình, bộ công cụ và tập phụ thuộc nào. Định danh artifact bằng phiên bản hoặc checksum giúp phát hiện nhầm lẫn giữa các bản; checksum chỉ chứng minh sự khớp về dữ liệu so với giá trị tham chiếu đáng tin cậy, tự nó không chứng minh artifact an toàn.

## 7. Cache và điều kiện làm mới đầu ra

### Theo dõi thời gian sửa đổi

Make truyền thống thường dựa vào **thời gian sửa đổi (mtime)**: nếu một prerequisite mới hơn target, Make đánh giá target cần chạy lại. Cách này đơn giản và nhanh nhưng có giới hạn: đồng hồ không chuẩn, sao chép tệp giữ nguyên mtime, độ phân giải timestamp hoặc thay đổi công cụ không biểu diễn trong quy tắc có thể khiến kết quả không như mong đợi.

### Theo dõi dấu vân tay nội dung

Một số hệ thống build tính **fingerprint** từ nội dung đầu vào và các tham số cần thiết, chẳng hạn:

~~~text
cache_key = H(
    mã nguồn,
    headers và phụ thuộc có liên quan,
    tùy chọn biên dịch,
    phiên bản/cấu hình toolchain,
    những yếu tố môi trường ảnh hưởng kết quả
)
~~~

Khi fingerprint trùng với bản đã được lưu và artifact còn dùng được, hệ thống có thể tái sử dụng kết quả. Khi khác, nó phải thực thi lại tác vụ tương ứng. Một số hệ thống dùng **content-addressed storage** để định danh nội dung bằng hash và có thể chia sẻ cache giữa nhiều máy.

Các thuật ngữ cần phân biệt:

- **Incremental build**: chỉ làm lại phần bị ảnh hưởng trong đồ thị.
- **Build cache**: lưu và dùng lại đầu ra của tác vụ tương đương, có thể qua nhiều lần build hoặc nhiều máy.
- **Clean build**: xây dựng lại từ trạng thái không còn những artifact trung gian được giữ lại; hữu ích khi nghi ngờ kết quả cũ hoặc cấu hình phụ thuộc không đầy đủ.

Cache hiệu quả phụ thuộc vào việc khai báo đúng đầu vào và đầu ra. Nếu một tác vụ đọc ngầm tệp cấu hình ngoài đồ thị hoặc phụ thuộc biến môi trường chưa được ghi nhận, cache có thể trả về kết quả đã lỗi thời. Ngược lại, phụ thuộc quá rộng sẽ khiến thay đổi không liên quan làm mất cache.

## 8. Build có thể tái lập và môi trường thực thi

Hai lần build cùng commit chưa chắc sinh artifact giống hệt nhau. Kết quả còn có thể phụ thuộc vào:

- Phiên bản compiler, linker, SDK, plugin và thư viện.
- Cờ tối ưu, hệ điều hành, kiến trúc CPU, locale, múi giờ hoặc biến môi trường.
- Thời gian build được chèn vào tệp, đường dẫn tuyệt đối, thứ tự duyệt thư mục hoặc các giá trị ngẫu nhiên.
- Dữ liệu tải từ mạng, các gói không khóa phiên bản và những bước tạo mã không ổn định.

**Deterministic build** hướng tới việc cùng đầu vào đã xác định và cùng điều kiện cần thiết luôn sinh đầu ra như nhau. **Reproducible build** nhấn mạnh khả năng người hoặc môi trường khác lặp lại quá trình và nhận artifact tương đương, thường hướng đến kết quả trùng từng byte khi yêu cầu chặt. **Hermetic build** cố gắng cô lập tác vụ khỏi những đầu vào không khai báo, ví dụ chỉ cho đọc một tập tệp và công cụ cụ thể.

Những thực hành phổ biến là khóa phiên bản phụ thuộc, xác định toolchain, tách thư mục output, giới hạn đầu vào từ môi trường, cố định nguồn dữ liệu và ghi lại tham số build. Container có thể giúp chuẩn hóa một phần môi trường, nhưng chỉ sử dụng container **không tự bảo đảm** tính tái lập nếu image/tag và các đầu vào khác vẫn thay đổi.

### Tạo artifact trong CI

Một pipeline CI điển hình:

~~~text
Lấy mã nguồn ở commit xác định
             |
             v
Cài/khôi phục phụ thuộc đã khóa
             |
             v
          Build
             |
             v
   Kiểm thử + phân tích tĩnh
             |
             v
 Lưu artifact + metadata + checksum
             |
             v
  Phê duyệt / phát hành / triển khai
~~~

CI nên dùng đúng artifact đã được kiểm tra cho bước phát hành nếu quy trình yêu cầu nhất quán. Nếu mỗi môi trường tự build lại từ đầu với đầu vào biến đổi, hai bản mang cùng nhãn phiên bản có thể khác nhau.

Việc chạy build script và tải plugin từ nguồn ngoài cũng là một điểm trong **chuỗi cung ứng phần mềm**: build script có thể thực thi mã với quyền của máy build. Cần kiểm soát nguồn phụ thuộc, khóa phiên bản, giới hạn quyền và lưu lại nguồn gốc artifact phù hợp với mức độ quan trọng của dự án.

## 9. Chẩn đoán sự cố liên quan đến đồ thị build

| Triệu chứng | Nguyên nhân thường gặp | Hướng kiểm tra |
|---|---|---|
| Sửa header nhưng chương trình không cập nhật | Thiếu cạnh phụ thuộc tới header | Kiểm tra tệp .d/quy tắc khai báo đầu vào |
| Mỗi lần chạy đều biên dịch lại | Target không được tạo đúng tên, mtime không ổn định, đầu ra thiếu hoặc tác vụ phony | So khớp tên target, output thực tế và điều kiện chạy lại |
| Build song song thỉnh thoảng lỗi | Thiếu quan hệ thứ tự; nhiều tác vụ cùng ghi một tệp | Bổ sung cạnh phụ thuộc và tách rõ quyền ghi output |
| Build local thành công, CI thất bại | Công cụ/phụ thuộc/môi trường khác nhau; đầu vào ẩn | So phiên bản công cụ, lockfile, biến môi trường |
| Cache trả kết quả cũ | Cache key bỏ sót input hoặc tham số | Xác minh khai báo đầu vào và quy tắc tạo key |
| Build sạch rất chậm | Quá nhiều bước nối tiếp, tải mạng, cache kém | Quan sát đường găng, đo từng bước, kiểm tra khả năng song song |
| Linker báo thiếu ký hiệu | Thiếu object/thư viện hoặc sai cách liên kết | Kiểm tra đầu vào liên kết và thứ tự/tham số linker |

Một chiến lược kiểm tra hiệu quả là bắt đầu từ **target sai**, lần ngược các điều kiện tiên quyết để tìm bước tạo ra nó, rồi xác minh đầu vào, recipe và kết quả của bước đó. Các log có tên lệnh đầy đủ và phiên bản công cụ giúp lần ngược nguyên nhân tốt hơn chỉ nhìn thông báo cuối cùng.

## 10. Những ngộ nhận cần tránh

1. **“Build chỉ là chạy compiler.”** Thực tế build có thể bao gồm sinh mã, liên kết, xử lý tài nguyên, kiểm thử, đóng gói và tạo metadata.
2. **“Có thể chạy mọi bước song song.”** Chỉ những bước không vi phạm cạnh phụ thuộc mới chạy đồng thời an toàn.
3. **“Đã có file output thì không cần làm gì nữa.”** Output có thể lỗi thời khi nguồn, cấu hình, toolchain hoặc phụ thuộc thay đổi.
4. **“Build sạch luôn là lựa chọn tốt nhất.”** Build sạch giúp loại trừ artifact cũ, nhưng thường tốn thời gian; build tăng dần đúng đắn giúp phản hồi nhanh hơn.
5. **“Cùng source chắc chắn ra cùng binary.”** Kết quả còn phụ thuộc môi trường, công cụ, cấu hình và mức độ xác định của các bước build.
6. **“Artifact chỉ có file chạy cuối cùng.”** Object, thư viện, báo cáo kiểm thử, gói phân phối và manifest cũng là artifact.

## 11. Bài tập vận dụng

**Bài 1 — Xác định bước cần làm lại.** Cho đồ thị A.c → A.o → P; B.c → B.o → P; common.h → A.o và common.h → B.o. Nếu chỉ B.c thay đổi, những bước nào cần chạy lại? Nếu common.h thay đổi thì sao?

**Gợi ý:** Khi B.c thay đổi, cần tạo lại B.o và liên kết P. Khi common.h thay đổi, cả A.o và B.o phải được biên dịch lại, sau đó liên kết P.

**Bài 2 — Phát hiện chu trình.** Ba tác vụ T1, T2, T3 có các điều kiện: T1 cần T2, T2 cần T3, T3 cần T1. Có tồn tại thứ tự topo không? Cần làm gì?

**Gợi ý:** Không tồn tại thứ tự topo. Cần phá chu trình bằng cách thiết kế lại quan hệ phụ thuộc hoặc tách một phần chung thành đầu vào độc lập.

**Bài 3 — Thiết kế build cho ứng dụng web.** Đầu vào gồm app.js, style.css và logo.svg. Đầu ra gồm bundle.js, style.min.css và thư mục dist/. Hãy vẽ các cạnh phụ thuộc tối thiểu và cho biết những tác vụ nào có thể chạy song song.

**Gợi ý:** Tạo bundle.js từ app.js và style.min.css từ style.css có thể độc lập; sao chép/tối ưu logo.svg có thể diễn ra song song. Bước hoàn tất gói dist phải đợi các đầu ra cần thiết.

**Bài 4 — Lỗi cache.** Một lệnh biên dịch dùng cờ tối ưu lấy từ biến môi trường, nhưng cache key chỉ chứa mã nguồn. Vì sao dùng lại artifact có thể sai? Cần bổ sung yếu tố nào?

**Gợi ý:** Cùng source với cờ tối ưu khác nhau có thể tạo binary khác nhau. Cache key phải phản ánh cờ biên dịch và các đầu vào liên quan, bao gồm cấu hình toolchain nếu ảnh hưởng kết quả.

**Bài 5 — Thực hành Make.** Chạy ví dụ ở mục 5; ghi lại số recipe chạy ở lần đầu, lần thứ hai, sau khi sửa calc.c và sau khi sửa calc.h. Giải thích sự khác biệt dựa trên các cạnh của đồ thị.

## 12. Ghi nhớ

**Đồ thị phụ thuộc là bản đồ của build**: nó chỉ ra dữ liệu/tác vụ nào là điều kiện tiên quyết của một đầu ra. **Build system** sử dụng bản đồ này để thực hiện đúng thứ tự, tận dụng song song, nhận ra phần cần cập nhật và tái sử dụng kết quả hợp lệ. **Artifacts** là sản phẩm hữu hình của từng bước, từ object trung gian đến gói phát hành.

Khi hiểu ba khái niệm đó cùng nhau, người học có thể giải thích vì sao một thay đổi nhỏ dẫn đến một tập tác vụ nhất định, vì sao build đôi khi sai hoặc chậm, và làm cách nào để thiết kế quy trình tạo phần mềm có thể kiểm chứng và truy vết.
