# So sánh các họ Debian, Red Hat, Arch và SUSE

Chọn bản phân phối Linux là chọn một cách **tích hợp, cung cấp và bảo trì hệ thống**, không chỉ chọn giao diện hay một kernel. Hai máy đều chạy Linux có thể khác tên gói, kho phần mềm, nhịp cập nhật, công cụ quản trị và điều kiện hỗ trợ ứng dụng.

Bài học trong chương Bản phân phối so sánh bốn họ Debian, Red Hat, Arch và SUSE. Ubuntu là môi trường thực hành của module, nên các ví dụ đối chiếu sẽ giúp người học hiểu vì sao APT và Netplan quen thuộc trên Ubuntu không phải quy tắc chung cho mọi Linux. Mục tiêu là lựa chọn và đọc tài liệu đúng hệ thống; không chuyển bản phân phối hoặc thay kho gói trong bài này.

## 1. “Họ bản phân phối” cho biết điều gì?

Một họ bản phân phối là cách nhóm các dự án có quan hệ nguồn gốc, công nghệ đóng gói hoặc hệ sinh thái. Nó là bản đồ định hướng, không phải cam kết rằng mọi thành viên dùng chung gói nhị phân và cấu hình.

Khi xác định một hệ thống, cần ghi ít nhất:

- **Tên bản phân phối và biến thể:** chẳng hạn Ubuntu Server hoặc Fedora Workstation.
- **Phiên bản hoặc nhánh:** tên bản phát hành có chu kỳ hay nhánh cập nhật liên tục.
- **Kiến trúc:** chẳng hạn amd64/x86_64 hoặc arm64/aarch64; cách viết có thể khác theo hệ công cụ.
- **Nguồn gói và chính sách bảo trì:** kho chính thức, kho bên thứ ba, chương trình hỗ trợ và thời hạn áp dụng.
- **Mục đích triển khai:** máy trạm, máy chủ, cloud, thiết bị hoặc môi trường thử nghiệm.

Không thể chọn lệnh cài đặt chỉ vì biết “máy chạy Linux”. Ngay cả khi biết máy dùng RPM, vẫn cần phân biệt hệ Red Hat với SUSE và xác định đúng phiên bản.

### Bản đồ khái quát

```text
Debian ── các quan hệ nguồn gói và phát triển ── Ubuntu

Fedora ── hệ sinh thái phát triển ── CentOS Stream ── RHEL
           (quan hệ không đồng nghĩa mọi gói đi qua một chuỗi tuyến tính)

Arch Linux ── các bản phái sinh có chính sách riêng

openSUSE và SUSE Linux Enterprise
    ├── Tumbleweed: cập nhật liên tục
    └── Leap/SLE: các dòng phát hành theo phiên bản, với quan hệ tích hợp riêng
```

Sơ đồ chỉ diễn tả quan hệ ở mức định hướng. Kho gói, quyết định tích hợp và vòng đời thuộc về từng dự án hoặc sản phẩm; không dùng sơ đồ thay tài liệu tương thích.

## 2. Bảng so sánh nền tảng

| Tiêu chí | Họ Debian | Hệ sinh thái Red Hat | Họ Arch | Hệ sinh thái SUSE |
| --- | --- | --- | --- | --- |
| Ví dụ tiêu biểu | Debian, Ubuntu | Fedora, CentOS Stream, RHEL | Arch Linux và các bản phái sinh | openSUSE Tumbleweed, openSUSE Leap, SUSE Linux Enterprise |
| Dạng gói hệ thống phổ biến | `.deb` | `.rpm` | Gói của pacman, thường gặp `.pkg.tar.zst` | `.rpm` |
| Công cụ quản lý cấp cao phổ biến | APT | DNF trên nhiều hệ thống truyền thống | pacman | Zypper |
| Công cụ/trạng thái gói nền | `dpkg` và cơ sở dữ liệu dpkg | RPM và cơ sở dữ liệu RPM | pacman và cơ sở dữ liệu tương ứng | RPM và cơ sở dữ liệu RPM |
| Mô hình phát hành | Tùy dự án: Debian stable, Ubuntu theo phiên bản; Debian còn có testing/unstable | Fedora, Stream và RHEL có mục tiêu, nhịp cập nhật khác nhau | Arch chính thức dùng rolling release | Tumbleweed rolling; Leap và SLE theo phiên bản |
| Điểm cần học khi vận hành | Kho/suite, APT, nâng cấp bản phát hành và cấu hình của từng bản phân phối | DNF, kho/luồng nội dung và chính sách của đúng sản phẩm | Cập nhật nhất quán, theo dõi thông báo và chủ động quản trị | Zypper, kho đúng dòng sản phẩm và cơ chế khôi phục nếu đã cấu hình |
| Điều không được giả định | Gói Debian bất kỳ cài an toàn trên Ubuntu | Fedora, Stream và RHEL là cùng một hệ thống | Mọi bản dựa Arch có cùng chính sách với Arch | Mọi RPM dành cho RHEL chạy được trên SUSE |

