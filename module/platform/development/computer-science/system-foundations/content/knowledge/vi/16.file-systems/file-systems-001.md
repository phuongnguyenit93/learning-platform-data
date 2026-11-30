# Tệp, thư mục, đường dẫn tuyệt đối và đường dẫn tương đối

Máy tính lưu chương trình, tài liệu, hình ảnh, cấu hình và nhiều loại dữ liệu khác trên các thiết bị lưu trữ. Để người dùng và chương trình có thể tìm lại dữ liệu, hệ điều hành cần một cách tổ chức thống nhất: dữ liệu được đặt trong **tệp**, tệp được sắp xếp qua **thư mục**, và mỗi đối tượng có thể được xác định bằng một **đường dẫn** (*path*).

Hệ thống tệp (*file system*) cung cấp cách đặt tên, tổ chức, truy cập và quản lý dữ liệu trên thiết bị lưu trữ. Những khái niệm này xuất hiện trong mọi môi trường máy tính: máy cá nhân, máy chủ, máy ảo, container và hệ thống phân tán. Nắm vững tệp, thư mục và đường dẫn giúp người học hiểu cách hệ điều hành tìm dữ liệu, cách chương trình mở tệp, cũng như nguyên nhân thường gặp của lỗi không tìm thấy đường dẫn hoặc không đủ quyền truy cập.

## 1. Hệ thống tệp là gì?

**Hệ thống tệp** là cơ chế mà hệ điều hành sử dụng để tổ chức dữ liệu thành các đối tượng có tên, lưu trữ thông tin mô tả chúng và cung cấp thao tác truy cập. Hệ thống tệp thường quản lý:

- **Đặt tên và tra cứu:** xác định một đối tượng thông qua tên và vị trí của nó trong cấu trúc thư mục.
- **Tổ chức dữ liệu:** lưu nội dung tệp và ánh xạ dữ liệu đó vào các vùng lưu trữ.
- **Siêu dữ liệu** (*metadata*): ghi nhận kích thước, thời điểm, quyền truy cập, chủ sở hữu và các thuộc tính khác.
- **Quản lý không gian:** theo dõi vùng lưu trữ còn trống và vùng đã được cấp phát.
- **Kiểm soát truy cập:** xác định người dùng hoặc tiến trình nào được phép đọc, ghi, thực thi hay liệt kê thư mục.
- **Tính nhất quán và phục hồi:** áp dụng các cơ chế như ghi nhật ký (*journaling*) hoặc copy-on-write ở những hệ thống có hỗ trợ để giảm nguy cơ cấu trúc dữ liệu bị hỏng khi sự cố xảy ra.

Thiết bị lưu trữ, phân vùng và hệ thống tệp là các khái niệm liên quan nhưng khác nhau. Ổ SSD hoặc HDD là thiết bị vật lý; phân vùng hoặc volume là một vùng lưu trữ được hệ điều hành nhận diện; hệ thống tệp quy định cách tổ chức dữ liệu bên trong vùng đó. Một thiết bị có thể chứa nhiều phân vùng, và một hệ thống tệp cũng có thể được xây dựng trên nhiều loại thiết bị hoặc lớp lưu trữ khác nhau.

Khi hệ thống tệp được kết nối vào cây thư mục đang hoạt động, thao tác này thường được gọi là **gắn kết** (*mount*). Trên Linux và nhiều hệ thống Unix, hệ thống tệp có thể được gắn tại một thư mục như /mnt/data. Trên Windows, volume thường được truy cập thông qua ký tự ổ đĩa như D: hoặc thông qua một điểm gắn kết trong cây thư mục.

## 2. Tệp là gì?

**Tệp** (*file*) là một đối tượng dữ liệu được hệ điều hành cung cấp để lưu trữ và truy cập thông tin. Với người dùng, tệp thường xuất hiện dưới dạng một tên như bao-cao.pdf hoặc anh-dai-dien.png. Với hệ điều hành, tệp còn có nội dung, siêu dữ liệu và các tham chiếu đến vùng lưu trữ.

