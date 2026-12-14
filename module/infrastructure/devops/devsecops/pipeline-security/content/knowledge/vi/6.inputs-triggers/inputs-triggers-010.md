# Chống chèn đường dẫn khi đọc, ghi hoặc giải nén tệp

Pipeline CI/CD thường đọc file do repository cung cấp, tải artifact, giải nén gói build, tạo báo cáo và chuyển dữ liệu giữa các job. Đường dẫn của những file này đôi khi được tạo từ tên branch, tag, pull request, webhook, manifest hoặc input thủ công. Nếu dữ liệu đó được dùng trực tiếp để chọn file hoặc thư mục, người gửi có thể khiến job đọc ra ngoài workspace, ghi đè file quan trọng hoặc đưa nội dung giải nén ra ngoài thư mục đích.

Lỗi này thường được gọi là path traversal hoặc path injection. Trong pipeline, hậu quả có thể vượt khỏi một file bị đọc nhầm: job có thể đọc cấu hình chứa secret, ghi đè script sẽ chạy ở bước sau, thay đổi file cấu hình build, làm nhiễm cache hoặc tạo artifact không đúng nguồn. Vì vậy, mọi đường dẫn bắt nguồn từ dữ liệu không tin cậy cần được xem là đầu vào bảo mật. Pipeline phải giới hạn đường dẫn vào một vùng được phép, xác minh file thực tế sau khi xử lý symlink và chỉ thực hiện thao tác cần thiết trong vùng đó.

## 1. Đường dẫn trở thành ranh giới tin cậy như thế nào

Đường dẫn là một cách để chương trình chọn tài nguyên trên hệ thống file. Khi một giá trị bên ngoài có thể ảnh hưởng đến đường dẫn, giá trị đó có thể thay đổi tài nguyên mà job đọc, ghi hoặc giải nén. Rủi ro xuất hiện trong nhiều bước của CI/CD:

- Job kiểm tra pull request đọc một file cấu hình được chọn từ tên hoặc đường dẫn trong payload.
- Script build ghi báo cáo vào vị trí được ghép từ branch name hoặc input thủ công.
- Job tải artifact rồi giải nén nội dung do một workflow khác tạo.
- Công cụ đóng gói dùng đường dẫn từ manifest hoặc file danh sách do người đóng góp kiểm soát.
- Job phục hồi cache có tên key hoặc thư mục được xây dựng từ dữ liệu đầu vào.
- Bước triển khai đọc manifest để chọn file cấu hình hoặc script cho môi trường đích.
- Runner dùng lại workspace và một job trước có thể để lại symlink hoặc file đặc biệt.

Một đường dẫn như `../../secrets/deploy-token` minh họa ý tưởng thoát khỏi thư mục hiện tại bằng thành phần `..`. Nhưng kiểm soát chỉ tìm chuỗi `../` là chưa đủ. Đường dẫn tuyệt đối, dấu phân cách khác nhau, ký hiệu ổ đĩa, UNC path, symlink, hardlink, tên file đặc biệt và cách chuẩn hóa của hệ điều hành cũng có thể làm đường dẫn trỏ đến nơi ngoài dự kiến.

Ranh giới cần bảo vệ là thư mục gốc mà job được phép thao tác, chẳng hạn một thư mục staging riêng cho artifact. Mọi thao tác phải chứng minh rằng đích thực tế vẫn nằm bên trong vùng đó. Không nên mặc định rằng đường dẫn an toàn chỉ vì chuỗi ban đầu không chứa một mẫu đáng ngờ hoặc vì file nằm trong workspace của runner.

## 2. Các kiểu tấn công và sai sót thường gặp

