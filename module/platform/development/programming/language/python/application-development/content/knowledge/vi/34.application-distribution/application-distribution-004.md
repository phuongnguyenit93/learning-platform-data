# Build riêng theo hệ điều hành, kiến trúc và phụ thuộc nhị phân

> **Trọng tâm bài học:** Xác định đúng từng biến thể ứng dụng Python theo hệ điều hành, kiến trúc tiến trình và toàn bộ chuỗi phụ thuộc nhị phân trước khi lập ma trận artifact. **Nguyên tắc cốt lõi:** Tương thích phải thỏa đồng thời mọi lớp của môi trường đích; một tên tệp hay tag wheel không chứng minh bundle đã được tạo và chạy đúng.

## Mục tiêu học tập

- Phân biệt phạm vi tương thích của mã nguồn, wheel và ứng dụng frozen.
- Đối chiếu OS, kiến trúc, Python/ABI và mức nền runtime để gán đúng năm wheel giả định vào ma trận.
- Phát hiện nhánh không hợp lệ khi thiếu kiến trúc native, sai ABI hoặc mâu thuẫn điều kiện libc.
- Lập hồ sơ artifact dự kiến có tên riêng, điều kiện chấp nhận và trạng thái bằng chứng trung thực.
- Đánh giá ngoại lệ và giữ nhánh bị chặn thay vì tự mở rộng cam kết hỗ trợ.

Một công cụ tổng hợp chi phí văn phòng chạy đúng trên máy lập trình viên vẫn có thể không mở được trên máy người nhận. Mã Python giống nhau, nhưng trình thông dịch, mô-đun mở rộng và thư viện hệ thống đi cùng nó có thể khác nhau. Đơn vị cần quản lý khi phân phối vì thế là **một biến thể ứng dụng cho một môi trường đích**, không chỉ là một bản sao mã nguồn.

Bài học tập trung vào cách xác định biến thể, đọc thông tin tương thích và thiết kế ma trận artifact cho ứng dụng Python. Đây là một phần của quá trình xây dựng và phát hành ứng dụng, từ CLI đến dịch vụ web; không thay thế bài học về viết API, cấu hình WSGI/ASGI hay triển khai máy chủ.

> Toàn bộ tình huống, tên gói nội bộ, bản kê và artifact dưới đây là dữ liệu tổng hợp phục vụ học tập. Chỉ phân tích văn bản và lập kế hoạch. Không cài phần mềm, build, chạy tệp nhị phân, ký, tải lên hay phát hành ứng dụng trong bài này. Tên tệp dự kiến không phải bằng chứng có sản phẩm thật.

## Nhìn tương thích theo nhiều lớp

Trước khi nói “hỗ trợ Linux” hay “bản 64-bit”, hãy mô tả đầy đủ môi trường cần phục vụ:

| Lớp | Câu hỏi cần chốt | Ví dụ trong một hồ sơ đích |
| --- | --- | --- |
| Hệ điều hành | Họ hệ điều hành và phiên bản tối thiểu nào? | macOS 13 trở lên trong phạm vi đã kiểm chứng |
| Kiến trúc tiến trình | Ứng dụng chạy bằng tập lệnh nào? | `x86_64` hoặc `arm64`, không chỉ ghi “64-bit” |
| Python | Implementation, phiên bản và cấu hình nào? | CPython 3.12, bản phát hành thông thường |
| ABI Python | Extension phải khớp giao diện nhị phân nào? | `cp312`, hoặc `abi3` nếu nhà cung cấp thực sự hỗ trợ |
| Runtime hệ thống | Có điều kiện về libc hoặc runtime C/C++ không? | Linux dùng glibc với mức nền được xác định |
| Phụ thuộc native | Tất cả thư viện liên kết có đúng biến thể không? | Extension và thư viện nó gọi đều khớp đích |
| Dữ liệu đi kèm | Có đủ mẫu báo cáo, font và tài nguyên không? | Mẫu UTF-8, biểu tượng và thông báo tiếng Việt |

**ABI** là giao ước ở mức nhị phân giữa các thành phần đã biên dịch: cách gọi hàm, biểu diễn dữ liệu và các ký hiệu mà thành phần khác trông đợi. Hai gói có cùng tên hàm ở mã nguồn chưa chắc thay thế được nhau ở mức này.

Có thể dùng mô hình tư duy:

```text
Biến thể = OS + mức nền OS/runtime + kiến trúc tiến trình
           + Python/ABI + tập phụ thuộc native + cách đóng gói
```

Đây là mô hình thiết kế, không phải công thức chuẩn hóa tên tệp. Một sản phẩm có thể chia sẻ mã nguồn giữa nhiều biến thể, trong khi vẫn cần hồ sơ phụ thuộc và bằng chứng chấp nhận riêng cho từng biến thể.

## Phân biệt thứ đang được phân phối

Ba lựa chọn dưới đây phục vụ các đối tượng nhận khác nhau:

| Đầu ra | Người nhận được gì? | Điều phải quản lý |
| --- | --- | --- |
| Mã nguồn | Mã và khai báo phụ thuộc | Môi trường Python, công cụ và phụ thuộc trên nơi triển khai |
| Wheel `.whl` | Gói cài vào một môi trường Python | Tương thích interpreter, ABI, platform và phụ thuộc của gói |
| Ứng dụng frozen | Bundle ứng dụng có Python và các thành phần được thu gom | Môi trường hệ điều hành đích cùng các thư viện vẫn cần bên ngoài bundle |

Wheel là một định dạng gói phân phối, không phải tên khác của ứng dụng độc lập. Quy ước tên wheel chứa tên dự án, phiên bản và các tag tương thích. Không áp dụng quy tắc đó một cách máy móc cho tệp nén chứa ứng dụng frozen. Xem [đặc tả Wheel của Python Packaging](https://packaging.python.org/en/latest/specifications/binary-distribution-format/).

Với PyInstaller, trình thông dịch đang dùng được đưa vào bundle. Người nhận thông thường không cần cài Python riêng, nhưng bundle vẫn gắn với nền tảng tạo ra nó. `onedir` và `onefile` thay đổi bố cục phân phối, không biến một bundle thành sản phẩm dùng được trên mọi OS. Muốn tạo bundle Windows thì dùng môi trường Windows; muốn bundle Linux thì dùng môi trường Linux. PyInstaller không phải công cụ biên dịch chéo giữa các hệ điều hành. Bài này đối chiếu hành vi theo [PyInstaller 6.11.1: cơ chế đóng gói](https://pyinstaller.org/en/v6.11.1/operating-mode.html).

Cũng không dùng một thư mục `.venv` sao chép từ máy này sang máy khác làm hợp đồng phân phối. Tài liệu [venv của Python 3.12](https://docs.python.org/3.12/library/venv.html) xem môi trường ảo là thứ có thể tái tạo, không phải thư mục có thể di chuyển tùy ý.

Đối với dịch vụ web, người vận hành có thể chọn phân phối gói vào môi trường máy chủ thay vì frozen CLI. Lúc đó ma trận vẫn phải mô tả Python và phụ thuộc native của môi trường chạy dịch vụ; tên WSGI hay ASGI không trả lời thay câu hỏi về tương thích nhị phân.

## Đọc wheel như một tập điều kiện

Ví dụ **giả định**, không phải gói để tìm và cài:

```text
ban_tin_native-0.4.0-cp312-cp312-win_amd64.whl
                         │     │        │
                         │     │        └─ platform
                         │     └────────── ABI
                         └──────────────── implementation/phiên bản Python
```

Trong ví dụ này, `cp312` ở vị trí Python tag chỉ CPython 3.12; `cp312` ở vị trí ABI tag là một điều kiện khác. `win_amd64` chỉ biến thể Windows x86-64, không có nghĩa “mọi Windows”. Cấu trúc ba tag và vai trò từng tag được giải thích trong [PEP 425](https://peps.python.org/pep-0425/).

Đối chiếu một số đuôi wheel thường gặp:

| Đuôi minh họa | Điều kiện được biểu diễn |
| --- | --- |
| `py3-none-any.whl` | Không ràng buộc ABI Python hay platform cụ thể trong wheel đó |
| `cp312-cp312-win_amd64.whl` | CPython 3.12, ABI tương ứng, Windows x86-64 |
| `cp312-cp312-macosx_13_0_arm64.whl` | CPython 3.12, ABI tương ứng, macOS từ 13 trên arm64 |
| `cp312-cp312-manylinux_2_28_x86_64.whl` | CPython 3.12, ABI tương ứng, họ nền tảng glibc với mức nền ghi trong tag |

Cách đọc tag và dạng macOS được mô tả trong [đặc tả platform compatibility tags](https://packaging.python.org/en/latest/specifications/platform-compatibility-tags/). Tag là tuyên bố tương thích của bên tạo gói, không phải biên bản đã kiểm thử ứng dụng của bạn.

Một wheel thuần Python của phần lõi vẫn có thể khai báo phụ thuộc vào một wheel native. Khi đó phạm vi chạy của cả ứng dụng bị giới hạn bởi chuỗi phụ thuộc, không phải chỉ bởi tag của phần lõi. Ngoài tag còn phải kiểm tra yêu cầu phiên bản Python và metadata phụ thuộc.

### Trường hợp `abi3`

Không mặc định lấy extension `cp311-cp311` dùng cho Python 3.12. CPython phân biệt khả năng tương thích ABI trong cùng nhánh minor với khả năng dùng qua nhiều nhánh minor. Limited API và Stable ABI là cơ chế có chủ đích để hỗ trợ trường hợp thứ hai. Tham khảo [C API Stability của Python 3.12](https://docs.python.org/3.12/c-api/stable.html).

Ví dụ một extension thực sự được nhà cung cấp phát hành với Stable ABI có thể giảm số biến thể theo Python. Nó vẫn có giới hạn OS, kiến trúc và thư viện ngoài. Không tự đổi nhãn một wheel để tạo khả năng tương thích mà nội dung chưa có.

## Các điểm khác nhau giữa nền tảng

### Windows: kiến trúc của ứng dụng và runtime đi kèm

Trong hồ sơ hỗ trợ, hãy ghi `Windows 11 x64` thay cho “Windows mới”. Phân biệt kiến trúc CPU của máy với kiến trúc tiến trình mà ứng dụng dự kiến chạy. Nếu một nhóm chỉ kiểm chứng bản x64 thì không tự thêm cam kết về bản ARM64 hoặc chế độ giả lập.

Extension có thể cần runtime C/C++. Microsoft yêu cầu kiến trúc gói Visual C++ Redistributable phù hợp với kiến trúc ứng dụng; phiên bản runtime cũng phải đáp ứng công cụ đã tạo ứng dụng. Xem [hướng dẫn Visual C++ Redistributable của Microsoft](https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist?view=msvc-170). Không suy ra rằng có Python trong bundle là đã xử lý mọi runtime khác.

Chính sách sản phẩm nên nói rõ runtime cần thiết là thành phần đã có trên máy đích, thành phần được phân phối hợp lệ cùng sản phẩm hay điều kiện cài đặt do bộ phận vận hành quản lý. Trong bài tĩnh này chỉ ghi nhận chính sách, không tải hay cài runtime.

### Linux: phải biết họ libc và mức nền

`manylinux_2_28_x86_64` là lời hứa của **wheel** về phạm vi glibc và kiến trúc theo chuẩn, không phải nhãn tự động áp lên toàn bộ ứng dụng frozen. Theo [PEP 600](https://peps.python.org/pep-0600/), một wheel khai báo mức nền nhưng dùng ký hiệu chỉ có ở glibc mới hơn là vi phạm lời hứa đó.

Linux dùng musl thuộc nhánh khác. [PEP 656](https://peps.python.org/pep-0656/) định nghĩa `musllinux` cho môi trường Python tương ứng; không xem tên Linux hay cùng CPU là đủ để thay thế hai họ này cho nhau.

Với PyInstaller 6.11.1, libc không được đưa vào bundle trên GNU/Linux. Hướng dẫn khuyên tạo bundle trên mức nền Linux cũ nhất dự định hỗ trợ. Một phụ thuộc thu gom từ môi trường mới hơn vẫn có thể nâng yêu cầu thực tế. Xem [ghi chú nền tảng của PyInstaller 6.11.1](https://pyinstaller.org/en/v6.11.1/usage.html#making-gnu-linux-apps-forward-compatible).

Vì vậy, “glibc từ 2.28” trong hồ sơ sản phẩm phải gắn với toàn bộ tập đầu vào, không chỉ với một wheel đã chọn. Nếu chỉ có hồ sơ của một dependency, kết luận đúng là “dependency này phù hợp điều kiện đã nêu”, chưa phải “ứng dụng đã được xác nhận chạy”.

### macOS: hai kiến trúc và mức nền OS

Có thể quản lý hai bản riêng `x86_64` và `arm64`, hoặc cân nhắc `universal2`. PyInstaller 6.11.1 hỗ trợ lựa chọn kiến trúc macOS; mặc định theo kiến trúc đang chạy. Tạo `universal2` đòi hỏi các thành phần cần thiết có đủ phần mã cho hai kiến trúc. Tham khảo [macOS multi-arch support](https://pyinstaller.org/en/v6.11.1/feature-notes.html#macos-multi-arch-support).

Tách riêng hai bản thường giúp thấy ngay thành phần nào còn thiếu ở một nhánh. Đổi lại, nhóm phải quản lý hai artifact và hướng dẫn lựa chọn rõ ràng. Có một archive tên “universal” chưa chứng minh bên trong đủ thành phần cho cả hai bên.

Mức nền macOS còn phụ thuộc các binary được thu gom. Yêu cầu của công cụ build không đồng nghĩa mức nền của toàn sản phẩm. Hồ sơ phải dùng giao của các điều kiện từ Python, extension, thư viện và hệ điều hành. Xem [yêu cầu PyInstaller 6.11.1](https://pyinstaller.org/en/v6.11.1/requirements.html) trước khi lựa chọn môi trường tạo bundle.

## Theo dõi cả cây phụ thuộc native

Giả sử extension của ứng dụng gọi tiếp một thư viện dựng bố cục:

```text
CLI Python
  ├─ phần lõi thuần Python
  └─ extension native
       └─ thư viện bố cục
            └─ runtime của hệ điều hành
```

Một hàng ma trận chỉ hợp lệ khi đường đi cần thiết trong cây này đều có lời giải. Chọn đúng wheel nhưng bỏ sót thư viện nó gọi chưa giải quyết xong việc đóng gói.

Một bản kê hữu ích nên có các cột:

| Trường | Mục đích |
| --- | --- |
| Tên và phiên bản thành phần | Biết chính xác đầu vào nào được xét |
| Nguồn và định danh nội dung | Phân biệt hai bản khác nhau có cùng tên hiển thị |
| OS, kiến trúc, ABI, mức nền runtime | Đối chiếu với biến thể đích |
| Đi cùng bundle hay do máy đích cung cấp | Tránh giả định mơ hồ về nơi nạp thư viện |
| Quyền phân phối, thông báo giấy phép | Không mặc định mọi thư viện đều được phép đóng gói lại |
| Bằng chứng và trạng thái | Phân biệt “dự kiến”, “đã rà metadata” và “đã xác nhận thực tế” |

Với import động hoặc thư viện nạp gián tiếp, không nên xem phân tích tự động là bản kê tuyệt đối. Đây là lý do cần hồ sơ phụ thuộc do nhóm duy trì, thay vì chỉ đếm số tệp đầu ra. Tuy nhiên, bài này không thay đổi cơ chế nạp thư viện và không thao tác với binary nào.

### Sơ đồ quyết định cho mỗi biến thể

```mermaid
flowchart TD
    A["Yêu cầu đích: OS, kiến trúc, Python"] --> B["Đối chiếu hồ sơ các phụ thuộc native"]
    B --> C{"Mọi lớp tương thích đều đủ dữ kiện?"}
    C -->|Có| D["Ghi manifest riêng của biến thể"]
    D --> E["Đưa nhánh vào ma trận artifact dự kiến"]
    E --> F["Đối chiếu đặc tả báo cáo và tài nguyên tiếng Việt"]
    F --> G["Kết luận thiết kế tĩnh, chưa có artifact"]
    C -->|Không| H["Giữ nhánh bị chặn và ghi điều kiện còn thiếu"]
    H --> B
```

Nhánh quay lại biểu thị việc rà lại hồ sơ sau khi bổ sung dữ kiện, không phải lệnh tải hay thay thế binary. Đối chiếu đặc tả ở đây chỉ dùng dữ liệu văn bản được cung cấp; không chuyển trạng thái sang đã kiểm chứng thực tế.

## Sản phẩm mẫu: công cụ Bản Tin Văn Phòng

Nhóm nội bộ dự kiến phát hành CLI `BanTinVanPhong` phiên bản `1.4.0`. Chức năng chỉ gồm đọc bảng chi phí, cộng theo phòng ban và tạo một báo cáo văn bản cùng ảnh xem trước. Dữ liệu không chứa thông tin cá nhân.

### Dữ kiện cố định của tình huống

- Mọi biến thể dùng cùng mã nguồn của phiên bản `1.4.0` và cùng tính năng.
- Python dự kiến đưa vào bundle là CPython `3.12.8`, bản phát hành thông thường; công cụ tham chiếu là PyInstaller `6.11.1`. Đây là lựa chọn cố định để học, không phải khuyến nghị dùng phiên bản mới nhất hay khẳng định các phiên bản đó đã được cài.
- `ban_tin_core` phiên bản `1.4.0` là phần lõi thuần Python.
- `ban_tin_native` phiên bản `0.4.0` là extension CPython ABI `cp312`, **không** dùng Stable ABI.
- Extension gọi thư viện giả định `office_layout` phiên bản `2.1`. Hồ sơ của từng nhánh xác nhận thư viện này cùng kiến trúc với extension và được phép phân phối kèm thông báo giấy phép.
- Định dạng chọn là bundle kiểu `onedir`, sau đó dự kiến lưu trữ cả thư mục. Bản macOS ở đây là CLI, không mặc định là `.app` GUI.
- Chỉ năm nhánh đích ở bảng tiếp theo nằm trong phạm vi. Không hỗ trợ musl, Windows ARM64, 32-bit hoặc chạy qua lớp giả lập trong tình huống này.
- Năm môi trường tạo bundle là năm hồ sơ độc lập trên đúng họ OS và kiến trúc đích. Mức nền được cung cấp như dữ liệu giả định của bài, chưa phải máy thực đã đo.

Dữ liệu văn bản đầu vào:

```csv
phong_ban,chi_phi_vnd
Hành chính,120000
Hành chính,80000
Kế toán,50000
```

Kết quả nghiệp vụ dự kiến:

```text
Hành chính: 200000 VND
Kế toán: 50000 VND
Tổng cộng: 250000 VND
```

Ảnh xem trước được yêu cầu chứa hai dòng phòng ban và tổng cộng, giữ đúng dấu tiếng Việt. Không có tệp ảnh hoặc binary thật trong tình huống. Đặc tả này giúp phân biệt lỗi cộng số với lỗi tài nguyên hiển thị; nó không xác nhận nền tảng nào đã chạy được.

### Kho wheel giả định được cung cấp

Bài tập cho trước năm tên wheel native sau; **không tìm kiếm, tải hoặc cài chúng**:

```text
W1  ban_tin_native-0.4.0-cp312-cp312-win_amd64.whl
W2  ban_tin_native-0.4.0-cp312-cp312-macosx_13_0_x86_64.whl
W3  ban_tin_native-0.4.0-cp312-cp312-macosx_13_0_arm64.whl
W4  ban_tin_native-0.4.0-cp312-cp312-manylinux_2_28_x86_64.whl
W5  ban_tin_native-0.4.0-cp312-cp312-manylinux_2_28_aarch64.whl
```

Hồ sơ đi kèm của fixture quy định mọi thành phần còn lại ở mỗi nhánh đều đáp ứng mức nền của nhánh đó. Với hai nhánh Linux, toàn bộ binary dự kiến không yêu cầu mức glibc cao hơn 2.28. Không suy rộng giả định này sang gói thật có tên gần giống.

### Ma trận artifact dự kiến

Đây là **kết quả thiết kế tĩnh mong đợi**, không phải danh sách tệp đã tạo thành công:

| ID | Môi trường tạo bundle giả định | Đích được mô tả | Wheel native | Tên archive dự kiến |
| --- | --- | --- | --- | --- |
| WIN-X64 | Windows 11 x64, CPython x64 | Windows 11 x64; runtime C/C++ theo bản kê | W1 | `bantin-1.4.0-windows11-x64-cp312.zip` |
| MAC-X64 | macOS 13 x86_64, CPython x86_64 | macOS từ 13, x86_64, trong phạm vi xác nhận sau này | W2 | `bantin-1.4.0-macos13-x86_64-cp312.tar.gz` |
| MAC-ARM | macOS 13 arm64, CPython arm64 | macOS từ 13, arm64, trong phạm vi xác nhận sau này | W3 | `bantin-1.4.0-macos13-arm64-cp312.tar.gz` |
| LINUX-X64 | Linux glibc 2.28, x86_64, CPython x86_64 | Linux dùng glibc từ 2.28, x86_64; không musl | W4 | `bantin-1.4.0-linux-glibc2.28-x86_64-cp312.tar.gz` |
| LINUX-ARM | Linux glibc 2.28, aarch64, CPython aarch64 | Linux dùng glibc từ 2.28, aarch64; không musl | W5 | `bantin-1.4.0-linux-glibc2.28-aarch64-cp312.tar.gz` |

Tổng cộng là **năm archive dự kiến cho một phiên bản ứng dụng**. Tên archive là quy ước của nhóm, không phải tag wheel chính thức. `cp312` ở đây giúp nhận diện nhánh runtime được đóng gói, không yêu cầu người nhận tự cài CPython 3.12.

Trong hồ sơ này, `x64` của Windows và `x86_64` của các nhánh còn lại đều nói đến họ x86-64; nhãn `arm64` và `aarch64` được dùng theo ngữ cảnh từng nền tảng. Chuẩn hóa tên trong hồ sơ giúp đối chiếu, nhưng không làm các binary khác OS thay thế được nhau.

Mỗi archive phải giữ đầy đủ thư mục ứng dụng, không chỉ tệp khởi động. Các tài nguyên báo cáo và thông báo giấy phép nằm trong danh mục đi kèm của mọi nhánh. Chi tiết đường dẫn hỗ trợ do công cụ đóng gói quyết định, không được suy từ cấu trúc mô phỏng trong bài.

### Một bản ghi manifest để đọc, không để chạy

```yaml
# Dữ liệu minh họa; không phải workflow hoặc lệnh build.
application: BanTinVanPhong
version: 1.4.0
variant: LINUX-ARM
source_reference: fixture-release-1.4.0
python:
  implementation: CPython
  version: 3.12.8
  extension_abi: cp312
packager:
  name: PyInstaller
  version: 6.11.1
  layout: onedir
target:
  os_family: linux
  architecture: aarch64
  libc_family: glibc
  libc_minimum: "2.28"
native_inputs:
  extension_wheel: ban_tin_native-0.4.0-cp312-cp312-manylinux_2_28_aarch64.whl
  layout_library: office_layout-2.1-linux-aarch64
expected_archive: bantin-1.4.0-linux-glibc2.28-aarch64-cp312.tar.gz
artifact_exists: false
artifact_sha256: null
validation: planned_only
```

`artifact_sha256: null` là chủ ý: chưa có nội dung artifact thì chưa có giá trị băm để xác nhận. Khi làm sản phẩm thật, định danh nguồn, ảnh môi trường, tập phụ thuộc và checksum phải được ghi từ bằng chứng thực tế. Không điền một chuỗi giả trông giống kết quả đo.

### Phân tích thiết kế và nhánh ngoại lệ

Sản phẩm hoàn chỉnh trong phạm vi phân tích tĩnh là ma trận năm hàng ở trên, bản ghi manifest mẫu LINUX-ARM và đặc tả báo cáo đầu-cuối từ CSV đến tổng cộng. Tất cả các archive vẫn là dự kiến, không phải tệp đã tạo. Ba quyết định thiết kế cần bảo vệ là:

1. **Tách biến thể, giữ chung chức năng:** năm môi trường cần năm hồ sơ đầu vào, nhưng đều dùng cùng phiên bản và cùng kết quả tổng hợp. Nhờ vậy sai khác ABI không bị nhầm thành khác biệt tính năng.
2. **Giữ cả thư mục và tài nguyên:** chọn bố cục `onedir` rồi lưu trữ đầy đủ thư mục giúp hợp đồng phân phối bao gồm thư viện bố cục, mẫu báo cáo và thông báo giấy phép; chỉ giao tệp khởi động sẽ không đáp ứng hợp đồng đó.
3. **Tách kế hoạch khỏi bằng chứng:** manifest ghi rõ `artifact_exists: false`, checksum rỗng và `validation: planned_only`. Cách ghi này cho phép hoàn tất thiết kế mà không báo nhầm rằng ứng dụng đã được build hoặc chấp nhận trên máy đích.

Điều kiện chấp nhận văn bản: **Given** CSV ba dòng đã cho và hồ sơ năm biến thể, **When** rà ma trận cùng đặc tả đầu ra, **Then** mỗi nhánh phải trỏ đúng wheel, giữ tổng Hành chính 200000 VND, Kế toán 50000 VND, tổng cộng 250000 VND và yêu cầu tiếng Việt có dấu. Đây là tiêu chí cho bước xác nhận thực tế được phép trong tương lai, không phải kết quả chạy thử ở bài này.

**Nhánh ngoại lệ:** nếu hồ sơ W3 không còn được cung cấp, chỉ MAC-ARM phải chuyển sang bị chặn do thiếu extension phù hợp. Không lấy W2 x86_64 hoặc wheel `cp311-cp311` để lấp chỗ trống; bốn nhánh còn lại vẫn chỉ có kế hoạch riêng, không tự được nâng thành đã tạo artifact. Báo cáo cần nêu đúng một nhánh thiếu đầu vào và giữ nguyên phạm vi hỗ trợ chưa được xác nhận.

## Tách công việc nhưng giữ cùng một hợp đồng phát hành

Một thiết kế nhiều nhánh nên tách các phần sau:

1. **Đầu vào dùng chung:** phiên bản ứng dụng, đặc tả chức năng, dữ liệu mẫu và chính sách hỗ trợ.
2. **Đầu vào theo nhánh:** Python, wheel native, thư viện đi kèm, mức nền runtime và tài nguyên đặc thù.
3. **Không gian riêng:** môi trường phụ thuộc, thư mục trung gian và tên artifact của mỗi nhánh. Không dùng kết quả tạm của nhánh này cho nhánh khác.
4. **Bản kê riêng:** định danh biến thể và trạng thái bằng chứng. Thiếu một nhánh không được che bằng trạng thái chung “release thành công”.
5. **Điều kiện chấp nhận chung:** cùng báo cáo nghiệp vụ, cùng phạm vi dữ liệu và cùng yêu cầu bảo toàn tiếng Việt.

Đây là ranh giới thiết kế cho một quy trình thực tế sau này, không phải yêu cầu chạy quy trình trong bài. Một file CI có năm tên job chưa chứng minh có năm môi trường đúng. Cần kiểm tra runner thực tế, interpreter và đầu vào từng nhánh khi có nhiệm vụ triển khai được cho phép.

Cùng một phiên bản dependency cũng chưa đảm bảo cùng đầu vào nhị phân. Hai nhánh có thể lấy hai wheel khác nhau của phiên bản đó. Ngược lại, tập phiên bản giống nhau không loại bỏ khác biệt do compiler, SDK hoặc thư viện hệ thống. Vì thế hồ sơ tái tạo phải ghi cả nguồn đầu vào và môi trường, thay vì chỉ ghi một danh sách tên gói.

Khi một dependency thiếu biến thể phù hợp, lựa chọn thiết kế là giữ nhánh ở trạng thái chưa sẵn sàng, thu hẹp phạm vi hỗ trợ hoặc chọn một phương án dependency đã được thẩm định. Không tự đổi tên tệp, thay ABI tag hoặc nhập một thư viện khác kiến trúc để làm hồ sơ trông đầy đủ.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Giao archive WIN-X64 cho người nhận Linux x86_64 vì cùng CPU | Bỏ qua OS và định dạng nhị phân; cùng kiến trúc không làm bundle Windows chạy như bundle Linux | Đối chiếu đồng thời OS và kiến trúc; với Linux glibc trong phạm vi fixture, chọn hàng LINUX-X64 thay WIN-X64 |
| Ghi một bản “64-bit” cho cả MAC-X64 và MAC-ARM | x86_64 và arm64 đều có thể được gọi là 64-bit nhưng khác tập lệnh; người nhận không biết chọn bản nào | Ghi rõ kiến trúc tiến trình ở cột đích và tên archive; giữ hai hàng riêng khi chưa đủ hồ sơ universal2 |
| Thay W3 bằng wheel `cp311-cp311` rồi vẫn ghi CPython 3.12 | Chỉ xét OS/CPU mà bỏ ABI; fixture không dùng Stable ABI nên đầu vào không đáp ứng hợp đồng | Giữ MAC-ARM bị chặn cho đến khi có đầu vào `cp312-cp312` phù hợp; không sửa tag để tạo vẻ tương thích |
| Dùng tag manylinux của một wheel để công bố toàn bundle hỗ trợ glibc 2.28 | Thư viện khác có thể đòi glibc cao hơn; kết luận vượt quá phạm vi bằng chứng | Rà mức nền của mọi binary trong hồ sơ; nếu thư viện cần 2.34 thì chưa chấp nhận tuyên bố 2.28, phải giải quyết đầu vào hoặc đổi chính sách |
| Chỉ ghi extension, bỏ thư viện `office_layout` và tài nguyên báo cáo | Bản kê không bao phủ phụ thuộc gián tiếp; bundle có thể thiếu thư viện hoặc mất đầu ra tiếng Việt dù tên wheel đúng | Bổ sung phiên bản, kiến trúc, nơi cung cấp và quyền phân phối của thư viện; đưa mẫu, tài nguyên tiếng Việt và thông báo giấy phép vào điều kiện chấp nhận |
| Báo “đã build đủ năm bản” chỉ từ năm tên archive | Nhầm kế hoạch với hiện vật; không có nội dung để lập checksum hay bằng chứng chấp nhận | Báo “ma trận dự kiến gồm năm biến thể”; giữ `artifact_exists: false`, checksum rỗng và trạng thái dự kiến cho đến khi có bằng chứng thực tế |

## Bài thực hành

Chỉ dùng các bảng và dữ kiện đã cho. Không cần máy Windows, Mac hay Linux để trả lời.

### Đề bài

1. Gán W1–W5 cho năm biến thể. Cần bao nhiêu archive cho phiên bản `1.4.0` theo chính sách hiện tại?
2. Một người nhận dùng Linux aarch64 với glibc 2.31; người khác dùng Linux aarch64 với musl 1.2. Theo hợp đồng fixture, chọn archive nào hoặc ghi ngoài phạm vi? Phân biệt điều kiện khớp metadata với xác nhận chạy thực tế.
3. Nhánh MAC-ARM chỉ có wheel `ban_tin_native-0.4.0-cp311-cp311-macosx_13_0_arm64.whl`. Có đủ điều kiện thay W3 không? Dữ kiện nào quyết định?
4. Đề xuất gộp hai nhánh macOS thành một bản `universal2`, nhưng hồ sơ `office_layout` mới có phần arm64. Có được giảm ma trận còn bốn archive ngay không?
5. Một bản kê LINUX-X64 ghi glibc tối thiểu 2.28, còn hồ sơ thư viện đi kèm ghi cần glibc 2.34. Bản kê có nhất quán không? Phải giữ trạng thái thế nào?
6. Một người gửi đủ năm tên archive nhưng mọi `artifact_exists` đều là `false`. Viết một câu báo cáo đúng sự thật về mức độ hoàn thành.
7. Với CSV đã cho, nêu kết quả tổng hợp cần xuất hiện ở mọi nhánh. Vì sao chỉ mở được ứng dụng chưa đủ cho điều kiện chấp nhận này?

<details>
<summary>Đáp án gợi ý cho 7 bài thực hành</summary>

1. WIN-X64→W1, MAC-X64→W2, MAC-ARM→W3, LINUX-X64→W4, LINUX-ARM→W5. Có năm archive dự kiến, không phải năm phiên bản tính năng.
2. Trường hợp glibc 2.31 khớp phạm vi metadata của LINUX-ARM trong fixture; chọn `bantin-1.4.0-linux-glibc2.28-aarch64-cp312.tar.gz`. Trường hợp musl ngoài phạm vi. Cả hai kết luận đều không tạo ra bằng chứng ứng dụng đã được chạy.
3. Không. Fixture yêu cầu extension ABI `cp312` và loại trừ Stable ABI. Cùng arm64 và cùng mức nền macOS chưa đáp ứng điều kiện Python/ABI.
4. Không. Hồ sơ chưa chứng minh đủ hai kiến trúc trên toàn chuỗi phụ thuộc. Giữ hai nhánh hiện tại; đề xuất gộp còn ở trạng thái chưa đủ dữ kiện.
5. Không nhất quán. Yêu cầu thực tế đã vượt mức nền công bố. Đánh dấu nhánh bị chặn ở bước thiết kế, chưa chấp nhận phạm vi 2.28; phải giải quyết đầu vào hoặc sửa chính sách hỗ trợ trước khi có kết luận khác.
6. Ví dụ: “Đã hoàn thành ma trận dự kiến gồm năm biến thể; chưa tạo và chưa xác nhận artifact nào.” Không dùng câu “đã build xong năm nền tảng”.
7. Hành chính `200000 VND`, Kế toán `50000 VND`, tổng `250000 VND`. Mở được chương trình mới phản ánh một phần điều kiện; còn phải đáp ứng số liệu và cách thể hiện đã đặc tả. Trong bài này các giá trị chỉ được đối chiếu bằng phép cộng và nội dung văn bản.

</details>

## Câu hỏi tự kiểm tra

1. Wheel và bundle frozen khác nhau ở đối tượng tiếp nhận và việc cung cấp Python như thế nào?
2. Vì sao phải ghi kiến trúc tiến trình thay vì chỉ ghi kiến trúc CPU hoặc “64-bit”?
3. Tag `py3-none-any` của phần lõi có đủ để kết luận toàn ứng dụng không phụ thuộc nền tảng không?
4. Stable ABI có loại bỏ nhu cầu phân biệt OS, kiến trúc và thư viện ngoài không? Vì sao?
5. Tại sao cùng danh sách tên và phiên bản dependency vẫn chưa đủ mô tả đầu vào nhị phân để tái tạo?
6. `artifact_sha256: null` và `validation: planned_only` cho người đọc biết điều gì, và chưa cho biết điều gì?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Wheel được cài vào một môi trường Python tương thích do bên nhận quản lý; bundle frozen thu gom trình thông dịch và thành phần ứng dụng cho một nền tảng đích. Có Python đi kèm không đồng nghĩa mọi runtime hệ thống đều đã được đưa vào bundle.
2. Binary phải phù hợp tiến trình thực thi và các thành phần được nạp cùng nó. Tên CPU của máy hoặc độ rộng 64-bit không phân biệt được x86_64 với arm64, cũng không chứng minh chế độ giả lập đã được hỗ trợ.
3. Không. Tag đó mô tả wheel phần lõi, nhưng phần lõi có thể khai báo phụ thuộc native. Phải xét cả chuỗi phụ thuộc và metadata Python để kết luận phạm vi ứng dụng.
4. Không. Stable ABI có thể giảm số nhánh theo phiên bản Python khi extension thực sự dùng cơ chế này; nó không chuyển đổi tập lệnh, OS hay yêu cầu của thư viện được liên kết.
5. Một phiên bản có thể có nhiều wheel theo OS/ABI/kiến trúc; compiler, SDK và thư viện hệ thống cũng khác nhau. Hồ sơ cần định danh nội dung đầu vào và môi trường, không chỉ tên phiên bản.
6. Hai trường này nói hồ sơ mới ở mức kế hoạch và chưa có checksum artifact được ghi nhận. Trong manifest mẫu, `artifact_exists: false` còn khẳng định chưa có artifact; không trường nào là bằng chứng build thành công hay kiểm chứng chạy đúng trên đích.

</details>

## Checklist trước khi xuất bản

Trong bài này chỉ đánh dấu khi rà hồ sơ văn bản thấy đủ dữ kiện; checklist không cho phép tạo hoặc phát hành artifact thật.

- [ ] Mỗi hàng đích ghi rõ OS, kiến trúc tiến trình, Python/ABI và mức nền runtime; không dùng “64-bit” thay cho kiến trúc.
- [ ] Năm hàng WIN-X64, MAC-X64, MAC-ARM, LINUX-X64, LINUX-ARM lần lượt trỏ W1, W2, W3, W4, W5 và có tên archive không trùng.
- [ ] Hồ sơ của từng extension và thư viện gián tiếp cùng kiến trúc với nhánh, không dùng wheel ABI cp311 cho nhánh cp312 của fixture.
- [ ] Các nhánh Linux ghi glibc từ 2.28 theo dữ kiện toàn chuỗi; không nhận musl vào phạm vi này.
- [ ] Hai nhánh macOS giữ riêng, trừ khi có hồ sơ chứng minh mọi thành phần cần thiết đủ cả hai kiến trúc cho universal2.
- [ ] Nhánh Windows ghi rõ chính sách runtime C/C++ và nguồn cung cấp, không suy từ việc bundle có Python.
- [ ] Danh mục phân phối bao gồm đầy đủ thư mục onedir, mẫu báo cáo, tài nguyên tiếng Việt và thông báo giấy phép.
- [ ] Điều kiện chấp nhận ghi đủ ba số 200000, 50000, 250000 VND và yêu cầu bảo toàn dấu tiếng Việt, không chỉ điều kiện mở ứng dụng.
- [ ] Nhánh thiếu hoặc mâu thuẫn hồ sơ được đánh dấu bị chặn, nêu điều kiện cần bổ sung và không dùng đầu vào nhánh khác để che thiếu hụt.
- [ ] Mọi trạng thái phân biệt kế hoạch với hiện vật: chưa có artifact thì không điền checksum giả hoặc báo build/phát hành thành công.

## Những kết luận cần giữ

- Chốt môi trường đích trước khi chọn đầu vào và đặt tên artifact.
- Tách phạm vi của wheel, bundle frozen và môi trường triển khai.
- Đọc cả cây phụ thuộc, không chỉ tên gói cấp đầu tiên.
- Quản lý mỗi biến thể như một đơn vị có hồ sơ và trạng thái riêng.
- Ma trận hợp lý là đầu ra thiết kế. Chỉ bằng chứng thực tế mới cho phép báo cáo một sản phẩm đã được tạo và chấp nhận trên nền tảng đích.

## Tài liệu tham khảo

- [PyPA — Platform compatibility tags](https://packaging.python.org/en/latest/specifications/platform-compatibility-tags/): tra cấu trúc tag interpreter, ABI, platform và cách diễn đạt nền tảng như macOS, manylinux.
- [PEP 600 — Future manylinux Platform Tags](https://peps.python.org/pep-0600/): tra ý nghĩa lời hứa tương thích glibc của wheel manylinux và giới hạn của mức nền công bố.
- [PEP 656 — Platform Tag for Linux Distributions Using Musl](https://peps.python.org/pep-0656/): phân biệt phạm vi musllinux với manylinux khi phân loại môi trường Linux.
- [PyInstaller 6.11.1 — Operating Mode](https://pyinstaller.org/en/v6.11.1/operating-mode.html): tra cách thu gom trình thông dịch, bố cục bundle và ranh giới nền tảng của ứng dụng frozen.
- [PyInstaller 6.11.1 — macOS multi-arch support](https://pyinstaller.org/en/v6.11.1/feature-notes.html#macos-multi-arch-support): tra yêu cầu kiến trúc và universal2 khi quyết định giữ riêng hay gộp hai nhánh macOS.