Một tệp thông thường có các thành phần hoặc thuộc tính sau:

| Thành phần | Ý nghĩa | Ví dụ |
|---|---|---|
| Tên | Thành phần tên dùng để nhận diện trong thư mục | bao-cao |
| Phần mở rộng | Quy ước thường dùng để gợi ý định dạng | .pdf, .txt, .png |
| Nội dung | Dữ liệu mà tệp lưu trữ | Văn bản, byte ảnh, mã chương trình |
| Kích thước | Số byte nội dung hoặc kích thước được hệ thống báo cáo | 18.432 byte |
| Thời gian | Các mốc như tạo, sửa đổi hoặc truy cập gần nhất, tùy hệ thống | Thời điểm sửa đổi |
| Quyền và chủ sở hữu | Thông tin kiểm soát ai có thể truy cập tệp | Chủ sở hữu, nhóm, quyền đọc/ghi |
| Định danh nội bộ | Thông tin hệ thống tệp dùng để tham chiếu đối tượng | inode trên nhiều hệ thống Unix |

Phần mở rộng thường chỉ là quy ước đặt tên. Đổi tên tệp từ report.txt thành report.pdf không tự chuyển nội dung văn bản thành định dạng PDF. Ứng dụng đọc tệp thường dựa vào nội dung, cấu trúc dữ liệu hoặc quy tắc định dạng; phần mở rộng giúp người dùng và hệ điều hành chọn ứng dụng phù hợp.

Không phải mọi đối tượng trong hệ thống tệp đều là tệp dữ liệu thông thường. Nhiều hệ thống còn biểu diễn thư mục, liên kết tượng trưng, thiết bị hoặc các đối tượng đặc biệt khác trong cùng một không gian tên. Cách biểu diễn cụ thể phụ thuộc hệ điều hành và hệ thống tệp.

## 3. Thư mục và cấu trúc cây

**Thư mục** (*directory* hoặc *folder*) là đối tượng dùng để tổ chức các mục bên trong nó. Một mục trong thư mục có thể trỏ đến tệp, thư mục con hoặc một loại đối tượng hệ thống tệp khác. Vì thư mục có thể chứa thư mục con, dữ liệu thường được tổ chức thành cấu trúc cây.

Ví dụ, một thư mục dự án có thể được tổ chức như sau:

    /home/mai/
    ├── Documents/
    │   ├── report.pdf
    │   └── notes.txt
    ├── Pictures/
    │   └── avatar.png
    └── projects/
        └── learning-app/
            ├── src/
            ├── tests/
            └── README.md

Trong ví dụ này:

- / là thư mục gốc của cây thư mục.
- /home là thư mục con của thư mục gốc.
- /home/mai là thư mục cá nhân của người dùng mai.
- Documents và Pictures là các thư mục con của /home/mai.
- report.pdf là một tệp nằm trong Documents.
- src và tests là các thư mục con của dự án learning-app.

Thư mục gốc (*root directory*) là điểm bắt đầu của cây thư mục trong một không gian tên. Trên Linux và các hệ thống Unix, ký hiệu / biểu thị thư mục gốc. Windows thường có các cây thư mục gắn với volume, chẳng hạn C:\ hoặc D:\; ngoài ra còn hỗ trợ đường dẫn mạng UNC.

Một thư mục có thể chứa nhiều mục cùng cấp, nhưng trong cùng một thư mục không thể có hai mục trùng tên theo quy tắc đặt tên của hệ thống tệp đó. Tên có phân biệt chữ hoa và chữ thường hay không phụ thuộc nền tảng và cấu hình. Nhiều hệ thống Linux phân biệt Report.txt với report.txt; hệ thống Windows thường xử lý tên tệp không phân biệt hoa thường trong cấu hình phổ biến, dù có các ngoại lệ và tùy chọn khác.

### Các mục đặc biệt trong đường dẫn