| Kiểu lỗi | Cách xảy ra | Tác động có thể có trong pipeline |
|---|---|---|
| Relative path traversal | Thành phần `..` thoát khỏi thư mục gốc | Đọc file cấu hình/secret, ghi đè script hoặc file build bên ngoài vùng làm việc |
| Absolute path | Đầu vào chỉ định trực tiếp đường dẫn tuyệt đối | Bỏ qua thư mục gốc dự kiến và truy cập file hệ thống hoặc workspace khác |
| Windows drive hoặc UNC path | Dùng ký hiệu ổ đĩa, share mạng hoặc dấu phân cách Windows | Truy cập volume, share hoặc vị trí khác với kiểm tra chỉ hiểu POSIX path |
| Symlink traversal | Một thành phần đường dẫn là symlink trỏ ra ngoài thư mục | Kiểm tra chuỗi có vẻ hợp lệ nhưng thao tác thực tế đi đến file ngoài vùng |
| Archive path traversal (Zip Slip) | Tên thành viên trong ZIP/TAR chứa đường dẫn thoát khỏi thư mục giải nén | Ghi file ra ngoài staging, ghi đè script hoặc cấu hình trên runner |
| Hardlink hoặc symlink trong archive | Archive tạo liên kết đến một file hoặc vị trí khác | Ghi dữ liệu qua liên kết hoặc làm bước sau đọc nội dung ngoài dự kiến |
| TOCTOU | File hoặc thư mục thay đổi giữa lúc kiểm tra và lúc mở | Kẻ tấn công thay symlink hoặc thành phần đường dẫn sau bước xác minh |
| Tên file gây nhầm lẫn | Unicode, dấu chấm/khoảng trắng cuối tên, chữ hoa/thường hoặc tên dành riêng | Hai tên được hiểu khác nhau giữa công cụ, hệ điều hành hoặc registry |
| Option injection | Tên file bắt đầu bằng dấu `-` được công cụ CLI hiểu là tham số | Công cụ thực hiện tùy chọn ngoài dự kiến dù đường dẫn vẫn nằm trong thư mục hợp lệ |

Không phải mọi hệ thống đều chịu tất cả các kiểu lỗi trên. Ví dụ, đường dẫn ổ đĩa có ý nghĩa trên Windows nhưng không giống trên Linux. Một pipeline chạy nhiều loại runner hoặc xử lý artifact được tạo trên hệ điều hành khác phải áp dụng quy tắc theo hệ điều hành đích, thay vì chỉ kiểm tra trên máy tạo dữ liệu.

## 3. Không dùng kiểm tra chuỗi đơn giản để xác nhận đường dẫn

Một cách kiểm tra sai thường gặp là nối thư mục gốc với input rồi kiểm tra chuỗi kết quả có bắt đầu bằng chuỗi thư mục gốc hay không. Cách này có thể sai khi đường dẫn có tiền tố tương tự, dấu phân cách khác nhau hoặc thành phần symlink. Ví dụ, kiểm tra tiền tố `C:\build\workspace` cũng có thể chấp nhận nhầm `C:\build\workspace-old\secret.txt` nếu không xét ranh giới thư mục.

Tương tự, chỉ từ chối chuỗi chứa `..` chưa đủ. Một đường dẫn có thể không chứa `..` nhưng vẫn là đường dẫn tuyệt đối, có thể trỏ qua symlink hoặc được hệ điều hành diễn giải khác. Việc URL-decode hoặc giải mã ký tự nhiều lần cũng có thể biến một chuỗi đã kiểm tra thành đường dẫn khác ở bước sau.

Quy trình kiểm tra nên thực hiện theo thứ tự:

1. Xác định thư mục gốc tin cậy mà job được phép sử dụng.
2. Kiểm tra định dạng đầu vào và từ chối đường dẫn tuyệt đối, drive prefix, UNC path hoặc thành phần không được phép theo nền tảng.
3. Chuẩn hóa và phân giải đường dẫn theo đúng quy tắc hệ điều hành.
4. Kiểm tra đường dẫn sau phân giải nằm bên trong thư mục gốc, với ranh giới thành phần thư mục chính xác.
5. Kiểm tra loại file, symlink và quyền truy cập theo thao tác cần làm.
6. Mở file an toàn và xử lý lỗi nếu file hoặc thư mục thay đổi.

Đối với dữ liệu đến từ nhiều lớp, chỉ giải mã hoặc chuẩn hóa một lần theo hợp đồng đã định. Không kiểm tra một dạng rồi để thư viện phía sau decode hoặc chuẩn hóa lần nữa. Cần biết chính xác giá trị cuối cùng mà API filesystem nhận được.

## 4. Ưu tiên định danh logic thay vì nhận đường dẫn tùy ý