Bảng tập trung các hệ thống truyền thống quản lý gói trực tiếp trên máy. Trong cùng hệ sinh thái còn có các biến thể dạng image hoặc transactional, với quy trình cập nhật khác. Khi gặp biến thể đó, phải đọc tài liệu của chính biến thể trước khi dùng lệnh thay đổi hệ thống.

## 3. Họ Debian: kho gói và nhánh phát hành phải được phân biệt

### 3.1. Debian và Ubuntu có quan hệ nhưng không đồng nhất

Debian là một bản phân phối cộng đồng với các nhánh như stable, testing và unstable. Ubuntu sử dụng nhiều thành quả từ Debian nhưng có lịch phát hành, tập gói, cấu hình mặc định và chính sách hỗ trợ riêng.

Trên cả hai, `dpkg` làm việc với gói Debian và trạng thái cài đặt; APT bổ sung việc tìm gói từ kho và giải quyết phụ thuộc ở cấp cao hơn. Đuôi `.deb` cho biết một định dạng, chưa bảo đảm gói phù hợp với bản Ubuntu hoặc Debian cụ thể. Có thể khác tên phụ thuộc, phiên bản thư viện và cách tích hợp dịch vụ.

### 3.2. Stable, testing và unstable không phải ba mức quyền sử dụng

- **Stable:** bản phát hành hướng tới một tập phần mềm đã được đóng băng ở mốc phát hành, tiếp tục nhận các cập nhật theo chính sách của nhánh.
- **Testing:** tập gói đang được chuẩn bị để hình thành bản stable tiếp theo, với điều kiện chuyển gói và giai đoạn phát triển riêng.
- **Unstable:** nhánh phát triển nhận thay đổi mới; tên gọi không có nghĩa mọi chương trình luôn lỗi, nhưng cũng không mang cam kết vận hành như stable.