Nhiều hệ điều hành hiểu hai tên thư mục đặc biệt:

- Dấu chấm đơn (.) chỉ thư mục hiện tại.
- Hai dấu chấm (..) chỉ thư mục cha.

Ví dụ, nếu thư mục hiện tại là /home/mai/projects, thì ./learning-app chỉ thư mục learning-app bên trong thư mục hiện tại, còn ../Documents chỉ thư mục Documents nằm trong thư mục cha /home/mai.

Không nên nhầm ký hiệu ~ với một thành phần đường dẫn phổ quát. Trên nhiều shell Unix, ~ được shell mở rộng thành thư mục home của người dùng trước khi chạy chương trình. Bản thân mọi API hệ thống tệp không nhất thiết tự hiểu ký hiệu này.

## 4. Đường dẫn xác định vị trí của tệp hoặc thư mục

**Đường dẫn** (*path*) là chuỗi mô tả cách đi qua cấu trúc thư mục để xác định một đối tượng. Đường dẫn thường gồm các thành phần tên được ngăn cách bằng dấu phân cách thư mục.

Trên Linux và macOS, dấu phân cách phổ biến là dấu gạch chéo /:

    /home/mai/Documents/report.pdf

Trên Windows, dấu gạch chéo ngược \\ thường được dùng:

    C:\Users\Mai\Documents\report.pdf

Windows cũng chấp nhận dấu / trong nhiều giao diện và công cụ, nhưng khi viết lệnh hoặc làm việc với API cụ thể, nên tuân theo quy tắc của môi trường đang sử dụng.

Một đường dẫn có thể xác định tệp hoặc thư mục. Thành phần cuối cùng thường là tên đối tượng cần tìm; các thành phần trước đó xác định những thư mục phải đi qua để đến đối tượng đó.

## 5. Đường dẫn tuyệt đối

**Đường dẫn tuyệt đối** (*absolute path*) xác định vị trí bắt đầu từ gốc của một không gian tên, vì vậy việc diễn giải nó không phụ thuộc thư mục làm việc hiện tại của tiến trình.

Ví dụ trên Linux:

    /home/mai/Documents/report.pdf

Đường dẫn này bắt đầu từ /, đi qua home, mai, Documents rồi đến report.pdf. Dù chương trình đang làm việc tại /tmp hay /var/log, ý nghĩa của đường dẫn vẫn bắt đầu từ cùng thư mục gốc trong không gian tên mà chương trình nhìn thấy.

Ví dụ trên Windows:

    C:\Users\Mai\Documents\report.pdf

Đường dẫn này bắt đầu từ gốc của volume C:. Một đường dẫn mạng UNC cũng có thể xác định vị trí tuyệt đối trong không gian tên mạng:

    \\fileserver\team-share\design\spec.docx

Đường dẫn UNC bắt đầu bằng tên máy chủ và tên chia sẻ, sau đó là các thư mục và đối tượng bên trong vùng chia sẻ.

Đường dẫn tuyệt đối hữu ích khi cần chỉ rõ một vị trí độc lập với thư mục làm việc hiện tại, chẳng hạn cấu hình dịch vụ hoặc thao tác quản trị. Tuy nhiên, đường dẫn tuyệt đối có thể phụ thuộc môi trường: /home/mai trên máy này có thể không tồn tại trên máy khác; volume C: có thể không được gán cùng dữ liệu ở một máy Windows khác.

## 6. Đường dẫn tương đối

**Đường dẫn tương đối** (*relative path*) mô tả vị trí tính từ một thư mục tham chiếu, thường là **thư mục làm việc hiện tại** (*current working directory – CWD*) của tiến trình.

Giả sử thư mục làm việc hiện tại là:

    /home/mai/projects/learning-app

Khi đó:

| Đường dẫn tương đối | Vị trí được diễn giải |
|---|---|
| README.md | /home/mai/projects/learning-app/README.md |
| src/main.c | /home/mai/projects/learning-app/src/main.c |
| ./tests | /home/mai/projects/learning-app/tests |
| ../shared/data.csv | /home/mai/projects/shared/data.csv |
| ../../Documents/notes.txt | /home/mai/Documents/notes.txt |