Biện pháp đơn giản và mạnh là không để người gửi tự quyết định đường dẫn tuyệt đối hoặc tương đối. Nếu input chỉ cần chọn một loại báo cáo, package hay môi trường, hãy nhận một định danh logic có tập giá trị cho phép rồi ánh xạ sang đường dẫn cố định trong code.

Ví dụ, thay vì nhận `output_path` tùy ý, workflow có thể nhận `report_type` với các giá trị `unit-test`, `dependency` hoặc `security`. Chương trình ánh xạ từng giá trị đến file cố định trong thư mục staging. Với package, dùng package ID được kiểm tra rồi tra cứu đường dẫn từ manifest tin cậy. Với branch hoặc tag, tạo tên thư mục từ commit SHA hoặc ID nội bộ thay vì dùng nguyên tên do người dùng nhập.

| Input cần thiết | Thiết kế nên dùng | Tránh dùng |
|---|---|---|
| Chọn loại báo cáo | Enum và ánh xạ đến file cố định | Đường dẫn file do caller nhập |
| Chọn package | Package ID trong allowlist, tra cứu manifest tin cậy | Tên file hoặc thư mục tùy ý |
| Chọn môi trường | Enum `dev`, `staging`, `production` và policy riêng | Đường dẫn cấu hình môi trường từ payload |
| Định danh lần chạy | Run ID/commit SHA được xác minh, tạo thư mục staging riêng | Branch name hoặc tag thô làm tên thư mục duy nhất |
| Tên artifact tải về | Artifact ID từ API đã xác thực, sau đó xác minh digest | Tên file hoặc URL bất kỳ từ webhook |

Nếu yêu cầu nghiệp vụ thực sự cần một đường dẫn tương đối, chỉ nhận đường dẫn tương đối bên trong một thư mục gốc cố định. Không cho phép caller thay đổi thư mục gốc. Hãy từ chối giá trị rỗng, đường dẫn tuyệt đối, thành phần traversal và các dạng đường dẫn không được hỗ trợ.

## 5. Chuẩn hóa và xác minh đường dẫn sau phân giải

Đường dẫn cần được phân giải theo filesystem thực tế. Quá trình này xử lý thành phần `.` và `..`, dấu phân cách, thư mục hiện có và symlink. Sau khi phân giải, so sánh đường dẫn đích với thư mục gốc đã phân giải bằng API path-aware của ngôn ngữ, không so sánh tiền tố chuỗi.

Ví dụ Python cho thao tác đọc một file đã tồn tại:

```python
from pathlib import Path, PurePosixPath, PureWindowsPath

def resolve_input_file(root_dir: str, supplied_path: str) -> Path:
    root = Path(root_dir).resolve(strict=True)
    if "\x00" in supplied_path:
        raise ValueError("NUL byte in path")

    normalized = supplied_path.replace("\\", "/")
    posix_path = PurePosixPath(normalized)
    windows_path = PureWindowsPath(supplied_path)
    if not posix_path.parts:
        raise ValueError("Empty path is not allowed")
    if posix_path.is_absolute() or windows_path.is_absolute() or windows_path.drive:
        raise ValueError("Absolute or drive-qualified path is not allowed")
    if any(part == ".." or ":" in part for part in posix_path.parts):
        raise ValueError("Traversal or alternate data stream is not allowed")

    candidate = (root / Path(*posix_path.parts)).resolve(strict=True)

    try:
        candidate.relative_to(root)
    except ValueError:
        raise ValueError("Path is outside the allowed directory")

    if not candidate.is_file():
        raise ValueError("Expected a regular file")

    return candidate
```

Hàm minh họa việc phân giải đường dẫn và xác minh quan hệ thư mục trước khi đọc. Trong hệ thống thực tế, cần kiểm tra thêm input có phải đường dẫn tuyệt đối hay chứa dạng không được hỗ trợ, giới hạn file size, kiểm soát quyền và quyết định có chấp nhận symlink bên trong root hay không. `resolve()` giúp phát hiện symlink hiện có, nhưng không loại bỏ mọi race condition nếu một tiến trình khác có thể thay đổi filesystem giữa kiểm tra và mở file.

