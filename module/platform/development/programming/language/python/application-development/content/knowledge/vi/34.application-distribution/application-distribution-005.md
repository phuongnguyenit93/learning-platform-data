# Quản lý thư mục cấu hình, dữ liệu người dùng và quyền ghi

> **Trọng tâm bài học:** tách bản cài khỏi cấu hình, dữ liệu bền vững và cache của đúng danh tính chạy ứng dụng. **Nguyên tắc cốt lõi:** vị trí lưu đúng không đồng nghĩa có quyền ghi; khi thao tác bị từ chối đúng chính sách, phải báo chưa lưu, giữ trạng thái theo hợp đồng và không tự mở rộng quyền hay âm thầm đổi đích.

## Mục tiêu học tập

- Phân loại cấu hình, dữ liệu bền vững, trạng thái và cache theo khả năng khôi phục và vòng đời.
- Chọn vị trí lưu theo quy ước nền tảng, tách khỏi bản cài và thư mục làm việc hiện tại.
- Phân biệt quyền đọc, quyền ghi và danh tính tiến trình với người dùng nghiệp vụ của dịch vụ web.
- Thiết kế hợp đồng đọc mặc định, kiểm tra schema và báo lỗi lưu mà không làm mất dữ liệu cũ.
- Đối chiếu các snapshot fixture để xác nhận đúng chủ sở hữu, đúng đích lưu và trạng thái không đổi khi bị từ chối.

Một ứng dụng chạy tốt trong thư mục mã nguồn vẫn có thể hỏng ngay sau khi được phân phối: thư mục cài đặt không cho ghi, tài khoản chạy dịch vụ khác tài khoản phát triển, hoặc người dùng mở công cụ từ một thư mục làm việc khác. Đây là vấn đề thiết kế vòng đời dữ liệu, không chỉ là ghép tên tệp.

Bài học này thuộc phần **Phân phối ứng dụng** của mô-đun **PYTHON_APPLICATION_DEVELOPMENT**. Mục tiêu là chọn đúng nơi lưu cấu hình và dữ liệu cho ứng dụng Python, tách quyền của từng người dùng, và trả lỗi rõ ràng khi một thao tác ghi bị từ chối đúng chính sách. Các nguyên tắc áp dụng cho CLI, ứng dụng desktop và tiến trình web hoặc tác vụ nền, nhưng danh tính sở hữu dữ liệu của chúng không giống nhau.

**Mốc kỹ thuật:** ví dụ cú pháp dùng Python 3.13; phần chọn đường dẫn đối chiếu `platformdirs` **4.3.6**; phần Linux/Unix đối chiếu XDG Base Directory Specification **0.8**. Đây là các mốc cụ thể, không phải tuyên bố về phiên bản mới nhất. Không suy hành vi của một phiên bản thư viện từ tài liệu `latest` của phiên bản khác.

**Ranh giới thực hành:** mọi tài khoản, tên ứng dụng và vùng lưu trữ trong bài đều là dữ liệu tổng hợp. Phần mô phỏng chỉ dùng chuỗi, `PurePath` và từ điển trong bộ nhớ. Không có yêu cầu chạy ví dụ, tạo tệp trên máy thật, thay quyền hệ thống, thử ghi vào đường dẫn máy chủ, hoặc truy cập hồ sơ của người dùng thật. Kết quả mẫu bên dưới là kết quả suy luận để tự đối chiếu, không phải nhật ký đã thực thi.

## Tách nơi cài ứng dụng khỏi nơi lưu dữ liệu

Hãy coi bản phân phối là phần có thể thay thế, còn dữ liệu người dùng là phần cần giữ lại.

```text
Bản cài ứng dụng                         Hồ sơ ứng dụng của một tài khoản
├── mã Python / chương trình đóng gói    ├── cấu hình đã chọn
├── mẫu cấu hình mặc định                ├── dữ liệu nghiệp vụ
└── tài nguyên chỉ đọc                   ├── trạng thái lần chạy trước
                                        └── cache có thể tái tạo
```

Không lấy thư mục chứa `__file__`, thư mục môi trường ảo, vị trí executable hoặc thư mục làm việc hiện tại làm nơi ghi mặc định. Chúng có thể tình cờ ghi được ở máy phát triển nhưng không đại diện cho hồ sơ của người dùng. Đặc biệt, việc thay môi trường ảo hoặc nâng cấp ứng dụng không được làm mất cơ sở dữ liệu cá nhân.

Cũng không tự động ghi `settings.toml` vào thư mục hiện tại chỉ vì người dùng vừa chạy lệnh ở đó. Nếu ứng dụng có chế độ cấu hình theo dự án, đó phải là một tính năng riêng, có lựa chọn và quy tắc ưu tiên được công bố. Thư mục dự án không thay thế ngầm cho cấu hình cá nhân.

Ví dụ xuyên suốt là ứng dụng giả định **GhiChu**, do **HocLieu** phát hành. Nó lưu ngôn ngữ giao diện và dữ liệu ghi chú cục bộ. Không có tài khoản mạng, khóa truy cập, API thật hay thông tin cá nhân trong ví dụ.

## Phân loại trước khi chọn thư mục

| Nhóm | Ví dụ trong GhiChu | Khi mất có thể làm gì? | Quyết định thiết kế |
|---|---|---|---|
| Cấu hình | Ngôn ngữ giao diện, lựa chọn xuất tệp | Có thể dựng mặc định, nhưng mất lựa chọn của người dùng | Lưu trong vùng cấu hình cá nhân; chỉ ghi khi có yêu cầu lưu |
| Dữ liệu bền vững | Ghi chú, tệp đính kèm, SQLite của ứng dụng | Không thể suy lại từ mã chương trình | Lưu trong vùng dữ liệu cá nhân; có kế hoạch sao lưu |
| Trạng thái | Vị trí cửa sổ, mục vừa mở | Có thể bỏ nhưng trải nghiệm bị gián đoạn | Tách về mặt trách nhiệm với cấu hình và dữ liệu nghiệp vụ |
| Cache | Chỉ mục tìm kiếm có thể dựng lại | Tái tạo từ dữ liệu gốc | Được phép bỏ và dựng lại; không để bản ghi duy nhất tại đây |
| Dữ liệu tạm trong một phiên | Nội dung trung gian của một thao tác | Bỏ khi thao tác kết thúc | Không dùng làm nơi lưu lâu dài |
| Tài liệu người dùng chủ động xuất | Bản xuất mà người dùng chọn đích | Thuộc quy trình làm việc của người dùng | Không coi là cache; đích xuất phải rõ ràng |
| Bí mật | Ví dụ thực tế có thể là thông tin xác thực | Không nên lưu như lựa chọn giao diện | Dùng cơ chế quản lý bí mật phù hợp; bài này không lưu bí mật |

Tên nhóm mang ý nghĩa về sao lưu, khôi phục và lỗi. Một cơ sở dữ liệu nhỏ vẫn là dữ liệu bền vững, không trở thành cache chỉ vì có ít byte. Ngược lại, bản chỉ mục lớn vẫn là cache nếu luôn tái tạo được.

Gỡ cài đặt ứng dụng cũng không đồng nghĩa với đồng ý xóa ghi chú. Việc xóa dữ liệu cá nhân phải là thao tác riêng, có phạm vi rõ ràng. Tách đúng nhóm giúp trình cập nhật không vô tình xóa dữ liệu cần giữ.

## Quy ước nền tảng và giới hạn của đường dẫn mẫu

### Linux và các hệ thống theo XDG

Các biểu thức sau là **ký hiệu tài liệu**, không phải các đích để thử đọc hoặc ghi trên máy đang dùng:

| Mục đích | Biến XDG | Cơ sở mặc định khi biến không đặt hoặc rỗng |
|---|---|---|
| Cấu hình | `XDG_CONFIG_HOME` | `$HOME/.config` |
| Dữ liệu | `XDG_DATA_HOME` | `$HOME/.local/share` |
| Cache | `XDG_CACHE_HOME` | `$HOME/.cache` |
| Trạng thái | `XDG_STATE_HOME` | `$HOME/.local/state` |