Có thể hình dung việc diễn giải một đường dẫn tương đối như sau:

    Đường dẫn tuyệt đối kết quả
        = thư mục làm việc hiện tại
        + đường dẫn tương đối
        + bước chuẩn hóa các thành phần . và ..

Đây là cách hình dung ở mức khái niệm. Việc phân giải thật sự còn phải tra cứu từng thư mục, kiểm tra quyền, xử lý liên kết và điểm gắn kết theo quy tắc của hệ điều hành.

Đường dẫn tương đối ngắn gọn và giúp dự án dễ di chuyển giữa các máy. Ví dụ, chương trình có thể mở config/settings.json tương đối với thư mục gốc dự án thay vì ghi cứng đường dẫn cá nhân của người phát triển. Đổi lại, chương trình phải chạy với thư mục làm việc đúng như mong đợi.

### Thư mục làm việc hiện tại ảnh hưởng thế nào?

Giả sử cùng một chương trình mở tệp bằng đường dẫn data/input.csv:

- Nếu CWD là /home/mai/project, chương trình tìm /home/mai/project/data/input.csv.
- Nếu CWD là /home/mai, chương trình tìm /home/mai/data/input.csv.

Mã nguồn và câu lệnh mở tệp có thể giống hệt nhau, nhưng kết quả khác nhau vì thư mục làm việc hiện tại khác nhau. Đây là nguyên nhân phổ biến khiến chương trình chạy được trong IDE nhưng thất bại khi chạy từ terminal, hoặc chạy được trên máy phát triển nhưng lỗi trong môi trường triển khai.

Thư mục làm việc hiện tại thuộc về tiến trình. Nó không mặc nhiên là thư mục chứa tệp mã nguồn, thư mục chứa tệp thực thi hay thư mục mà người dùng đang nhìn thấy trong một cửa sổ quản lý tệp.

## 7. Cách hệ điều hành phân giải một đường dẫn

Khi chương trình yêu cầu mở một đường dẫn, hệ điều hành phải chuyển chuỗi tên đó thành đối tượng hệ thống tệp tương ứng. Quá trình này thường được gọi là **phân giải đường dẫn** (*path resolution*).

Với một đường dẫn dạng /home/mai/Documents/report.pdf, có thể mô tả các bước khái quát như sau:

1. Xác định điểm bắt đầu. Đường dẫn tuyệt đối bắt đầu từ thư mục gốc; đường dẫn tương đối bắt đầu từ thư mục làm việc hiện tại hoặc thư mục tham chiếu do API quy định.
2. Đọc từng thành phần tên theo thứ tự, tra cứu mục tương ứng trong thư mục hiện tại.
3. Kiểm tra quyền cần thiết để đi qua thư mục và truy cập đối tượng.
4. Xử lý các thành phần đặc biệt như . và .., cùng các liên kết tượng trưng nếu có.
5. Khi đến thành phần cuối, xác định đối tượng đích và thực hiện thao tác được yêu cầu, chẳng hạn mở để đọc hoặc ghi.

Ví dụ, để mở /home/mai/Documents/report.pdf, hệ thống phải có khả năng tra cứu home trong thư mục gốc, mai trong home, Documents trong mai, rồi report.pdf trong Documents. Nếu một thành phần không tồn tại hoặc tiến trình không có quyền đi qua thư mục, việc mở tệp có thể thất bại.

### Liên kết tượng trưng

Một **liên kết tượng trưng** (*symbolic link* hoặc symlink) là một đối tượng chứa đường dẫn tham chiếu đến một đối tượng khác. Khi phân giải đường dẫn đi qua symlink, hệ điều hành có thể tiếp tục tra cứu theo đường dẫn đích của liên kết.

Ví dụ trên Linux:

    /home/mai/current -> /home/mai/projects/release-2