Các nhánh và trạng thái hiện hành được công bố trong [tài liệu Debian Releases](https://www.debian.org/releases/index). Không nên coi testing là “stable có gói mới hơn nhưng mọi điều kiện hỗ trợ giữ nguyên”.

### 3.3. Góc nhìn từ Ubuntu

Module dùng Ubuntu để thực hành APT, Snap, Netplan và nâng cấp LTS. Những kỹ năng như xem nguồn gói, đọc kế hoạch giao dịch và hiểu phụ thuộc có thể chuyển sang hệ Debian. Tuy nhiên:

- Không thêm kho Debian vào Ubuntu chỉ để tìm một phiên bản ứng dụng mới hơn.
- Không đổi tên suite trong cấu hình APT theo một bài viết dành cho bản phân phối khác.
- Không xem hướng dẫn nâng cấp Debian là quy trình nâng cấp Ubuntu LTS.

Một hướng dẫn dùng `apt` có thể đúng về cú pháp nhưng sai về kho, tên gói hoặc phiên bản đích. Chính sách kho và tương tác giữa các nhánh cần được hiểu trước khi kết hợp nguồn; [Debian Reference về quản lý gói](https://www.debian.org/doc/manuals/debian-reference/ch02.en) trình bày các thành phần này.

## 4. Hệ sinh thái Red Hat: phân biệt Fedora, CentOS Stream và RHEL

### 4.1. Cùng liên hệ phát triển, khác mục đích sản phẩm

**Fedora** là dự án cộng đồng có quan hệ upstream với RHEL, thường phù hợp khi muốn tiếp cận công nghệ và thành phần mới trong hệ sinh thái đó. **RHEL** là nền tảng doanh nghiệp với chính sách vòng đời, hỗ trợ và hệ sinh thái chứng nhận riêng. Không nên mô tả Fedora đơn giản là “RHEL miễn phí”, vì mục tiêu, lịch phát hành và cam kết của chúng khác nhau. Xem [so sánh Fedora và RHEL của Red Hat](https://www.redhat.com/en/topics/linux/fedora-vs-red-hat-enterprise-linux).

**CentOS Stream** là bản phân phối được cung cấp liên tục trong quá trình phát triển RHEL, nằm trước nội dung RHEL tương ứng. Nó không phải tên mới của mô hình CentOS Linux cũ. Tài liệu [About Stream](https://docs1.centos.org/centos-stream-docs/) giải thích vị trí của Stream trong quá trình phát triển.

Không nên đồng nhất từ “liên tục” của CentOS Stream với việc Arch không có các bản phát hành lớn truyền thống. Mỗi dự án có phạm vi nhánh, mục tiêu tương thích và chu kỳ riêng.

### 4.2. RPM khác DNF ở đâu?

RPM mô tả định dạng/công cụ và cơ sở dữ liệu gói ở lớp nền. DNF làm việc với kho, metadata, phụ thuộc và giao dịch ở mức cao hơn trên nhiều hệ thống trong họ này. [Tài liệu quản lý phần mềm RHEL 9](https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/9/html/managing_software_with_the_dnf_tool/index) là ví dụ về một quy trình gắn với đúng sản phẩm và phiên bản.

Điều cần kiểm tra trước khi cài gói:

1. Gói dành cho bản phân phối, phiên bản lớn và kiến trúc nào?
2. Kho có được hỗ trợ và có chính sách phù hợp không?
3. Tên gói, dịch vụ và đường dẫn cấu hình có khớp tài liệu không?
4. Workload có phụ thuộc chứng nhận hoặc hỗ trợ từ nhà cung cấp ứng dụng không?

Một RPM biên dịch cho Fedora không tự nhiên phù hợp với RHEL chỉ vì cả hai dùng RPM. Tương tự, các bản phân phối hướng tới tương thích hệ Enterprise Linux có chính sách và phạm vi hỗ trợ riêng; cần xác minh đúng dự án thay vì suy ra mọi bảo đảm của RHEL đều được chuyển nguyên vẹn.

### 4.3. Bài học khi đọc hướng dẫn từ Ubuntu

Một bài hướng dẫn trên RHEL có thể dùng DNF, tên gói và chính sách SELinux đặc thù của môi trường đó. Trên Ubuntu, thay `dnf install` bằng `apt install` chưa hoàn thành việc chuyển hướng dẫn. Còn phải đối chiếu tên package, tên service, đường dẫn, phiên bản ứng dụng và chính sách bảo mật.

Khi dịch vụ bị từ chối truy cập, cần kiểm tra cơ chế bảo mật thực tế. Không tắt SELinux hoặc AppArmor theo thói quen chỉ để làm cho lệnh trong bài hướng dẫn chạy được.

## 5. Họ Arch: rolling release và trách nhiệm cập nhật nhất quán

### 5.1. Arch Linux là điểm xuất phát chủ động cấu hình

Arch Linux sử dụng pacman để quản lý gói và mô hình **rolling release**: hệ thống được cập nhật liên tục thay vì thường xuyên chuyển giữa các bản phát hành lớn theo mô hình truyền thống. ISO được công bố định kỳ chủ yếu phục vụ cài mới; số ngày của ISO không phải số phiên bản bắt buộc cài lại cho máy đang hoạt động. [Trang tải Arch](https://archlinux.org/download/) nêu rõ vai trò của ảnh cài và cách cập nhật hệ thống đã có.

Arch phù hợp với người muốn hiểu và lựa chọn các thành phần của máy, nhưng khả năng tùy chọn đi kèm công việc quản trị: theo dõi thông báo, đọc thay đổi quan trọng và biết phục hồi khi một cấu hình cần can thiệp.

Không nên coi “tự cấu hình” là mục tiêu của mọi hệ thống. Một nhóm cần môi trường ứng dụng được nhà cung cấp chứng nhận có thể có ưu tiên hoàn toàn khác một máy học cấu trúc Linux.

### 5.2. Cập nhật nhất quán quan trọng hơn chỉ tìm gói mới

Các gói trong kho Arch được phát triển với giả định về trạng thái hệ thống được cập nhật nhất quán. **Partial upgrade** là tình trạng chỉ nâng một phần trong khi các thành phần liên quan vẫn ở phiên bản không phù hợp; đây không phải quy trình nâng cấp được Arch hỗ trợ.

Vì vậy, không chuyển nguyên thói quen “làm mới metadata rồi cài một gói riêng” từ hệ khác sang Arch mà chưa đọc quy trình. [Hướng dẫn bảo trì Arch](https://wiki.archlinux.org/title/System_maintenance) giải thích cách cập nhật và các hạn chế liên quan.

Trong bài so sánh này, người học không cần chạy lệnh nâng cấp Arch. Điều cần rút ra là cùng một thao tác mang tên “update” có thể có ý nghĩa và điều kiện vận hành khác nhau giữa các hệ quản lý gói.

### 5.3. Nguồn cộng đồng khác kho gói chính thức

Không đánh đồng mọi nguồn phần mềm có thể dùng trên Arch với kho chính thức. Đặc biệt, nội dung do người dùng chia sẻ để xây gói cần được đánh giá như mã và công thức xây dựng từ nguồn bên ngoài, có trách nhiệm kiểm tra của người dùng.

Một tiện ích trợ giúp cài gói không làm mất nhu cầu kiểm tra nguồn, script và phụ thuộc. Nguyên tắc này cũng áp dụng cho PPA trên Ubuntu hoặc kho bên thứ ba trên các họ khác: cơ chế cài đặt tiện lợi không tự tạo ra một cam kết bảo trì.

Các bản phái sinh dựa trên Arch có thể thay đổi kho, thời điểm đưa gói vào và công cụ quản lý. “Dựa trên Arch” không cho phép dùng mọi quy trình Arch mà bỏ qua tài liệu bản phái sinh.

## 6. Hệ sinh thái SUSE: Zypper và các dòng có mô hình phát hành khác nhau

### 6.1. Phân biệt openSUSE với sản phẩm SUSE Linux Enterprise

openSUSE là hệ sinh thái cộng đồng có các dòng phân phối; SUSE Linux Enterprise là dòng sản phẩm doanh nghiệp với chính sách và dịch vụ hỗ trợ riêng. Quan hệ kỹ thuật không có nghĩa mọi thỏa thuận hỗ trợ hay chứng nhận là giống nhau.

Hai ví dụ cần phân biệt:

- **openSUSE Tumbleweed:** rolling release, nhận các tập cập nhật theo mô hình của dự án.
- **openSUSE Leap:** phát hành theo phiên bản, có quan hệ tích hợp với nền SUSE Linux Enterprise tùy thế hệ.

[Tài liệu chọn bản phân phối openSUSE](https://doc.opensuse.org/documentation/tumbleweed/pick_an_image/) giải thích sự khác nhau về mô hình phát hành. Không gọi cả họ SUSE là rolling chỉ vì đã dùng Tumbleweed; cũng không áp quy trình cập nhật Leap cho mọi biến thể khác.

### 6.2. Cùng dùng RPM với Red Hat nhưng không chung hệ kho

Zypper là công cụ quản lý phần mềm quen thuộc trong hệ SUSE, làm việc với các kho và phụ thuộc trên nền RPM. Có thể gặp các công cụ quản trị tích hợp như YaST trên nhiều thế hệ sản phẩm, nhưng sự có mặt và phạm vi của chúng tùy phiên bản; không nên xem tên công cụ là điều kiện bất biến của cả họ.

Khác biệt giữa DNF và Zypper không chỉ là tên lệnh. Metadata kho, chính sách nhà cung cấp, cách tổ chức sản phẩm và giao dịch cần theo đúng hệ thống. [Hướng dẫn quản trị SLES 15 SP5](https://documentation.suse.com/sles/15-SP5/single-html/SLES-administration/book-administration.html) trình bày Zypper và RPM trong một môi trường cụ thể.

### 6.3. Snapshot hỗ trợ khôi phục khi được thiết kế đúng

Một số cấu hình SUSE/openSUSE dùng Btrfs và Snapper để hỗ trợ snapshot, giúp quay lại trạng thái hệ thống trong phạm vi được cấu hình. Đây là một điểm cần tìm hiểu khi thiết kế vận hành, nhưng không được suy ra rằng mọi lần cài SUSE đều có snapshot đầy đủ.

Snapshot cũng không thay thế backup độc lập. Phạm vi subvolume, dữ liệu bị loại trừ, tính nhất quán của ứng dụng và khả năng mất cả thiết bị lưu trữ vẫn phải được xem xét. Cần kiểm chứng khả năng khôi phục trên môi trường học tập trước khi dựa vào nó.

## 7. Hai trục so sánh quan trọng hơn tên họ

### 7.1. Bản phát hành theo phiên bản và rolling release

| Câu hỏi vận hành | Phát hành theo phiên bản | Rolling release |
| --- | --- | --- |
| Thay nền phần mềm lớn khi nào? | Thường tập trung vào mốc nâng cấp phiên bản, kèm cập nhật trong vòng đời | Diễn ra dần qua các lần cập nhật liên tục |
| Người vận hành cần chuẩn bị gì? | Lịch nâng cấp, điều kiện tương thích và kế hoạch hết hỗ trợ | Quy trình cập nhật đều đặn, theo dõi thay đổi và khả năng phục hồi |
| Có nhận bản vá bảo mật không? | Theo chính sách của nhánh và gói | Theo chính sách của dự án và trạng thái cập nhật |
| Số phiên bản ứng dụng cũ có nghĩa chưa vá không? | Không; có thể đã backport bản vá | Cũng không thể kết luận chỉ từ số upstream |
| Có thể bỏ cập nhật vô thời hạn không? | Không | Không |

“Stable” thường nói về việc kiểm soát thay đổi và mục tiêu của một nhánh, không có nghĩa phần mềm không thể lỗi. “Rolling” mô tả cách phân phối thay đổi, không có nghĩa mọi bản cập nhật đều lỗi. Độ phù hợp phụ thuộc workload, quy trình kiểm thử và khả năng bảo trì của đội vận hành.

### 7.2. Cộng đồng và hỗ trợ thương mại

Cộng đồng có thể cung cấp tài liệu, diễn đàn và cơ chế báo lỗi rất hữu ích. Hỗ trợ thương mại có thể bổ sung các cam kết, vòng đời, chứng nhận và kênh xử lý theo thỏa thuận. Không nên diễn giải thành “cộng đồng kém chất lượng” hoặc “trả phí thì không bao giờ có lỗi”.

Khi phần mềm nghiệp vụ chỉ hỗ trợ một tập hệ điều hành, yêu cầu đó có thể quyết định lựa chọn mạnh hơn sở thích trình quản lý gói. Phải đối chiếu phiên bản được chứng nhận, điều kiện subscription và phạm vi kiến trúc tại thời điểm triển khai. Không suy từ nhãn “Linux supported” ra hỗ trợ mọi Linux.

## 8. Đối chiếu công cụ mà không sao chép lệnh máy móc

Bảng sau chỉ minh họa truy vấn thông tin gói trên các hệ thống tương ứng. Không chạy cả bốn cột trên Ubuntu và không cài trình quản lý gói khác chỉ để thực hành bảng.

| Mục tiêu | Debian/Ubuntu | Hệ DNF/RPM | Arch | Hệ SUSE/Zypper |
| --- | --- | --- | --- | --- |
| Xem gói Bash đã cài | `dpkg-query -W bash` | `rpm -q bash` | `pacman -Q bash` | `rpm -q bash` |
| Xem chi tiết gói đã cài | `dpkg-query -s bash` | `rpm -qi bash` | `pacman -Qi bash` | `rpm -qi bash` |
| Tra thông tin từ kho/cơ sở dữ liệu công cụ | `apt show bash` | `dnf info bash` | `pacman -Si bash` | `zypper info bash` |
| Tìm gói theo tên/từ khóa | `apt search bash` | `dnf search bash` | `pacman -Ss bash` | `zypper search bash` |

Các lệnh đọc kho có thể dùng metadata cục bộ hoặc truy cập mạng tùy trạng thái và công cụ. Kết quả tìm thấy không đồng nghĩa gói đã cài. Nếu muốn kiểm tra máy hiện tại, ưu tiên lệnh truy vấn cơ sở dữ liệu gói đã cài.

Một tên gói không nhất thiết giống nhau giữa các bản phân phối. Ví dụ tên gói phát triển có thể dùng quy ước hậu tố khác; không thay tên theo suy đoán mà cần tra kho và tài liệu build của phần mềm.

### Ví dụ đọc một hướng dẫn cài dịch vụ

Giả sử một hướng dẫn yêu cầu cài `httpd` trên một hệ RHEL. Người học đang dùng Ubuntu không nên chỉ thay chữ `dnf` bằng `apt` rồi giữ nguyên mọi thứ. Cần đối chiếu:

1. Tên gói Apache HTTP Server trên Ubuntu.
2. Tên unit dùng để quản lý dịch vụ.
3. Bố cục cấu hình và cách bật cấu hình hoặc module.
4. Các thư mục dữ liệu, người dùng chạy dịch vụ và chính sách bảo vệ.
5. Phiên bản ứng dụng mà hướng dẫn giả định.

Cách chuyển kiến thức đúng là giữ mục tiêu “cài và vận hành máy chủ HTTP”, rồi ánh xạ từng thao tác sang cơ chế của hệ đích.

## 9. Thực hành trên Ubuntu: xác minh trước khi áp dụng tài liệu

Các bước sau chỉ quan sát, không thay kho, cài hay nâng cấp hệ thống.

### Bước 1 — Nhận diện hệ điều hành

```bash
cat /etc/os-release
uname -r
uname -m
```

Tìm các trường như `ID`, `VERSION_ID` và `ID_LIKE` nếu có. `ID_LIKE` gợi ý quan hệ hệ sinh thái, không chứng minh tương thích nhị phân hoặc cho phép dùng chung kho. Phiên bản kernel từ `uname -r` cũng không thay thế phiên bản bản phân phối.

### Bước 2 — Nhận diện công cụ sẵn có

```bash
command -v apt
command -v dpkg
command -v dnf
command -v pacman
command -v zypper
```

Trên Ubuntu thông thường sẽ tìm thấy APT và dpkg. Sự xuất hiện của một công cụ khác sau khi người dùng cài thêm không đổi danh tính của hệ điều hành. Danh sách lệnh sẵn có là bằng chứng bổ sung, chưa phải kết luận đầy đủ.

### Bước 3 — Đọc thông tin một gói nền

```bash
dpkg-query -W bash
apt-cache policy bash
```

Lệnh đầu đọc phiên bản gói Bash đã cài. Lệnh sau giúp quan sát phiên bản installed, candidate và các nguồn mà APT biết dựa trên metadata hiện có. Nếu máy chưa cập nhật metadata từ lâu, kết quả không đại diện cho trạng thái mới nhất của kho; bài này không yêu cầu thay đổi metadata để so sánh.

Ghi rõ ba dữ kiện: phiên bản đang cài, phiên bản ứng viên nếu có và nguồn được liệt kê. Không kết luận máy có lỗ hổng chỉ từ việc số phiên bản upstream trông thấp hơn một trang web khác; bản vá có thể được đưa ngược vào gói của bản phân phối.

### Bước 4 — Đánh giá một hướng dẫn trước khi dùng

Chọn một trang tài liệu chính thức trong các liên kết của bài và trả lời:

- Tài liệu dành cho bản phân phối, phiên bản và biến thể nào?
- Nó dùng trình quản lý gói nào?
- Lệnh trong trang chỉ đọc hay có thay đổi hệ thống?
- Phần kiến thức nào áp dụng được cho Ubuntu, phần nào cần ánh xạ lại?

Không thực thi lệnh sửa hệ thống của họ khác. Sản phẩm của bước này là một ghi chép giải thích điều kiện áp dụng.

### Mẫu ghi chép

| Dữ kiện | Kết quả của người học | Điều có thể kết luận |
| --- | --- | --- |
| `ID`, `VERSION_ID` | Tự điền | Danh tính và phiên bản hệ điều hành đang quan sát |
| `ID_LIKE` nếu có | Tự điền | Gợi ý quan hệ họ; không xác nhận tương thích gói |
| Kernel, kiến trúc | Tự điền | Môi trường thực thi hiện tại |
| Trình quản lý gói chính | Tự điền | Công cụ phù hợp cho quản lý gói hệ thống này |
| Nguồn gói Bash | Tự điền | Các nguồn APT đang biết, theo metadata hiện có |
| Tài liệu đã đối chiếu | Tự điền | Phạm vi áp dụng và phần cần chuyển đổi |

## 10. Chọn bản phân phối theo tình huống

### Máy học quản trị với Ubuntu làm chuẩn

Chọn đúng bản Ubuntu phù hợp bài thực hành và còn được hỗ trợ để giữ APT, Snap, Netplan và quy trình nâng cấp nhất quán. Khi tìm hiểu họ khác, dùng VM riêng nếu cần; không thêm kho hoặc chuyển công cụ quản lý của Ubuntu để giả lập một bản phân phối khác.

### Workload doanh nghiệp có danh sách chứng nhận

Trước hết xem danh sách hệ điều hành được nhà cung cấp ứng dụng hỗ trợ. Nếu yêu cầu một phiên bản RHEL hoặc SLES cụ thể, chọn và lập kế hoạch theo điều kiện đó. Một bản cùng họ chưa chắc thỏa mãn điều khoản hỗ trợ, dù có thể chạy ứng dụng về mặt kỹ thuật.

### Máy trạm muốn tiếp cận thay đổi nhanh

So sánh các lựa chọn như Fedora, Arch hoặc Tumbleweed bằng nhu cầu phần cứng, phần mềm và khả năng tự bảo trì. Không coi chúng là ba hệ tương đương: Fedora có nhịp phát hành của mình; Arch và Tumbleweed cùng rolling nhưng khác công cụ, cách tích hợp và quy trình cập nhật.

### Dịch vụ cần nền ổn định và kế hoạch nâng cấp rõ

Các dòng phát hành theo phiên bản như Ubuntu LTS, Debian stable hoặc dòng doanh nghiệp có thể là ứng viên. Quyết định cuối cùng còn phụ thuộc thời hạn hỗ trợ, gói cần dùng, kỹ năng nhóm và phương án nâng cấp. Không chọn chỉ vì một bản được gọi “ổn định” trong một bảng xếp hạng.

Một bản đề xuất tốt nên có: workload, phiên bản đích, nguồn gói, yêu cầu hỗ trợ, quy trình cập nhật và cách phục hồi. Nếu thiếu những dữ kiện này, so sánh logo và tên họ chưa đủ để đưa ra quyết định vận hành.

## 11. Tự kiểm tra và tự đối chiếu

### Câu hỏi

1. Vì sao không cài một RPM dành cho Fedora lên SUSE chỉ dựa vào đuôi `.rpm`?
2. Ubuntu có nguồn gốc liên hệ với Debian. Vì sao vẫn không nên thêm kho Debian vào Ubuntu để giải quyết nhanh một gói bị thiếu?
3. Fedora, CentOS Stream và RHEL có thể được dùng thay tên cho nhau không?
4. Tải một ISO Arch mới có đồng nghĩa máy Arch đang chạy phải cài lại theo ISO đó không?
5. Một gói có phiên bản upstream cũ hơn trên Ubuntu LTS có nhất thiết chưa được vá bảo mật không?
6. Cùng rolling release có bảo đảm Arch và Tumbleweed dùng cùng quy trình cập nhật không?
7. `ID_LIKE=debian` có đủ để kết luận mọi `.deb` của Debian dùng được trên máy không?

### Gợi ý đối chiếu

1. Định dạng gói chưa xác định phụ thuộc, chính sách, phiên bản thư viện hoặc cách tích hợp. Cần gói đúng bản phân phối, phiên bản và kiến trúc.
2. Kho có thể cung cấp tập phụ thuộc khác, tạo trạng thái hệ thống không nằm trong cấu hình được hỗ trợ. Cần tìm giải pháp phù hợp kho và phiên bản Ubuntu.
3. Không. Chúng có quan hệ phát triển nhưng khác mục tiêu, chu kỳ và chính sách hỗ trợ.
4. Không. ISO chủ yếu phục vụ cài mới; máy hiện có được bảo trì theo quy trình cập nhật rolling.
5. Không. Phải xem bản vá và thông tin gói của bản phân phối; backport có thể giữ số phiên bản upstream mà bổ sung sửa lỗi.
6. Không. Mô hình phát hành chỉ là một trục so sánh; công cụ, cách tích hợp và điều kiện nâng cấp vẫn khác.
7. Không. Trường này gợi ý quan hệ nền tảng, không cam kết tương thích nhị phân hay kho gói.

Khi chuyển từ Ubuntu sang một họ khác, hãy mang theo kỹ năng xác minh trạng thái, đọc log và hiểu phụ thuộc. Tên lệnh có thể thay đổi; thói quen kiểm tra đúng hệ điều hành, đúng phiên bản và đúng nguồn phần mềm phải được giữ lại.