Với đường dẫn đích chưa tồn tại để ghi, `resolve(strict=False)` có thể phân giải các thư mục cha hiện có, nhưng vẫn cần kiểm tra containment và kiểm soát việc tạo thư mục. Không được giả định rằng kiểm tra xong là mọi thành phần sẽ giữ nguyên đến lúc ghi. Trong môi trường có nhiều tiến trình hoặc dữ liệu do job không tin cậy tạo ra, cần dùng API filesystem an toàn theo directory handle để mở file mà không đi theo symlink ngoài ý muốn.

## 6. Symlink, hardlink và race condition

Symlink là file đặc biệt trỏ đến một đường dẫn khác. Một file có tên nằm trong thư mục staging vẫn có thể trỏ ra thư mục home, workspace khác hoặc vị trí chứa credential. Do đó, kiểm tra tên file hoặc vị trí entry không đủ; phải xem đường dẫn thực sau khi phân giải.

Với artifact và thư mục giải nén, chính sách an toàn thường là từ chối symlink và hardlink trừ khi định dạng hoặc quy trình thật sự cần chúng. Nếu chấp nhận, phải xác minh đích liên kết nằm trong root và xử lý thứ tự tạo liên kết cẩn thận. Đặc biệt, không giải nén một symlink rồi ghi file tiếp theo qua symlink đó trước khi xác minh toàn bộ archive.

TOCTOU (time-of-check to time-of-use) xảy ra khi chương trình kiểm tra một đường dẫn, nhưng đối tượng filesystem thay đổi trước khi thao tác. Ví dụ, thư mục con được kiểm tra là thư mục bình thường, sau đó một tiến trình khác thay nó bằng symlink trước khi file được tạo. Kiểm tra `resolve()` rồi gọi `open()` theo đường dẫn tuyệt đối vẫn có thể gặp race nếu môi trường cho phép tiến trình khác sửa các thành phần thư mục.

Đối với thao tác nhạy cảm trên runner dùng chung hoặc thư mục có thể bị job khác sửa, hãy:

- Dùng workspace riêng cho từng job và không chia sẻ thư mục ghi được giữa các mức tin cậy.
- Tạo staging directory mới với quyền truy cập tối thiểu; không dùng lại thư mục còn dữ liệu từ run trước.
- Trên hệ thống hỗ trợ, mở thư mục gốc thành directory handle rồi thao tác tương đối qua handle đó.
- Dùng tùy chọn không theo symlink như `O_NOFOLLOW` hoặc API tương đương khi mở file nhạy cảm, đồng thời kiểm tra file descriptor sau khi mở.
- Tạo file mới với chế độ độc quyền khi cần tránh ghi đè, thay vì mở đường dẫn đã tồn tại theo chế độ ghi thông thường.
- Tránh chạy đồng thời job không tin cậy và job đặc quyền trên cùng filesystem có thể ghi chung.

Tên API và khả năng bảo vệ khác nhau theo hệ điều hành. Trên Unix-like, các API dựa trên `openat`/directory descriptor có thể giúp neo thao tác vào thư mục gốc. Trên Windows, cần dùng API xử lý handle và reparse point phù hợp. Không nên tuyên bố một đoạn code portable đã chống race đầy đủ nếu nó chỉ kiểm tra đường dẫn bằng thư viện cấp cao.

## 7. Chống Zip Slip và đường dẫn độc hại trong archive

Archive ZIP hoặc TAR chứa tên thành viên do bên tạo archive kiểm soát. Nếu chương trình nối trực tiếp tên thành viên vào thư mục đích rồi giải nén, một entry có thể ghi ra ngoài thư mục. Lỗi này thường được gọi là Zip Slip, nhưng nguyên tắc áp dụng cho nhiều định dạng archive.

Khi giải nén artifact từ nguồn chưa tin cậy:

1. Tạo một thư mục staging mới, rỗng, nằm trong vùng làm việc được phép.
2. Liệt kê entry trước khi ghi; kiểm tra tên, loại entry, kích thước và số lượng.
3. Từ chối đường dẫn tuyệt đối, drive prefix, UNC path, thành phần `..` và tên không hợp lệ theo hệ điều hành đích.
4. Chuẩn hóa dấu phân cách theo định dạng archive; không để backslash bị hiểu khác giữa hệ điều hành tạo và giải nén.
5. Tính đường dẫn đích sau phân giải và xác minh nó nằm trong staging root.
6. Từ chối symlink, hardlink, device file, FIFO và loại entry đặc biệt nếu không có yêu cầu rõ ràng.
7. Tạo file bằng API an toàn, không ghi đè file ngoài dự kiến và không theo symlink.
8. Giới hạn tổng dung lượng giải nén, kích thước từng entry, số entry và tỷ lệ nén.
9. Sau giải nén, kiểm tra danh sách file thực tế và chỉ chuyển dữ liệu sang bước tiếp theo sau khi xác minh.