Nếu current là symlink, đường dẫn /home/mai/current/README.md có thể dẫn đến tệp /home/mai/projects/release-2/README.md. Symlink có thể chứa đường dẫn tuyệt đối hoặc tương đối; đường dẫn tương đối trong symlink thường được diễn giải dựa trên thư mục chứa chính symlink đó.

Symlink hữu ích khi cần tạo bí danh hoặc trỏ một vị trí ổn định đến phiên bản dữ liệu đang thay đổi. Tuy nhiên, liên kết hỏng, vòng lặp liên kết hoặc đích không có quyền truy cập đều có thể khiến việc phân giải thất bại.

### Điểm gắn kết

Trong một cây thư mục đã gắn kết, một thư mục có thể là điểm bắt đầu để truy cập hệ thống tệp khác. Chẳng hạn, /mnt/archive có thể là điểm gắn kết của một ổ đĩa hoặc phân vùng riêng. Người dùng vẫn truy cập tệp bằng đường dẫn trong cùng cây thư mục, dù dữ liệu bên dưới được cung cấp bởi hệ thống tệp khác.

Trên Windows, volume thường có ký tự ổ đĩa riêng như D:\. Windows cũng hỗ trợ gắn volume vào thư mục trống, do đó có thể truy cập volume qua một đường dẫn thư mục. Trong môi trường máy chủ, thư mục mạng hoặc hệ thống tệp mạng cũng có thể được gắn vào cây thư mục.

## 8. Khác biệt quan trọng giữa đường dẫn trên Linux và Windows

Hai nền tảng cùng có tệp, thư mục và đường dẫn, nhưng cú pháp và một số quy tắc không giống nhau.

| Đặc điểm | Linux và hệ thống Unix phổ biến | Windows phổ biến |
|---|---|---|
| Dấu phân cách | / | \ (nhiều công cụ cũng chấp nhận /) |
| Gốc | Một gốc / cho không gian tên | Thường có gốc theo volume như C:\ hoặc D:\ |
| Ví dụ tuyệt đối | /var/log/app.log | C:\Logs\app.log |
| Thư mục hiện tại | . | . |
| Thư mục cha | .. | .. |
| Phân biệt hoa thường | Thường có | Thường không trong cấu hình phổ biến, nhưng có ngoại lệ |
| Đường dẫn mạng | Thường được gắn vào cây thư mục | Có thể dùng UNC như \\server\share\folder |

Một số dạng đường dẫn Windows dễ gây nhầm:

- C:\Logs\app.log là đường dẫn đầy đủ bắt đầu từ gốc volume C:.
- C:Logs\app.log là đường dẫn tương đối theo thư mục hiện tại đang được ghi nhớ cho ổ C:, không tương đương với C:\Logs\app.log.
- \Logs\app.log bắt đầu từ gốc của ổ đĩa hiện hành, nhưng không tự chỉ rõ ký tự ổ đĩa.
- \\server\share\Logs\app.log là đường dẫn UNC đến vùng chia sẻ mạng.

Vì vậy, khi cần một đường dẫn Windows độc lập với thư mục hiện tại, cần chỉ rõ cả volume hoặc dùng một đường dẫn UNC đầy đủ phù hợp.

## 9. Tệp, thư mục và quyền truy cập

Biết đường dẫn chưa đủ để bảo đảm một thao tác thành công. Hệ điều hành còn kiểm tra quyền truy cập của người dùng và tiến trình.

Trên hệ thống Unix, quyền cơ bản thường được biểu diễn cho ba nhóm: chủ sở hữu, nhóm và những người dùng khác. Các quyền phổ biến gồm:

- **Đọc (r):** đọc nội dung tệp; với thư mục, quyền đọc cho phép liệt kê các tên mục trong thư mục.
- **Ghi (w):** sửa nội dung tệp; với thư mục, quyền ghi kết hợp với quyền đi qua phù hợp cho phép tạo, xóa hoặc đổi tên mục.
- **Thực thi (x):** chạy tệp thực thi; với thư mục, quyền này thường mang nghĩa tìm kiếm hoặc đi qua thư mục để truy cập các mục bên trong.