Ứng dụng thêm tên riêng, chẳng hạn `GhiChu`, vào cơ sở tương ứng. XDG yêu cầu các biến đường dẫn là đường dẫn tuyệt đối. Thư mục tìm kiếm cấu hình dùng chung không phải đích ghi cá nhân. Runtime cũng là một nhóm riêng, không phải nơi để SQLite lâu dài. Xem [XDG Base Directory Specification 0.8](https://specifications.freedesktop.org/basedir/0.8/).

Một chi tiết phiên bản quan trọng: mã `platformdirs` 4.3.6 đọc `XDG_CONFIG_HOME` và dùng giá trị mặc định khi giá trị rỗng; không nên gán cho nó bảo đảm tự loại mọi giá trị tương đối theo đặc tả. Khi triển khai mốc này, cấu hình môi trường phải được kiểm soát và giá trị nhận được phải được kiểm tra là tuyệt đối trước khi cho adapter lưu trữ sử dụng. Không biến giá trị sai thành một đường dẫn tương đối theo thư mục làm việc. Nguồn đối chiếu: [triển khai Unix tại tag 4.3.6](https://github.com/tox-dev/platformdirs/blob/4.3.6/src/platformdirs/unix.py).

### Windows

Windows phân biệt dữ liệu cục bộ với dữ liệu thuộc hồ sơ roaming. Theo quy ước Known Folders, hai cơ sở thường được biểu diễn là `%LOCALAPPDATA%` và `%APPDATA%`; đây là ký hiệu, không phải chuỗi đường dẫn đã được mở rộng. Không ghép cứng tên ổ đĩa hay tên người dùng. [Microsoft: Known Folder IDs](https://learn.microsoft.com/en-us/windows/win32/shell/knownfolderid).

Với `platformdirs` 4.3.6, `roaming=False` chọn Local cho dữ liệu; `roaming=True` chọn Roaming. `user_config_dir` của Windows dùng cùng cách tính với `user_data_dir`. Bài này chọn cấu hình nhỏ ở Roaming và cơ sở dữ liệu cục bộ ở Local bằng **hai đối tượng riêng**. Chọn Roaming không tự xây một cơ chế đồng bộ cho ứng dụng, cũng không giải quyết xung đột SQLite. [Triển khai Windows 4.3.6](https://github.com/tox-dev/platformdirs/blob/4.3.6/src/platformdirs/windows.py).

### macOS

Ở mốc `platformdirs` 4.3.6, cả `user_config_dir` và `user_data_dir` đều dựa trên `~/Library/Application Support/<appname>`; cache dùng `~/Library/Caches/<appname>`. Hai nhóm cấu hình và dữ liệu vì vậy có thể cùng một gốc vật lý. Ta vẫn phân biệt chúng bằng tên tệp hoặc thư mục con. [Triển khai macOS 4.3.6](https://github.com/tox-dev/platformdirs/blob/4.3.6/src/platformdirs/macos.py).

Không nhầm một tệp TOML do ứng dụng quản lý với hệ thống preferences gốc của macOS. Apple hướng dẫn dùng API preferences cho kiểu dữ liệu đó. Ứng dụng có App Sandbox còn có vị trí lưu trữ theo container; bảng đường dẫn của một CLI thông thường không phải hợp đồng cho mọi gói macOS. Khi làm ứng dụng native hoặc sandboxed, theo API và ràng buộc đóng gói tương ứng. [Apple: Accessing Files and Directories](https://developer.apple.com/library/archive/documentation/FileManagement/Conceptual/FileSystemProgrammingGuide/AccessingFilesandDirectories/AccessingFilesandDirectories.html), [Apple: applicationSupportDirectory](https://developer.apple.com/documentation/foundation/url/applicationsupportdirectory).

### Không biến quy ước thành lời hứa về quyền

Đường dẫn đúng mục đích chưa chắc ghi được: hồ sơ có thể ở chế độ chỉ đọc, bị giới hạn dung lượng hoặc không sẵn sàng trong phiên chạy. Thư viện chọn thư mục không cấp thêm quyền. Không dùng việc tìm được tên đường dẫn như bằng chứng thao tác lưu sẽ thành công.

## Một lớp chuyên trách chọn vị trí

Ứng dụng nên tập trung cách tính đường dẫn ở một chỗ thay vì ghép chuỗi trong từng lệnh CLI hay từng route API. Đoạn sau chỉ minh họa cấu hình API ở mốc thư viện đã nêu, **không phải bước thực hành cần thực thi**:

```python
from dataclasses import dataclass
from pathlib import Path

from platformdirs import PlatformDirs


@dataclass(frozen=True)
class AppPaths:
    config_file: Path
    database_file: Path
    cache_root: Path


def locate_paths() -> AppPaths:
    config_dirs = PlatformDirs(
        appname="GhiChu",
        appauthor="HocLieu",
        roaming=True,
        ensure_exists=False,
    )
    local_dirs = PlatformDirs(
        appname="GhiChu",
        appauthor="HocLieu",
        roaming=False,
        ensure_exists=False,
    )
    roots = (
        config_dirs.user_config_path,
        local_dirs.user_data_path,
        local_dirs.user_cache_path,
    )
    if not all(root.is_absolute() for root in roots):
        raise ValueError("Vị trí hồ sơ ứng dụng phải là đường dẫn tuyệt đối")
    config_root, data_root, cache_root = roots
    return AppPaths(
        config_file=config_root / "settings.toml",
        database_file=data_root / "database" / "notes.sqlite3",
        cache_root=cache_root,
    )
```

Các thuộc tính `_path` trả về đối tượng `Path`. `ensure_exists=False` chỉ tính vị trí, không tự tạo thư mục khi truy cập thuộc tính. Ngược lại, `ensure_exists=True` có thể tạo cả thư mục cha còn thiếu; nó không thay thế chính sách quyền. `version` là thành phần đường dẫn tùy chọn. Những chi tiết này được xác nhận ở [API nguồn của platformdirs 4.3.6](https://github.com/tox-dev/platformdirs/blob/4.3.6/src/platformdirs/api.py).

Thiết kế trên có vài lựa chọn có chủ đích:

- Tên `GhiChu` và `HocLieu` là định danh ổn định, không đổi theo bản dịch giao diện.
- `locate_paths()` không tạo cơ sở dữ liệu, không đọc cấu hình và không ghi mặc định. Việc khởi tạo chỉ diễn ra khi tính năng thực sự cần.
- Thư mục `database` giúp tách dữ liệu nghiệp vụ ngay cả khi cấu hình và dữ liệu cùng gốc trên một nền tảng.
- Không truyền số phiên bản phát hành vào `version`. Nếu mỗi bản vá có một gốc dữ liệu khác nhau, người dùng dễ tưởng ghi chú bị mất. Phiên bản schema cần được quản lý riêng bên trong dữ liệu.
- Các route API, lệnh CLI và worker nền nhận `AppPaths` hoặc một dịch vụ lưu trữ qua tham số. Chúng không tự chọn lại đường dẫn bằng các quy tắc khác nhau.

Việc gọi thư viện thật có thể tham khảo môi trường của tiến trình. Bài thực hành tiếp theo không gọi `locate_paths()`; nó cung cấp vị trí tổng hợp trực tiếp để không phụ thuộc máy của người đọc.

## Quyền ghi: đủ cho chủ sở hữu, không rộng hơn nhu cầu

### Hiểu quyền trên POSIX

Trong mô hình quyền POSIX cơ bản, quyền tệp và quyền thư mục khác nhau:

| Đối tượng | Quyền cần hiểu | Ý nghĩa thực hành |
|---|---|---|
| Tệp | Đọc hoặc ghi nội dung | Một tệp đọc được không nhất thiết sửa được |
| Thư mục | Đọc danh sách, ghi mục thư mục, tìm kiếm qua thành phần đường dẫn | Tạo hoặc thay thế một tệp còn phụ thuộc quyền của thư mục chứa |

Đối với vùng hồ sơ riêng, `0700` thường thể hiện ý định chỉ chủ sở hữu được đọc, ghi và tìm kiếm trong thư mục; `0600` thường thể hiện ý định chỉ chủ sở hữu được đọc và ghi tệp. Đây là mô hình cơ bản, không mô tả đầy đủ mọi ACL hay chính sách bổ sung. Các hằng quyền được mô tả trong [Python 3.13: stat](https://docs.python.org/3.13/library/stat.html).

Chính sách tạo mới không được hiểu là chính sách sửa lại toàn bộ cây đã tồn tại. Nếu ứng dụng gặp một vùng lưu trữ không đáp ứng yêu cầu riêng tư, lựa chọn an toàn là dừng thao tác nhạy cảm và báo cấu hình không phù hợp. Không tự mở rộng quyền của hồ sơ, thư mục dùng chung hay dữ liệu của tài khoản khác.

### Chi tiết phụ thuộc phiên bản và hệ điều hành

Với API tạo thư mục, `umask` có thể loại bớt bit quyền trên POSIX. `Path.mkdir(parents=True, mode=...)` không áp cùng `mode` đó cho mọi thư mục cha mới; thư mục đã tồn tại cũng không được sửa quyền chỉ vì đặt `exist_ok=True`. Xem [Python 3.13: Path.mkdir](https://docs.python.org/3.13/library/pathlib.html#pathlib.Path.mkdir).

Không dạy rằng Windows luôn xử lý `mode` như POSIX. Tài liệu Python 3.13 ghi nhận trường hợp đặc biệt `os.mkdir(..., mode=0o700)` áp kiểm soát truy cập cho người dùng hiện tại và administrators trên Windows; các giá trị khác bị bỏ qua. Điều này không có nghĩa mọi API hay mọi bản Python cũ có cùng hành vi, hoặc administrators bị loại khỏi quyền truy cập. [Python 3.13: os.mkdir](https://docs.python.org/3.13/library/os.html#os.mkdir).

Trên Windows, DACL là cơ chế xác định quyền được cho phép hoặc bị từ chối với đối tượng. Sở hữu một tên đường dẫn trong AppData không phải bằng chứng rằng mọi thao tác luôn được cấp quyền. Không thay kiểm soát truy cập bằng mẹo đổi tên thư mục hay bằng một giá trị mode suy diễn. [Microsoft: Access control lists](https://learn.microsoft.com/en-us/windows/win32/secauthz/access-control-lists).

Bài này không thực hiện thao tác thay quyền. Các ca từ chối ở dưới do mô hình fixture phát sinh, không phải bằng cách làm thay đổi quyền thật của máy.

### Xử lý kết quả thao tác thay vì tin một lần kiểm tra trước

Một phép kiểm tra ghi được có thể đúng ở thời điểm kiểm tra nhưng không còn đúng khi ghi. Không dùng `os.access()` như một bảo đảm cho thao tác sau đó. Adapter lưu trữ phải bắt lỗi tại chính thao tác tạo hoặc ghi. Đây là khuyến cáo trong [Python 3.13: os.access](https://docs.python.org/3.13/library/os.html#os.access).

`PermissionError` là lớp con của `OSError`, biểu thị thao tác không có đủ quyền. Không đánh đồng nó với mọi lỗi I/O. Lỗi hết dung lượng và lỗi đích không phải thư mục cần chẩn đoán khác. Bắt lớp cụ thể trước lớp tổng quát. [Python 3.13: nhóm ngoại lệ hệ điều hành](https://docs.python.org/3.13/library/exceptions.html#os-exceptions).

## Hợp đồng đọc cấu hình và ghi dữ liệu

Sơ đồ sau mô tả nhánh lưu của fixture; mọi nút đều là xử lý trong bộ nhớ, không phải thao tác kiểm tra quyền trên máy thật.

```mermaid
flowchart TD
    R["Yêu cầu lưu cấu hình"] --> V{"Schema và giá trị hợp lệ?"}
    V -->|Không| C["Báo cấu hình không hợp lệ"]
    V -->|Có| A["Gọi adapter fixture với actor và đích cố định"]
    A --> P{"Chủ sở hữu và quyền ghi cho phép?"}
    P -->|Không| D["Báo chưa lưu vì quyền và giữ snapshot"]
    P -->|Có| I{"Có lỗi I/O mô phỏng?"}
    I -->|Có| E["Báo lỗi lưu trữ và giữ nội dung tệp"]
    I -->|Không| W["Thay nội dung trong từ điển"]
    W --> S["Trả mã 0 và thông báo đã lưu"]
```

Trước khi viết mã, đặt ra hành vi mà người dùng quan sát được:

| Tình huống | Hành vi của GhiChu |
|---|---|
| Chưa có tệp cấu hình tùy chọn | Dùng mặc định trong bộ nhớ; không tự ghi tệp |
| Cấu hình có mặt nhưng không được phép đọc | Báo không đọc được cấu hình; không coi như tệp không tồn tại |
| TOML sai cú pháp hoặc giá trị sai schema | Báo cấu hình không hợp lệ; giữ nguyên tệp |
| Người dùng yêu cầu lưu nhưng bị từ chối | Báo chưa lưu, trả mã lỗi; nội dung cũ không bị thay |
| Không ghi được dữ liệu nghiệp vụ bắt buộc | Thao tác thất bại; không báo thành công giả |
| Không cập nhật được cache tùy chọn | Có thể tiếp tục không dùng cache, kèm cảnh báo phù hợp |
| Vị trí được người dùng chỉ định rõ không dùng được | Báo lỗi vị trí đó; không lén lưu vào nơi khác |

Một quy tắc ưu tiên có thể chọn là: **mặc định tích hợp → tệp cá nhân → biến môi trường của ứng dụng → tham số dòng lệnh**. Đây là hợp đồng thiết kế của ví dụ, không phải thứ tự bắt buộc của Python hoặc XDG. Khi nhiều nguồn cùng đặt một lựa chọn, nguồn bên phải thắng.

Phải tách **giá trị hiệu lực** với **giá trị được lưu**. Một tham số CLI chỉ có hiệu lực cho phiên hiện tại không nên tự ghi đè lựa chọn trong tệp. Một biến môi trường có bí mật cũng không được chép vào bản cấu hình xuất ra chỉ vì nó tham gia tạo cấu hình hiệu lực.

Nếu ứng dụng hỗ trợ một tệp cấu hình chỉ định rõ, việc tệp đó bị thiếu nên là lỗi lựa chọn, khác với việc chưa có tệp cá nhân tùy chọn. Các thông báo cần nói rõ đang dùng nguồn nào, nhưng không in toàn bộ nội dung cấu hình vào nhật ký.

## Sản phẩm mẫu: vòng đời cấu hình GhiChu trong fixture offline

**Kịch bản đầu-cuối:** tài khoản tổng hợp `a` mở GhiChu lần đầu, nhận ngôn ngữ mặc định `vi`, chủ động lưu `en` rồi đọc lại. Dữ liệu ghi chú của `a` và cấu hình của `b` đã có trong fixture phải giữ nguyên. Đầu vào là bốn vùng do `make_store()` cấp; đầu ra là nội dung cấu hình schema 1, mã CLI và bản tổng hợp kết quả bên dưới. Nhánh ngoại lệ độc lập dùng cùng hợp đồng nhưng đặt vùng cấu hình của `a` không cho ghi, vì vậy kết quả đúng là chưa lưu.

Ta mô hình hóa hai tài khoản **a** và **b** do bài học sở hữu. Các tên `fixture-owned/...` chỉ là khóa trong từ điển, không là đường dẫn cần tạo. Toàn bộ fixture nằm trong bộ nhớ, không có liên kết tới hệ thống tệp thật.

`PurePosixPath` được chọn để biểu diễn tên nhất quán, kể cả khi người đọc dùng Windows. Các lớp pure chỉ thực hiện tính toán đường dẫn, không có thao tác truy cập hệ điều hành. [Python 3.13: Pure paths](https://docs.python.org/3.13/library/pathlib.html#pure-paths).

### Kho lưu trữ giả có lỗi từ chối bình thường

```python
from dataclasses import dataclass, field
from pathlib import PurePosixPath
import errno
import tomllib


@dataclass(frozen=True)
class DirectoryRule:
    owner: str
    readable: bool = True
    writable: bool = True


@dataclass
class MemoryStore:
    directories: dict[PurePosixPath, DirectoryRule]
    files: dict[PurePosixPath, str] = field(default_factory=dict)
    next_write_errno: int | None = None

    def _rule(self, parent: PurePosixPath) -> DirectoryRule:
        try:
            return self.directories[parent]
        except KeyError:
            raise FileNotFoundError(
                errno.ENOENT, "Thư mục fixture chưa được cấp", str(parent)
            ) from None

    def read_text(self, path: PurePosixPath, *, actor: str) -> str:
        rule = self._rule(path.parent)
        if actor != rule.owner or not rule.readable:
            raise PermissionError(
                errno.EACCES, "Fixture từ chối đọc", str(path)
            )
        try:
            return self.files[path]
        except KeyError:
            raise FileNotFoundError(
                errno.ENOENT, "Chưa có tệp fixture", str(path)
            ) from None

    def replace_text(
        self, path: PurePosixPath, text: str, *, actor: str
    ) -> None:
        rule = self._rule(path.parent)
        if actor != rule.owner or not rule.writable:
            raise PermissionError(
                errno.EACCES, "Fixture từ chối ghi", str(path)
            )
        if self.next_write_errno is not None:
            code = self.next_write_errno
            self.next_write_errno = None
            raise OSError(code, "Lỗi I/O fixture", str(path))
        self.files[path] = text


ROOT = PurePosixPath("fixture-owned")
A_CONFIG = ROOT / "account-a" / "config"
A_DATA = ROOT / "account-a" / "data"
B_CONFIG = ROOT / "account-b" / "config"
B_DATA = ROOT / "account-b" / "data"


def make_store(*, a_config_writable: bool = True) -> MemoryStore:
    return MemoryStore(directories={
        A_CONFIG: DirectoryRule("a", writable=a_config_writable),
        A_DATA: DirectoryRule("a"),
        B_CONFIG: DirectoryRule("b"),
        B_DATA: DirectoryRule("b"),
    })
```

`replace_text()` chỉ đổi từ điển sau khi các điều kiện của mô hình đã đạt. Nếu bị từ chối, giá trị cũ còn nguyên. Đây là **hợp đồng mô phỏng**, không phải mô phỏng đầy đủ kernel, POSIX, DACL, khóa tệp hoặc độ bền khi mất điện.

Không thêm cơ chế tự thay chủ sở hữu, nới quyền, thử đích khác hoặc lặp lại bằng tài khoản có đặc quyền. Khi `actor="b"` ghi vào vùng của `a`, `PermissionError` chính là kết quả đúng. Một kiểm thử thành công là kiểm thử thấy ứng dụng tôn trọng kết quả từ chối đó.

### Đọc, kiểm tra và lưu cấu hình có giới hạn

Tệp cấu hình của ví dụ chỉ có hai khóa: `schema_version` và `language`. Giới hạn nhỏ này giúp tập trung vào hành vi lưu, không trộn một bộ máy cấu hình tổng quát vào bài học.

```python
@dataclass(frozen=True)
class Settings:
    language: str = "vi"


class ConfigError(Exception):
    pass


class SaveError(Exception):
    pass


def decode_settings(text: str) -> Settings:
    if len(text) > 16_384:
        raise ConfigError("Cấu hình vượt giới hạn của ví dụ")
    try:
        values = tomllib.loads(text)
    except tomllib.TOMLDecodeError as exc:
        raise ConfigError("Cấu hình không phải TOML hợp lệ") from exc
    if set(values) != {"schema_version", "language"}:
        raise ConfigError("Cấu hình thiếu khóa hoặc có khóa không hỗ trợ")
    if type(values["schema_version"]) is not int:
        raise ConfigError("schema_version phải là số nguyên")
    if values["schema_version"] != 1:
        raise ConfigError("Phiên bản schema cấu hình chưa được hỗ trợ")
    language = values["language"]
    if not isinstance(language, str) or language not in ("vi", "en"):
        raise ConfigError("language chỉ nhận vi hoặc en")
    return Settings(language=language)


def load_optional_settings(
    store: MemoryStore, path: PurePosixPath, *, actor: str
) -> Settings:
    try:
        text = store.read_text(path, actor=actor)
    except FileNotFoundError as exc:
        if exc.filename != str(path):
            raise ConfigError("Vùng cấu hình fixture chưa được cấp") from exc
        return Settings()
    except PermissionError as exc:
        raise ConfigError("Không được phép đọc cấu hình cá nhân") from exc
    except OSError as exc:
        raise ConfigError("Không đọc được cấu hình do lỗi I/O") from exc
    return decode_settings(text)


def save_settings(
    store: MemoryStore,
    path: PurePosixPath,
    settings: Settings,
    *,
    actor: str,
) -> None:
    # Bộ mã hóa này chỉ dành cho hai giá trị ngôn ngữ cố định.
    if settings.language not in ("vi", "en"):
        raise ConfigError("language chỉ nhận vi hoặc en")
    text = f'schema_version = 1\nlanguage = "{settings.language}"\n'
    try:
        store.replace_text(path, text, actor=actor)
    except PermissionError as exc:
        raise SaveError(
            "Chưa lưu: vùng cấu hình không cho tài khoản này ghi. "
            "Giữ nguyên dữ liệu cũ; dùng vùng hồ sơ đã được cấp quyền."
        ) from exc
    except OSError as exc:
        raise SaveError(
            "Chưa lưu do lỗi lưu trữ; giữ nguyên dữ liệu cũ trong fixture."
        ) from exc


def cli_save(
    store: MemoryStore,
    path: PurePosixPath,
    settings: Settings,
    *,
    actor: str,
) -> tuple[int, str]:
    try:
        save_settings(store, path, settings, actor=actor)
    except (ConfigError, SaveError) as exc:
        return 1, str(exc)
    return 0, "Đã lưu cấu hình"
```

`tomllib` có từ Python 3.11, hỗ trợ đọc chứ không hỗ trợ ghi TOML. `loads()` phân tích chuỗi và phát `TOMLDecodeError` nếu cú pháp không hợp lệ. Bộ mã hóa rất hẹp bên trên không phải một TOML writer tổng quát; khi schema mở rộng cần chọn công cụ ghi phù hợp. Giới hạn đầu vào cũng là một phần của hợp đồng parser. [Python 3.13: tomllib](https://docs.python.org/3.13/library/tomllib.html).

Ví dụ dùng `type(... ) is int` cho schema vì một giá trị boolean không được coi là số phiên bản hợp lệ. Trong mã ứng dụng thật, nên kiểm tra schema trước khi tác động đến cơ sở dữ liệu hoặc bắt đầu một tác vụ nền.

`FileNotFoundError` trong adapter giả có hai nguồn khác nhau: chưa có tệp tùy chọn và chưa được cấp thư mục. Chỉ nguồn thứ nhất dẫn về mặc định. Cách phân biệt bằng `filename` là hợp đồng riêng của fixture này, không phải một quy tắc tổng quát cho mọi hệ thống tệp. Adapter thật cần phân loại lỗi theo thiết kế của nó, không sao chép nguyên phép suy luận này.

### Sản phẩm đầu-cuối và phân tích thiết kế

Ghép các định nghĩa từ `DirectoryRule` đến `cli_save` ở trên với hàm sau sẽ có một ví dụ hoàn chỉnh chỉ phụ thuộc thư viện chuẩn Python 3.13. Không ghép hoặc gọi `locate_paths()`, không thêm lời gọi thực thi: sản phẩm được đọc và suy luận hoàn toàn trong fixture.

```python
def scenario_profile_lifecycle() -> dict[str, object]:
    store = make_store()
    path = A_CONFIG / "settings.toml"
    a_note = A_DATA / "note.txt"
    b_config = B_CONFIG / "settings.toml"
    store.files[a_note] = "Ghi chú tổng hợp của a"
    store.files[b_config] = 'schema_version = 1\nlanguage = "vi"\n'
    before = store.files.copy()

    initial = load_optional_settings(store, path, actor="a")
    assert initial == Settings("vi")
    assert store.files == before

    code, message = cli_save(store, path, Settings("en"), actor="a")
    current = load_optional_settings(store, path, actor="a")
    assert code == 0
    assert current == Settings("en")
    assert store.files[a_note] == before[a_note]
    assert store.files[b_config] == before[b_config]
    assert set(store.files) == set(before) | {path}
    return {
        "initial_language": initial.language,
        "exit_code": code,
        "message": message,
        "current_language": current.language,
        "config_text": store.files[path],
        "other_files_unchanged": True,
    }
```

Đầu ra suy luận của `scenario_profile_lifecycle()`:

| Trường | Giá trị cần có |
|---|---|
| `initial_language` | `vi` |
| `exit_code` | `0` |
| `message` | `Đã lưu cấu hình` |
| `current_language` | `en` |
| `config_text` | Hai dòng `schema_version = 1` và `language = "en"`, có ký tự xuống dòng sau mỗi dòng |
| `other_files_unchanged` | `True`; chỉ có thêm khóa cấu hình của `a` |

Ba quyết định thiết kế cần đối chiếu:

1. **Đọc không kèm ghi:** snapshot trước và sau lần đọc đầu bằng nhau, nên xem cấu hình không đòi quyền ghi và không tự lưu mặc định.
2. **Đích và danh tính được truyền rõ:** `cli_save` nhận một khóa đích và `actor="a"`, không tìm thêm nơi ghi khi thất bại; dữ liệu nghiệp vụ và cấu hình của `b` không tham gia lần lưu này.
3. **Thành công gắn với kết quả adapter:** chỉ trả mã 0 sau `replace_text` hoàn tất; đọc lại xác nhận giá trị được lưu thay vì chỉ tin lựa chọn trong bộ nhớ.

**Nhánh biên:** `case_denied_write()` bên dưới khởi tạo fixture riêng với `a_config_writable=False` và cấu hình cũ là `vi`. Khi yêu cầu lưu `en`, mã phải là 1, thông báo bắt đầu bằng `Chưa lưu:`, và toàn bộ `store.files` bằng snapshot trước đó. Đây là từ chối đúng chính sách; không đổi actor, quyền hay đích để biến nó thành thành công. Các đoạn mã là đặc tả chưa chạy, không phải bằng chứng kiểm thử quyền hệ điều hành.

## Các ca tự đối chiếu không cần chạm máy thật

Các đoạn sau nối tiếp định nghĩa ở trên và chỉ mô tả các ca trong bộ nhớ. Không có lời gọi chạy bộ kiểm thử trong bài.

### Trường hợp 1: lần đầu dùng ứng dụng

```python
def case_first_use():
    store = make_store()
    path = A_CONFIG / "settings.toml"
    settings = load_optional_settings(store, path, actor="a")
    assert settings == Settings(language="vi")
    assert store.files == {}
```

Điểm cần quan sát: đọc mặc định không tạo tệp. Lệnh chỉ xem thông tin hoặc hiển thị trợ giúp không nên bắt người dùng phải có quyền ghi cấu hình.

### Trường hợp 2: lưu hợp lệ và đọc lại

```python
def case_save_owned_profile():
    store = make_store()
    path = A_CONFIG / "settings.toml"
    code, message = cli_save(store, path, Settings("en"), actor="a")
    assert code == 0
    assert message == "Đã lưu cấu hình"
    assert load_optional_settings(store, path, actor="a") == Settings("en")
    assert B_CONFIG / "settings.toml" not in store.files
```

Thành công cần bao gồm đúng nội dung và đúng phạm vi. Một thao tác lưu cấu hình của `a` không được làm thay đổi vùng của `b`.

### Trường hợp 3: quyền ghi bị từ chối đúng chính sách

```python
def case_denied_write():
    store = make_store(a_config_writable=False)
    path = A_CONFIG / "settings.toml"
    old = 'schema_version = 1\nlanguage = "vi"\n'
    store.files[path] = old
    before = store.files.copy()

    code, message = cli_save(store, path, Settings("en"), actor="a")

    assert code == 1
    assert message.startswith("Chưa lưu:")
    assert store.files == before
    assert store.files[path] == old
```

Ở đây tài khoản vẫn đọc được nhưng không ghi được. Không có mâu thuẫn: đọc cấu hình và thay đổi cấu hình là hai quyền khác nhau. Kết quả đạt yêu cầu là **báo chưa lưu**, giữ nguyên toàn bộ snapshot, và không thực hiện một đường ghi thay thế.

### Trường hợp 4: không nhầm quyền của hai tài khoản

```python
def case_other_account_denied():
    store = make_store()
    path = A_CONFIG / "settings.toml"
    before = store.files.copy()
    code, _ = cli_save(store, path, Settings("en"), actor="b")
    assert code == 1
    assert store.files == before
```

Đây là kiểm thử cách ly của mô hình dữ liệu tổng hợp, không là hướng dẫn thử truy cập hồ sơ người khác. Không có thử nghiệm trên tài khoản hoặc đường dẫn thật.

### Ma trận mở rộng để đọc và suy luận

Mỗi hàng là một ca độc lập, bắt đầu bằng `make_store()` mới; không cộng dồn trạng thái hoặc lỗi giữa các hàng.

| Đầu vào fixture | Thao tác | Kết quả cần có | Điều không được xảy ra |
|---|---|---|---|
| Chưa có `settings.toml` | Đọc cấu hình tùy chọn | Trả `Settings("vi")` | Tự ghi tệp mặc định |
| Thư mục đọc được, ghi bị chặn | Lưu `en` | Mã 1, báo chưa lưu, snapshot không đổi | Báo thành công hoặc chọn đích khác |
| Chủ sở hữu `a`, actor `b` | Lưu cấu hình của `a` | Mã 1, snapshot không đổi | Thử đổi actor hoặc đổi quyền |
| `readable=False` cho vùng cấu hình | Đọc cấu hình | `ConfigError` về quyền đọc | Dùng mặc định như chưa có tệp |
| Nội dung `schema_version =` | Đọc cấu hình | `ConfigError` về TOML | Ghi mặc định đè tệp hỏng |
| Schema là `2`, ngôn ngữ là `vi` | Đọc cấu hình | `ConfigError` về schema | Tự suy cách chuyển đổi chưa hỗ trợ |
| Schema là `true` | Đọc cấu hình | `ConfigError` về kiểu dữ liệu | Chấp nhận như số nguyên `1` |
| `next_write_errno = errno.ENOSPC` | Lưu cấu hình | Mã 1, lỗi lưu trữ, dữ liệu cũ còn nguyên | Nói mọi lỗi đều là thiếu quyền |
| Không cấp `A_CONFIG` trong từ điển thư mục | Đọc cấu hình | `ConfigError` về vùng chưa được cấp | Coi thiếu vùng lưu trữ là chưa có lựa chọn |

Các ca trên kiểm tra logic phản hồi và bảo toàn dữ liệu. Chúng **không chứng minh** quyền thực tế của một gói cài đặt trên từng hệ điều hành. Không được ghi trong tài liệu phát hành rằng đã kiểm thử Windows ACL hoặc POSIX thực chỉ dựa trên mô hình này.

## Từ hợp đồng fixture đến adapter thật

Trong sản phẩm, phần lưu trữ thật cần thực hiện cùng ý định nghiệp vụ nhưng còn nhiều trách nhiệm mà từ điển không có:

1. **Khởi tạo có chủ đích.** Chỉ tạo vùng con thuộc ứng dụng khi cần lưu; bảo đảm nơi đó được cấp cho đúng danh tính chạy. Không phát sinh ghi chỉ vì import mô-đun.
2. **Không phá dữ liệu đang có.** Với cấu hình, thiết kế thao tác ghi sao cho lỗi trước lúc hoàn tất không để tệp cũ thành tệp rỗng. Nếu dùng quy trình ghi tạm rồi thay thế, mọi giai đoạn đều cần xử lý lỗi; một lần thay thế không tự bảo đảm độ bền trước mất điện hoặc phối hợp nhiều tiến trình.
3. **Phân biệt lưu tệp và giao dịch dữ liệu.** Với SQLite, giao dịch, khóa và vòng đời kết nối là trách nhiệm riêng. Không dùng hàm ghi chuỗi của fixture thay cho API cơ sở dữ liệu. Thư mục dữ liệu còn phải đáp ứng nhu cầu tạo tệp phụ của chế độ lưu trữ đã chọn.
4. **Không tự sửa quyền ngoài phạm vi.** Nếu vùng đã được cấp nhưng không ghi được, giữ trạng thái và trả lỗi có ích. Nếu muốn đổi vị trí lưu, đó là lựa chọn rõ ràng của người dùng hoặc cấu hình triển khai, không phải fallback bí mật sau một lần bị từ chối.
5. **Quan sát được kết quả.** Giao diện chỉ nói “đã lưu” sau khi thao tác lưu thực sự thành công. Nhật ký nội bộ có thể ghi tên thao tác, nhóm lỗi và mã lỗi phù hợp; không ghi nội dung ghi chú hoặc cấu hình nhạy cảm.

Bài này dừng ở hợp đồng và mô hình offline. Không triển khai hay thực thi adapter hệ thống tệp, không tạo lỗi bằng cách thay quyền tệp thật, và không thử giới hạn quyền trên máy chủ.

## CLI, web server và tác vụ nền dùng danh tính nào?

Với CLI cá nhân, hồ sơ thường gắn với tài khoản đang chạy chương trình. Với dịch vụ WSGI hoặc ASGI, “user” của thư viện chọn thư mục là **tài khoản tiến trình dịch vụ**, không phải người dùng vừa đăng nhập trên trình duyệt.

Ví dụ thiết kế: một dịch vụ ghi chú nhiều người dùng lưu dữ liệu nghiệp vụ trong cơ sở dữ liệu của dịch vụ với cơ chế phân quyền ứng dụng. Không tạo quan hệ “một người dùng web bằng một thư mục home của hệ điều hành”. `platformdirs` không là giải pháp cách ly tenant và không thay kiểm tra quyền ở API.

Worker nền xử lý cùng một kho dữ liệu cũng phải nhận cùng cấu hình đích. Nếu web server và worker tự suy vị trí từ hai tài khoản môi trường khác nhau, có thể xuất hiện hai kho độc lập dù cả hai tiến trình đều báo chạy tốt. Tốt hơn là chủ triển khai cấp vị trí lưu và quyền cho từng vai trò, rồi truyền cấu hình đó nhất quán.

Với bản triển khai có lớp mã chỉ đọc và vùng dữ liệu gắn riêng, cần mô tả rõ:

- Phần nào thuộc bản phát hành và được thay khi cập nhật.
- Phần nào là dữ liệu bền vững, ai sở hữu và ai sao lưu.
- Lỗi nào làm dịch vụ không sẵn sàng và lỗi nào chỉ làm giảm tính năng cache.
- Nơi lưu có tồn tại qua lần khởi động hoặc triển khai kế tiếp hay không.

Đây là các quyết định vận hành; không giải quyết chúng bằng cách tăng đặc quyền của toàn bộ ứng dụng.

## Nâng cấp, di chuyển và thông báo lỗi

Đường dẫn ổn định chỉ là một nửa của việc giữ dữ liệu. Định dạng dữ liệu cũng cần vòng đời rõ ràng.

**Đối với cấu hình:** giữ phiên bản schema riêng. Khi gặp schema mới hơn khả năng đọc, báo chưa hỗ trợ thay vì ghi lại theo schema cũ. Một lệnh chỉ đọc không nên tự chuyển đổi rồi lưu cấu hình.

**Đối với dữ liệu:** có bản sao khôi phục phù hợp trước chuyển đổi có rủi ro; xác nhận nguồn và đích thuộc phạm vi được cho phép; chỉ báo hoàn tất sau khi kiểm tra dữ liệu đích. Trong phạm vi bài học, chỉ suy luận trên các snapshot fixture, không thực hiện di chuyển thật.

**Đối với cache:** có thể tách phiên bản định dạng cache hoặc dựng lại khi định dạng đổi. Không xóa cấu hình và dữ liệu nghiệp vụ cùng cache chỉ vì chúng có chung một gốc ở một nền tảng.

**Đối với chế độ portable:** nếu sản phẩm hỗ trợ, hãy công bố đây là chế độ lựa chọn rõ ràng, với đích lưu và giới hạn riêng. Không tự suy “portable” từ vị trí executable rồi chuyển dữ liệu cá nhân vào cạnh bản cài.

Thông báo từ chối tốt nên trả lời được ba câu:

```text
Chưa lưu cấu hình.
Vùng cấu hình không cho tài khoản hiện tại ghi.
Dữ liệu cũ được giữ nguyên; dùng vùng hồ sơ đã được cấp quyền.
```

Phần “dữ liệu cũ được giữ nguyên” chỉ được dùng khi hợp đồng lưu bảo đảm được điều đó, như `MemoryStore` trong bài. Nếu adapter thật không xác định được trạng thái sau lỗi, phải nói chưa xác định, không hứa quá mức.

Trên CLI, trả mã khác 0 để script gọi biết thao tác thất bại. Trên giao diện đồ họa, giữ lựa chọn chưa lưu ở trạng thái chưa lưu, không đổi nhãn sang “đã đồng bộ”. Với API web, phân biệt lỗi vùng lưu trữ của máy chủ với việc người dùng không có quyền đối với bản ghi; không tự động chuyển mọi `PermissionError` của hệ điều hành thành lỗi phân quyền nghiệp vụ cho phía khách.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Lưu `settings.toml` cạnh executable hoặc theo thư mục hiện tại | Trộn bản cài với hồ sơ; đổi nơi chạy hoặc nâng cấp có thể làm mất dấu dữ liệu | Chọn gốc cấu hình/dữ liệu theo nền tảng một lần và truyền vào adapter; cấu hình theo dự án phải là lựa chọn riêng |
| Xem cấu hình cũng tạo tệp mặc định | Gộp thao tác đọc và ghi; lệnh chỉ đọc thất bại không cần thiết khi hồ sơ chỉ đọc | Thiếu tệp tùy chọn thì trả `Settings()` trong bộ nhớ; chỉ ghi khi người dùng yêu cầu lưu |
| Bắt mọi `OSError` rồi thông báo “thiếu quyền” | `ENOSPC` không phải `EACCES`; người dùng nhận sai chẩn đoán | Bắt `PermissionError` trước, sau đó phân loại lỗi lưu trữ khác; ca `ENOSPC` phải trả mã 1 với thông báo lỗi lưu trữ |
| Gặp cấu hình không đọc được hoặc TOML hỏng thì ghi mặc định đè lên | Đánh đồng thiếu tệp với lỗi đọc/schema; làm mất lựa chọn cũ | Chỉ dùng mặc định cho tệp tùy chọn thực sự chưa có; lỗi quyền, parser hoặc schema phải thành `ConfigError` và giữ nguyên tệp |
| Đã kiểm tra `os.access()` nên luôn báo “đã lưu” | Quyền có thể thay đổi sau kiểm tra; kết quả hiển thị không phản ánh thao tác | Bắt lỗi tại thao tác ghi; chỉ báo thành công sau khi adapter hoàn tất, giữ nhãn chưa lưu khi thất bại |
| Bị từ chối thì tự lưu ở đích khác hoặc chạy lại với quyền cao hơn | Phá hợp đồng vị trí và cách ly; tạo bản dữ liệu ngoài ý muốn | Dừng thao tác, trả lỗi rõ ràng và giữ đích đã chọn; thay vị trí chỉ theo lựa chọn hoặc cấu hình được cấp rõ ràng |
| Dùng `platformdirs` như cơ chế phân quyền người dùng web | Thư viện chọn vị trí theo tài khoản tiến trình, không theo tenant; dễ trộn dữ liệu | Quản lý quyền bản ghi ở tầng ứng dụng và cấp đích kho dữ liệu nhất quán cho web/worker; không tự tìm hồ sơ hệ điều hành khác |

## Bài thực hành

### Đề bài

Không thực thi mã hoặc tác động hệ thống tệp. Dùng các fixture trong bộ nhớ để giải thích bằng bảng hoặc mã kiểm thử chưa chạy. Mỗi bài là một tình huống độc lập, bắt đầu lại từ dữ kiện riêng; thứ tự đi từ đọc cấu hình đến thiết kế triển khai.

1. **Đọc trong vùng chỉ đọc.** Một lệnh xem cấu hình chạy khi vùng cấu hình đọc được nhưng không ghi được. Lệnh đó có cần thất bại không? So sánh với lệnh yêu cầu đổi ngôn ngữ.  
   **Đầu vào:** `make_store(a_config_writable=False)`, tệp của `a` chứa schema 1 và `language="vi"`; cùng actor `a`, lần lượt xét lệnh xem và yêu cầu lưu `en`.  
   **Đầu ra:** bảng hai hàng ghi giá trị đọc hoặc mã CLI, nội dung tệp sau thao tác và có được tự tạo tệp khác hay không.

2. **Hai nhóm cùng gốc nhưng không cùng vòng đời.** Với phiên bản thư viện nêu trong bài, giải thích vì sao cấu hình và dữ liệu có thể cùng gốc trên macOS nhưng vẫn cần phân biệt về trách nhiệm.  
   **Đầu vào:** bảng quy ước `platformdirs` 4.3.6 trong bài; ba hiện vật tổng hợp là `settings.toml`, `database/notes.sqlite3` và chỉ mục tìm kiếm tái tạo được.  
   **Đầu ra:** bảng phân loại, vị trí tương đối trong nhóm thích hợp và quyết định giữ/xóa cho từng hiện vật khi chỉ dọn cache. Chỉ dùng ký hiệu tài liệu, không xác định đường dẫn máy thật.

3. **Phân loại lỗi lưu trữ.** Dùng một snapshot có tệp `settings.toml` hợp lệ, rồi mô tả một ca `ENOSPC`. Những giá trị nào phải giữ nguyên? Thông báo nào khác ca `EACCES`?  
   **Đầu vào:** fixture mới của `a` ghi được, cấu hình schema 1 với `language="vi"`, `next_write_errno=errno.ENOSPC`; yêu cầu lưu `en`. Đối chiếu một fixture độc lập có `a_config_writable=False`.  
   **Đầu ra:** hai hàng kết quả gồm mã CLI, nhóm thông báo, `store.files` sau thao tác và trạng thái `next_write_errno`; giải thích vì sao không thể coi mọi trạng thái của adapter đều bất biến.

4. **Mở rộng schema có kiểm soát.** Thêm một lựa chọn giao diện `compact_view` nhưng không đổi nơi lưu dữ liệu ghi chú. Bạn cần sửa schema và bộ mã hóa ở đâu? Vì sao không đổi tên gốc hồ sơ theo số bản vá?  
   **Đầu vào:** cấu hình schema 1 hiện có chỉ chứa `language="vi"`; yêu cầu mới chọn schema 2, thêm `compact_view` kiểu boolean, giá trị mặc định là `false`. Việc đọc tệp cũ chỉ chuyển sang mô hình trong bộ nhớ.  
   **Đầu ra:** hợp đồng bốn ca: đọc schema 1, đọc schema 2 hợp lệ, gặp `compact_view="yes"`, và lưu theo schema 2. Nêu thành phần cần sửa và dữ liệu/vị trí không được thay đổi ngoài yêu cầu.

5. **Nhất quán đích cho web và worker.** Một người dùng web không thấy ghi chú sau khi nhóm vận hành đổi tài khoản chạy worker. Những thông tin cấu hình nào cần so sánh về mặt thiết kế, mà không thử truy cập hồ sơ tài khoản khác?  
   **Đầu vào tổng hợp:** web dùng danh tính `svc-web`, kho được cấp `service-store-main`; cấu hình cũ của worker dùng `svc-worker-old` và cùng kho. Sau thay đổi, worker là `svc-worker-new`, bỏ trống đích kho và tự suy theo hồ sơ tiến trình. Đây chỉ là nhãn cấu hình, không phải tài khoản hoặc đích thật.  
   **Đầu ra:** bảng cấu hình mong đợi cho hai vai trò, giả thuyết cần xác nhận bằng cấu hình triển khai, và hai điều kiện nghiệm thu trên fixture; không kết luận dữ liệu bị xóa khi chưa có bằng chứng.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. Xem cấu hình chỉ cần quyền đọc. Thao tác thay đổi cần ghi và phải báo chưa lưu nếu bị từ chối; không buộc thao tác đọc tạo hoặc sửa tệp. Với đầu vào đã cho, lệnh xem trả `Settings("vi")`, tệp không đổi; lệnh lưu trả mã 1 và thông báo bắt đầu `Chưa lưu:`, tệp vẫn là `vi`. Cả hai không được tạo tệp ở đích khác vì quyền đọc không phải quyền ghi và hợp đồng không có fallback ngầm.

2. `platformdirs` 4.3.6 chọn cùng cơ sở Application Support cho hai nhóm. Tên tệp và thư mục con giúp tránh đè lẫn, nhưng chính sách sao lưu, sửa đổi và dọn dẹp vẫn cần riêng. `settings.toml` là cấu hình tại gốc cấu hình; `database/notes.sqlite3` là dữ liệu bền vững dưới gốc dữ liệu; chỉ mục thuộc gốc cache, có thể đặt tên `search.index`. Dọn cache chỉ bỏ chỉ mục, giữ hai hiện vật còn lại, vì chỉ chỉ mục có thể tái tạo từ ghi chú.

3. Snapshot nội dung phải không đổi trong mô hình này. `ENOSPC` là vấn đề lưu trữ, không chứng minh tài khoản thiếu quyền; thông báo nên giữ phân loại đó. Cụ thể, cả hai ca trả mã 1 và giữ nguyên `store.files`; ca `ENOSPC` dùng thông báo `Chưa lưu do lỗi lưu trữ; giữ nguyên dữ liệu cũ trong fixture.`, còn ca từ chối quyền bắt đầu `Chưa lưu: vùng cấu hình không cho tài khoản này ghi.`. Trong ca `ENOSPC`, `next_write_errno` được tiêu thụ và về `None`; trong ca từ chối độc lập nó vốn là `None`. Bất biến là nội dung tệp, không phải toàn bộ trạng thái nội bộ của bộ gây lỗi một lần.

4. Cập nhật schema, bộ đọc, kiểm tra kiểu và bộ ghi; xác định khả năng đọc cấu hình cũ. Giữ định danh ứng dụng ổn định; phiên bản phát hành không đồng nghĩa phiên bản dữ liệu. Hợp đồng mới: schema 1 được đọc thành `language="vi", compact_view=False` trong bộ nhớ, không ghi lại; schema 2 hợp lệ giữ giá trị boolean đã khai báo; chuỗi `"yes"` bị từ chối bằng lỗi cấu hình và không đổi tệp; khi người dùng chủ động lưu, bộ ghi xuất schema 2 với boolean TOML `true` hoặc `false`. Cần mở rộng `Settings`, `decode_settings`, quy tắc khóa cho từng schema và `save_settings`; độc giả phiên bản cũ vẫn từ chối schema 2. Giữ nguyên gốc hồ sơ và kho ghi chú vì thêm tùy chọn giao diện không phải chuyển dữ liệu.

5. So sánh danh tính tiến trình đã được cấu hình, định danh ứng dụng, vị trí dữ liệu được cấp và cấu hình đích của web/worker. Đây là bước kiểm tra hợp đồng triển khai, không là lý do tăng quyền hoặc tự tìm dữ liệu trong hồ sơ khác. Bảng mong đợi: web `svc-web → service-store-main`; worker `svc-worker-new → service-store-main`, mỗi vai trò chỉ có quyền đã được chủ triển khai cấp cho công việc cần làm. Giả thuyết là worker đang suy sang kho khác do thiếu đích rõ ràng, chưa phải bằng chứng ghi chú đã mất. Nghiệm thu bằng fixture: hai vai trò nhận đúng cùng định danh kho; thao tác ngoài quyền được cấp thất bại rõ ràng và không làm đổi snapshot. Nếu quyền hiện có không đủ thì báo lỗi cấu hình triển khai, không đổi actor hoặc tự mở rộng quyền.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một cơ sở dữ liệu rất nhỏ vẫn không nên được phân loại là cache?
2. Tên đường dẫn được `PlatformDirs` trả về có chứng minh thao tác lưu sẽ thành công không? Vì sao?
3. Vì sao thiếu tệp cấu hình tùy chọn được phép dùng mặc định, nhưng TOML sai cú pháp thì không nên làm như vậy?
4. Nếu biến môi trường hoặc tham số CLI thay ngôn ngữ hiệu lực, ứng dụng có nên tự ghi giá trị đó vào tệp cá nhân không?
5. Việc ví dụ dùng `PurePosixPath` và từ điển chứng minh được điều gì, và không chứng minh được điều gì về hệ điều hành?
6. Vì sao cấu hình `schema_version = true` bị từ chối dù Python coi boolean có quan hệ với kiểu số nguyên?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Kích thước không quyết định vòng đời. Nếu đó là bản ghi duy nhất không thể dựng lại từ nguồn khác thì nó là dữ liệu bền vững, cần giữ và có kế hoạch khôi phục, không thuộc nhóm được phép dọn như cache.
2. Không. Thư viện tính vị trí theo quy ước và môi trường, không cấp quyền hay bảo đảm dung lượng; adapter phải xử lý lỗi ở chính thao tác lưu, không suy thành công từ tên đường dẫn.
3. Thiếu tệp tùy chọn là trạng thái lần đầu đã được hợp đồng cho phép. TOML hỏng là cấu hình hiện hữu nhưng không hợp lệ; báo `ConfigError` và giữ tệp giúp người dùng sửa nguyên nhân thay vì âm thầm mất lựa chọn.
4. Không theo hợp đồng trong bài. Giá trị hiệu lực của phiên và giá trị lưu là hai trách nhiệm riêng; chỉ lưu theo yêu cầu rõ ràng để không biến lựa chọn tạm thời hoặc bí mật từ môi trường thành nội dung tệp.
5. Nó cho phép đối chiếu logic chọn khóa, chủ sở hữu, thông báo lỗi và bảo toàn nội dung trong fixture. Nó không chứng minh ACL, quyền POSIX, độ bền khi mất điện hoặc hoạt động thật của gói cài đặt, vì không có truy cập hệ thống tệp.
6. Phiên bản schema cần một số nguyên đúng kiểu theo hợp đồng; `type(value) is int` loại boolean. Chấp nhận `true` như 1 sẽ để một lỗi kiểu dữ liệu vượt qua bước kiểm tra và làm hợp đồng cấu hình thiếu chặt chẽ.

</details>

## Checklist trước khi xuất bản

- [ ] Bản thiết kế phân biệt cấu hình, dữ liệu bền vững, trạng thái và cache, có quyết định giữ/xóa cụ thể cho từng nhóm.
- [ ] Đích ghi mặc định không lấy từ bản cài, môi trường ảo hoặc thư mục làm việc hiện tại.
- [ ] Quy ước đường dẫn được gắn với nền tảng và mốc phiên bản; giá trị đường dẫn tương đối không bị âm thầm dùng như gốc hồ sơ.
- [ ] Lệnh chỉ đọc dùng mặc định khi thiếu tệp tùy chọn mà không tạo hoặc sửa tệp.
- [ ] Cấu hình sai cú pháp, sai kiểu hoặc schema chưa hỗ trợ được báo lỗi, không bị ghi đè bằng mặc định.
- [ ] Ca lưu hợp lệ trong fixture trả mã 0, đọc lại đúng giá trị và không đổi dữ liệu nghiệp vụ hoặc cấu hình tài khoản còn lại.
- [ ] Ca từ chối ghi trong fixture trả mã khác 0, nói rõ chưa lưu và giữ nguyên snapshot nội dung.
- [ ] Ca `ENOSPC` có thông báo lỗi lưu trữ riêng; không bị gộp thành lỗi quyền và không hứa mọi trạng thái adapter đều bất biến.
- [ ] Không có fallback đổi đích, đổi actor hoặc nới quyền sau khi bị từ chối; giao diện chỉ báo đã lưu khi adapter thành công.
- [ ] Cấu hình triển khai nêu rõ danh tính và kho được cấp cho web/worker; không coi tài khoản tiến trình là người dùng web.
- [ ] Tài liệu phân biệt rõ suy luận trên fixture với kiểm thử nền tảng thực; không công bố đã kiểm chứng ACL/POSIX từ các ca trong bộ nhớ.

## Ghi nhớ khi phân phối ứng dụng

- Chọn vùng cấu hình, dữ liệu và cache theo nền tảng, không theo vị trí bản cài hoặc thư mục hiện tại.
- Đường dẫn hợp lý không phải quyền truy cập; quyền đọc cũng không phải quyền ghi.
- Dữ liệu cá nhân có vòng đời dài hơn bản phát hành. Nâng cấp, gỡ cài và dọn cache phải tôn trọng điều đó.
- Thiếu tệp tùy chọn, tệp hỏng, bị từ chối và hết dung lượng là các tình huống khác nhau.
- Từ chối ghi đúng chính sách là một kết quả bình thường cần xử lý rõ ràng, không phải trở ngại cần vượt qua.
- Fixture offline kiểm tra được logic phản hồi và bảo toàn trạng thái, nhưng không thay chứng cứ kiểm thử hệ điều hành thực.

## Tài liệu tham khảo

- [XDG Base Directory Specification 0.8](https://specifications.freedesktop.org/basedir/0.8/) — Tra phân loại vùng cấu hình, dữ liệu, trạng thái, cache và yêu cầu đường dẫn tuyệt đối trên hệ thống theo XDG.
- [platformdirs 4.3.6: mã nguồn API](https://github.com/tox-dev/platformdirs/blob/4.3.6/src/platformdirs/api.py) — Đối chiếu thuộc tính đường dẫn, `ensure_exists` và tham số định danh của đúng mốc thư viện dùng trong bài.
- [Python 3.13: pathlib](https://docs.python.org/3.13/library/pathlib.html) — Phân biệt pure path với thao tác hệ thống tệp và tra hành vi tạo thư mục, không suy quyền từ phép ghép đường dẫn.
- [Python 3.13: OS exceptions](https://docs.python.org/3.13/library/exceptions.html#os-exceptions) — Tra quan hệ `OSError`, `PermissionError` và `FileNotFoundError` để phân loại lỗi đọc/ghi.
- [Microsoft: Access control lists](https://learn.microsoft.com/en-us/windows/win32/secauthz/access-control-lists) — Tra vai trò DACL và nguyên tắc cấp/từ chối quyền trên Windows, thay vì suy diễn từ mode POSIX.