Ví dụ kiểm tra tên thành viên ZIP ở mức cơ bản bằng Python:

```python
from pathlib import Path, PurePosixPath

def archive_member_target(staging_root: Path, member_name: str) -> Path:
    if "\x00" in member_name:
        raise ValueError("NUL byte in archive member name")

    normalized = member_name.replace("\\", "/")
    member = PurePosixPath(normalized)

    if not member.parts:
        raise ValueError("Empty archive member path is not allowed")
    if member.is_absolute():
        raise ValueError("Absolute archive path is not allowed")
    if any(":" in part for part in member.parts):
        raise ValueError("Drive prefix or alternate data stream is not allowed")
    if any(part == ".." for part in member.parts):
        raise ValueError("Parent traversal is not allowed")

    root = staging_root.resolve(strict=True)
    target = (root / Path(*member.parts)).resolve(strict=False)

    try:
        target.relative_to(root)
    except ValueError:
        raise ValueError("Archive member escapes staging directory")

    return target
```

Đây chỉ là bước kiểm tra tên và containment, không phải hàm giải nén hoàn chỉnh. Nó không tự xử lý race condition, hardlink, symlink được tạo trong archive, file đặc biệt, ghi đè, archive bomb hoặc khác biệt riêng của từng filesystem. Khi triển khai, cần đọc metadata entry để từ chối loại liên kết và dùng quy trình tạo file an toàn. Ưu tiên thư viện giải nén có cơ chế bảo vệ đã được kiểm chứng; không mặc định hàm `extractall` của mọi thư viện đều an toàn với mọi phiên bản và định dạng.

## 8. Giới hạn tài nguyên và archive bomb

Một archive có thể không thoát khỏi staging root nhưng vẫn làm runner hết dung lượng hoặc bộ nhớ. Archive bomb sử dụng tỷ lệ nén rất cao, nhiều entry nhỏ hoặc cấu trúc lồng nhau để tiêu tốn tài nguyên. Một số file sparse hoặc metadata kích thước không hợp lệ cũng có thể khiến công cụ xử lý sai.

Đặt giới hạn rõ ràng cho:

- Tổng số entry và độ sâu thư mục.
- Kích thước giải nén tối đa của từng entry.
- Tổng dung lượng sau giải nén.
- Tỷ lệ giữa kích thước nén và kích thước khai báo/giải nén.
- Thời gian xử lý và mức sử dụng CPU/memory nếu nền tảng hỗ trợ.
- Số lượng file, độ dài tên và độ dài đường dẫn.

Không chỉ dựa vào metadata do archive khai báo. Khi có thể, đếm số byte thực tế được ghi và dừng khi vượt ngưỡng. Giải nén trong runner cô lập, giới hạn disk quota và xóa staging khi job kết thúc. Nếu archive vượt chính sách, từ chối và ghi lý do thay vì cố giải nén một phần rồi tiếp tục dùng nội dung không đầy đủ.

## 9. Quy tắc riêng cho Windows và hệ thống đa nền tảng

Runner Windows có cách diễn giải đường dẫn khác Linux/macOS. Ngoài `..`, cần cân nhắc ký hiệu ổ đĩa (`C:`), UNC path (`\\server\share`), dấu gạch chéo ngược, tên thiết bị dành riêng, dấu chấm hoặc khoảng trắng ở cuối tên và khác biệt chữ hoa/chữ thường. Một archive tạo trên Linux có thể chứa hai tên chỉ khác chữ hoa/thường nhưng cùng ánh xạ đến một file trên filesystem không phân biệt hoa thường.

Một số quy tắc cần áp dụng khi artifact đi qua nhiều nền tảng:

- Chọn một quy ước tên thành viên archive được hỗ trợ, thường là dấu `/` và đường dẫn tương đối.
- Từ chối drive prefix, UNC path, dấu phân cách đầu chuỗi và tên thiết bị dành riêng theo Windows khi đích có thể là Windows.
- Phát hiện xung đột tên sau khi áp dụng quy tắc case-folding và chuẩn hóa của filesystem đích.
- Từ chối hoặc chuẩn hóa có kiểm soát dấu chấm/khoảng trắng cuối tên nếu filesystem đích xử lý chúng khác.
- Giới hạn độ dài tên và đường dẫn theo hệ điều hành, công cụ build và registry đích.
- Không dùng một phép kiểm tra POSIX đơn thuần để quyết định đường dẫn có an toàn trên Windows hay không.

Unicode cũng cần được xem xét. Hai chuỗi nhìn giống nhau có thể có biểu diễn code point khác nhau; một số filesystem hoặc công cụ có thể chuẩn hóa chúng. Với các định danh có yêu cầu ổn định, nên dùng ID ASCII do hệ thống tạo. Nếu phải hỗ trợ tên Unicode, áp dụng một dạng chuẩn hóa thống nhất, phát hiện va chạm và lưu cả tên logic cùng tên filesystem đã chuẩn hóa.

## 10. Kiểm soát thao tác đọc file

Đọc file có thể làm lộ secret, cấu hình nội bộ hoặc dữ liệu của job khác. Không cho phép input từ pull request, webhook hoặc manifest chỉ định file bất kỳ trên runner. Hãy giới hạn việc đọc vào thư mục staging hoặc danh sách file đã được phê duyệt.

Trước khi đọc:

- Xác định root cố định và phân giải đường dẫn thực.
- Xác minh file nằm trong root và là loại file mong đợi.
- Kiểm tra symlink, hardlink và quyền truy cập theo chính sách.
- Giới hạn kích thước, encoding và định dạng; parser phải xử lý dữ liệu sai định dạng an toàn.
- Không đọc file cấu hình chứa secret chỉ vì manifest yêu cầu.
- Không hiển thị nội dung file nhạy cảm trong log hoặc error message.

Nếu một công cụ cần đọc danh sách file, hãy tạo danh sách từ thư mục đã xác minh thay vì dùng glob hoặc đường dẫn do caller cung cấp trên toàn runner. Khi đọc manifest, xác minh schema và kiểm tra từng đường dẫn con theo cùng root; việc manifest hợp lệ về cú pháp không chứng minh đường dẫn bên trong an toàn.

## 11. Kiểm soát thao tác ghi file và tạo artifact

Ghi file có thể làm hỏng workspace, thay đổi script được chạy ở bước sau hoặc ghi đè cấu hình phát hành. Job nên ghi vào thư mục staging riêng, có quyền tối thiểu và tên file do hệ thống kiểm soát. Nếu đầu vào quyết định tên file, hãy chuyển nó thành định danh hợp lệ theo allowlist hoặc dùng ID ngẫu nhiên/commit digest.

Các biện pháp cần có:

- Không ghi trực tiếp vào đường dẫn tuyệt đối hoặc thư mục do người dùng chọn.
- Tạo file mới với chế độ không ghi đè nếu file đã tồn tại, trừ khi việc ghi đè là yêu cầu được kiểm soát.
- Dùng file tạm trong cùng filesystem, xác minh nội dung rồi đổi tên nguyên tử vào vị trí cuối khi phù hợp.
- Đặt quyền file và thư mục tối thiểu; không tạo file thực thi từ dữ liệu không tin cậy.
- Kiểm tra symlink và thành phần thư mục trước khi ghi, dùng API chống symlink/race khi có rủi ro tiến trình khác can thiệp.
- Ghi manifest gồm tên chuẩn hóa, kích thước và digest của artifact đã tạo.
- Tách thư mục đầu ra của job không tin cậy khỏi thư mục được job phát hành hoặc deploy đọc.

Đổi tên nguyên tử giúp tránh consumer nhìn thấy file đang được ghi dở, nhưng không tự chứng minh file an toàn hoặc đường dẫn nằm trong root. Digest và provenance vẫn cần gắn với nội dung cuối cùng. Khi xuất bản artifact, dùng định danh bất biến hoặc cơ chế chống ghi đè để run khác không thể thay nội dung cùng tên.