Ví dụ, một tiến trình có thể biết đường dẫn /home/mai/private/secret.txt nhưng vẫn không mở được tệp nếu thiếu quyền đi qua thư mục private hoặc thiếu quyền đọc tệp. Trên Windows, quyền thường được kiểm soát thông qua ACL (*Access Control List*) và các quyền hiệu lực của người dùng hoặc nhóm.

Khi chẩn đoán lỗi, cần phân biệt một số tình huống:

| Tình huống | Nguyên nhân có thể |
|---|---|
| Không tìm thấy tệp hoặc thư mục | Sai tên, sai CWD, sai chữ hoa/thường, thiếu thành phần hoặc đích đã bị di chuyển |
| Bị từ chối truy cập | Thiếu quyền trên tệp, thư mục cha hoặc vùng chia sẻ |
| Không thể ghi | Tệp chỉ đọc, thư mục không cho tạo mục, volume đầy hoặc quota đã hết |
| Đường dẫn không hợp lệ | Cú pháp sai, tên chứa ký tự không được phép hoặc vượt giới hạn của môi trường |
| Đường dẫn mạng không truy cập được | Máy chủ, mạng, vùng chia sẻ hoặc thông tin xác thực có vấn đề |

Thông báo lỗi cụ thể và cách phân loại có thể khác nhau giữa hệ điều hành, thư viện và ứng dụng.

## 10. Thực hành quan sát đường dẫn

Các lệnh sau giúp quan sát thư mục làm việc, liệt kê nội dung và kiểm tra một đường dẫn. Cú pháp được chia theo môi trường.

### Trên Linux hoặc macOS

    # In thư mục làm việc hiện tại
    pwd

    # Liệt kê các mục trong thư mục hiện tại
    ls -la

    # Chuyển đến thư mục con
    cd Documents

    # Chuyển lên thư mục cha
    cd ..

    # Hiển thị đường dẫn tuyệt đối sau khi phân giải
    realpath ../shared/report.txt

    # Xem siêu dữ liệu của một tệp
    stat report.txt

### Trên Windows PowerShell

    # In thư mục làm việc hiện tại
    Get-Location

    # Liệt kê các mục trong thư mục hiện tại
    Get-ChildItem

    # Chuyển đến thư mục con
    Set-Location .\Documents

    # Chuyển lên thư mục cha
    Set-Location ..

    # Phân giải đường dẫn thành đường dẫn đầy đủ
    Resolve-Path ..\shared\report.txt

    # Xem thông tin của một mục
    Get-Item .\report.txt

Kết quả của Resolve-Path thường yêu cầu đường dẫn đích đã tồn tại. Nếu cần chuẩn hóa một đường dẫn chưa tồn tại, phải dùng API hoặc cách xử lý phù hợp với ngôn ngữ và môi trường.

### Ví dụ về lỗi do CWD

Giả sử dự án có cấu trúc:

    learning-app/
    ├── data/
    │   └── input.csv
    └── src/
        └── main.py

Chương trình mở data/input.csv. Nếu tiến trình được khởi chạy với CWD là learning-app, đường dẫn trỏ đến tệp hiện có. Nếu CWD là learning-app/src, chương trình sẽ tìm learning-app/src/data/input.csv và có thể báo không tìm thấy tệp.

Một cách xử lý là quy định rõ thư mục làm việc khi khởi chạy chương trình. Một cách khác là xây dựng đường dẫn từ vị trí dự án đã được xác định rõ trong ứng dụng. Lựa chọn phù hợp tùy vào mục tiêu triển khai; điều quan trọng là phải biết API đang diễn giải đường dẫn tương đối dựa trên thư mục nào.

## 11. Đường dẫn trong máy ảo, container và hệ thống phân tán

Đường dẫn là một phần của không gian tên mà một tiến trình nhìn thấy. Trong máy ảo, hệ điều hành khách có thể tổ chức hệ thống tệp riêng, với các volume và điểm gắn kết của nó. Một đường dẫn tồn tại trên máy chủ không nhất thiết tồn tại trong máy ảo.

Container thường sử dụng các cơ chế của hệ điều hành để cung cấp một cây thư mục gốc và không gian tên tệp riêng cho tiến trình bên trong container. Ví dụ, chương trình trong container có thể nhìn thấy /app/data/input.csv dù dữ liệu thực tế được lưu trong một thư mục trên máy chủ và được gắn vào container. Vì vậy, cần phân biệt đường dẫn nhìn từ bên trong container với đường dẫn trên máy chủ.

Trong hệ thống phân tán, dữ liệu có thể được cung cấp qua hệ thống tệp mạng hoặc dịch vụ lưu trữ từ xa. Một đường dẫn mạng có thể cho phép nhiều máy truy cập cùng một dữ liệu, nhưng độ trễ, quyền truy cập, khả năng kết nối và quy tắc nhất quán có thể khác so với đĩa cục bộ. Một số hệ thống phân tán còn cung cấp giao diện dạng đối tượng hoặc URI thay vì mô hình thư mục tệp truyền thống.

Những khác biệt này có ý nghĩa khi triển khai phần mềm: chương trình cần biết dữ liệu nằm trong không gian tên nào, cách gắn kết được cấu hình ra sao và tiến trình có quyền truy cập ở môi trường thực thi hay không.

## 12. Những nhầm lẫn thường gặp

- **Đường dẫn tương đối không mặc nhiên tính từ thư mục chứa mã nguồn.** Thông thường nó được tính từ CWD của tiến trình hoặc thư mục tham chiếu mà API quy định.
- **Đổi phần mở rộng không chuyển đổi định dạng nội dung.** Đổi tên file.txt thành file.pdf không tạo ra tài liệu PDF hợp lệ.
- **Đường dẫn tuyệt đối vẫn phụ thuộc môi trường.** /home/mai/file.txt hoặc C:\Users\Mai\file.txt có thể không tồn tại trên máy khác.
- **Ký hiệu ~ thường do shell mở rộng.** Không phải mọi chương trình hoặc API đều tự hiểu ~ là thư mục home.
- **Tên tệp có thể phân biệt chữ hoa và chữ thường.** Không nên giả định quy tắc của máy phát triển giống máy triển khai.
- **Có quyền đọc tệp chưa chắc đã truy cập được tệp.** Tiến trình còn cần quyền đi qua các thư mục cha và quyền phù hợp trên các thành phần liên quan.
- **Đường dẫn hiển thị trong container có thể khác đường dẫn trên máy chủ.** Cần xác định góc nhìn của tiến trình khi chẩn đoán lỗi.

## 13. Tự kiểm tra

1. Hệ thống tệp quản lý những loại thông tin và thao tác nào ngoài nội dung byte của tệp?
2. Với thư mục làm việc hiện tại là /home/mai/projects/app, đường dẫn tương đối ../data/input.csv được diễn giải thành đường dẫn tuyệt đối nào?
3. Vì sao đường dẫn /home/mai/report.txt là tuyệt đối nhưng vẫn có thể không dùng được trên một máy khác?
4. Trên Windows, C:Logs\app.log khác C:\Logs\app.log ở điểm nào?
5. Vì sao một tiến trình có thể gặp lỗi truy cập dù tệp đích tồn tại và đường dẫn được viết đúng?
6. Một tệp được gắn vào container tại /app/data/input.csv. Vì sao không thể mặc định dùng chính đường dẫn đó để tìm tệp từ máy chủ?

Khi trả lời được các câu hỏi này, người học có thể đọc cấu trúc thư mục, phân biệt đường dẫn tuyệt đối và tương đối, dự đoán kết quả phân giải đường dẫn và xác định những yếu tố cần kiểm tra khi chương trình không truy cập được tệp.