## 12. Dùng công cụ dòng lệnh với tên file an toàn

Ngay cả khi đường dẫn nằm trong thư mục được phép, tên file có thể bị hiểu là option của công cụ. Ví dụ, tên bắt đầu bằng `-` có thể được một CLI diễn giải như cờ. Nếu công cụ hỗ trợ, dùng dấu phân cách `--` để báo rằng các đối số tiếp theo là tên file; hoặc truyền đường dẫn đã được xác thực theo cách API quy định.

```sh
# Dùng -- nếu công cụ hỗ trợ để kết thúc phần tùy chọn
file-inspector -- "$VALIDATED_FILE"
```

Không phải mọi chương trình đều hỗ trợ `--`, vì vậy cần kiểm tra tài liệu công cụ. Tránh xây dựng một chuỗi shell duy nhất từ nhiều đối số. Dùng API tạo process nhận danh sách đối số riêng, hoặc truyền tham số đã kiểm tra qua cơ chế an toàn của runner. Đối với lệnh chạy trên Windows, chú ý quy tắc quote và cách chuyển đối số của shell đang dùng; quoting của PowerShell, `cmd.exe` và POSIX shell không giống nhau.

## 13. Cách tổ chức workspace và artifact giữa các job

Workspace nên phản ánh ranh giới tin cậy. Job kiểm tra pull request cần thư mục tạm riêng; job build từ nhánh được bảo vệ có staging riêng; job triển khai chỉ tải artifact đã xác minh vào thư mục chỉ đọc hoặc vùng làm việc không chứa script do job trước không tin cậy để lại.

Một cấu trúc tham khảo:

```text
runner-work/
  job-<run-id>/
    source/          # checkout của commit đã xác định
    input/           # dữ liệu đầu vào đã xác minh
    staging/         # nơi tạo hoặc giải nén file
    output/          # artifact chờ kiểm tra và xuất bản
    logs/            # log đã loại secret
```

Đây là cấu trúc minh họa. Tên thư mục nên được hệ thống tạo từ run ID hoặc ID không thể bị caller tùy ý sửa. Không dùng chung `staging` hoặc `output` giữa các job có mức tin cậy khác nhau. Sau khi job kết thúc, hủy runner tạm thời hoặc xóa dữ liệu theo quy trình đáng tin; chỉ xóa file trong root đã xác minh, tránh dùng wildcard hoặc đường dẫn lấy từ payload để dọn dẹp.

Artifact truyền giữa job cần có ID và digest, còn thư mục tải về được tạo mới cho consumer. Consumer xác minh nguồn producer, run và digest trước khi đọc hoặc giải nén. Không coi việc tải thành công từ artifact store nội bộ là bằng chứng rằng đường dẫn bên trong archive an toàn.

## 14. Ví dụ luồng xử lý artifact an toàn

Ví dụ sau là pseudocode độc lập nền tảng, mô tả cách tách các bước. Các tên hàm không phải API cụ thể của một nhà cung cấp CI.

```text
1. Receive artifact ID from trusted workflow metadata.
2. Verify repository, producer workflow, run ID and commit.
3. Download artifact into a new per-job staging directory.
4. Verify artifact digest, signature and provenance.
5. Enumerate archive entries without extracting them.
6. Reject absolute paths, traversal, links and special file types.
7. Enforce entry count, per-file size and total expanded size limits.
8. Resolve every destination beneath the staging root.
9. Extract using safe file creation relative to the root directory handle.
10. Verify the resulting file inventory and expected manifest.
11. Pass only approved files to the next build or deployment step.
12. Record artifact digest, file inventory and validation result.
```

Trình tự này giúp phát hiện lỗi trước khi dữ liệu được sử dụng trong job có quyền cao. Nếu một entry không hợp lệ, nên từ chối toàn bộ artifact và giữ log bằng chứng cần thiết. Không nên bỏ qua entry lỗi rồi tiếp tục nếu việc thiếu file có thể làm thay đổi ý nghĩa hoặc tính toàn vẹn của package.

## 15. Xử lý lỗi và điều tra khi phát hiện path traversal

Khi đường dẫn nằm ngoài root, symlink không được phép, archive có entry đặc biệt hoặc giới hạn giải nén bị vượt, pipeline cần dừng thao tác liên quan. Không tự sửa đường dẫn theo cách đoán rồi tiếp tục, vì việc tự động bỏ thành phần có thể khiến chương trình xử lý một file khác với ý định của người gọi.

Quy trình xử lý nên:

1. Từ chối file hoặc archive và ghi loại kiểm tra thất bại.
2. Ghi nhận run ID, producer, artifact ID, digest và tên entry đã chuẩn hóa ở dạng an toàn.
3. Cách ly artifact nếu có dấu hiệu cố ý tạo đường dẫn thoát hoặc liên kết độc hại.
4. Kiểm tra runner, workspace, cache và job tiếp theo có thể đã tiếp nhận file hay chưa.
5. Nếu có khả năng file bên ngoài root đã bị ghi, xác định phạm vi thay đổi và khôi phục từ nguồn đáng tin.
6. Thu hồi hoặc xoay vòng secret nếu job có thể đã đọc dữ liệu nhạy cảm.
7. Tạo lại artifact từ commit và workflow đã xác minh sau khi nguyên nhân được xử lý.

Log nên tránh in toàn bộ tên file chứa ký tự điều khiển hoặc dữ liệu nhạy cảm. Có thể lưu giá trị đã escape, digest hoặc metadata cần thiết để điều tra. Không ghi nội dung secret hoặc toàn bộ file bị đọc nhầm vào log.

## 16. Checklist kiểm soát đường dẫn trong pipeline

Trước khi đọc, ghi hoặc giải nén dữ liệu trong job, hãy kiểm tra:

- [ ] Thư mục gốc được cố định bởi workflow tin cậy và không do input bên ngoài quyết định.
- [ ] Input đường dẫn được kiểm tra định dạng; từ chối absolute path, drive/UNC path và traversal.
- [ ] Đường dẫn được chuẩn hóa và phân giải theo đúng hệ điều hành đích.
- [ ] Kiểm tra containment dùng API path-aware và ranh giới thư mục chính xác, không dùng so sánh tiền tố chuỗi.
- [ ] Symlink, hardlink, reparse point và file đặc biệt được xử lý theo policy.
- [ ] Thao tác nhạy cảm có biện pháp chống TOCTOU hoặc chỉ chạy trên workspace riêng, không thể bị tiến trình không tin cậy thay đổi.
- [ ] Archive được kiểm tra entry trước khi giải nén; không cho phép entry thoát khỏi staging root.
- [ ] Có giới hạn số entry, kích thước file, tổng dung lượng, tỷ lệ nén và độ dài đường dẫn.
- [ ] File được tạo trong staging riêng, quyền tối thiểu và có kiểm soát ghi đè.
- [ ] Tên file truyền cho CLI không bị hiểu nhầm là option; dùng API đối số phù hợp.
- [ ] Manifest và job output được kiểm tra schema; mọi đường dẫn con đều được xác minh lại.
- [ ] Artifact được gắn với producer, run, commit, digest và provenance có thể xác minh.
- [ ] Log lưu được kết quả kiểm tra mà không làm lộ secret hoặc dữ liệu nhạy cảm.

## 17. Nguyên tắc áp dụng

Hãy coi mọi đường dẫn bắt nguồn từ pull request, webhook, manifest, archive hoặc input thủ công là dữ liệu chưa tin cậy. Ưu tiên nhận định danh logic và ánh xạ sang đường dẫn cố định. Khi cần nhận đường dẫn tương đối, neo nó vào một root cố định, chuẩn hóa và phân giải đường dẫn, kiểm tra containment bằng API phù hợp, rồi mở file theo cách hạn chế symlink và race condition.

Với archive, kiểm tra toàn bộ entry trước khi ghi, từ chối đường dẫn tuyệt đối và traversal, xử lý liên kết cùng file đặc biệt theo chính sách, đồng thời giới hạn tài nguyên giải nén. Mỗi job cần workspace riêng và chỉ truyền tiếp những file đã xác minh. Các bước này giúp ngăn dữ liệu đầu vào làm job đọc nhầm secret, ghi đè mã thực thi hoặc đưa nội dung ngoài dự kiến vào artifact phát hành.
