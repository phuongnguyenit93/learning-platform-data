# Kiểm tra ứng dụng trên máy không có môi trường phát triển

> **Trọng tâm bài học:** xác minh bản phân phối theo hợp đồng môi trường đích, thay vì lấy thành công trong IDE làm bằng chứng thay thế. **Nguyên tắc cốt lõi:** mỗi kết luận phải truy về đúng artifact, hồ sơ và bằng chứng; thiếu chứng cứ thì giữ trạng thái chưa xác minh, đồng thời bảo toàn dữ liệu người dùng.

## Mục tiêu học tập

- Phân biệt cam kết không cần công cụ phát triển với cam kết không cần Python cài riêng.
- Thiết kế hồ sơ máy sạch và ma trận ca kiểm tra bao phủ luồng chính, đường dẫn, quyền và dữ liệu cũ.
- Đối chiếu đầu vào, kỳ vọng và bằng chứng tổng hợp để phân loại từng ca đúng phạm vi.
- Phát hiện phụ thuộc bị che giấu và đề xuất loại bằng chứng cần bổ sung mà không dò máy thật.
- Lập biên bản nghiệm thu mô phỏng có truy vết artifact, giới hạn kết luận và tiêu chí bảo toàn dữ liệu.

Một ứng dụng Python chạy được trong IDE chưa chứng minh rằng người dùng có thể dùng bản phát hành. Máy phát triển thường có sẵn trình thông dịch, thư viện, biến môi trường, mã nguồn và dữ liệu mẫu. Những thứ đó có thể vô tình che lỗi của gói phân phối.

Bài học này tập trung vào câu hỏi: **chỉ với những gì nhà phát hành cam kết cung cấp, một người dùng bình thường có hoàn thành được công việc không?** Đây là bước xác minh sản phẩm nhận được, khác với kiểm thử hàm trong mã nguồn hay xác nhận quá trình đóng gói kết thúc không báo lỗi.

> Phạm vi thực hành: chỉ phân tích hồ sơ máy và bằng chứng tổng hợp, ngoại tuyến, do nhóm sở hữu. Tất cả tên ứng dụng, phiên bản sản phẩm, đường dẫn và kết quả trong tình huống đều là giả định học tập. Không thăm dò máy hiện tại; không thực thi ứng dụng, dựng bản, cài đặt, phát hành, truy cập dịch vụ hay thay đổi cơ chế bảo vệ. “Kỳ vọng” không phải là kết quả đã quan sát trên máy thật.

Sau bài học, người học có thể xác định hợp đồng môi trường đích, thiết kế ma trận kiểm tra, nhận ra phụ thuộc bị che giấu, bảo vệ dữ liệu người dùng và đưa ra kết luận đúng mức từ bằng chứng.

## 1. Hiểu đúng “máy không có môi trường phát triển”

### 1.1. Sạch theo hợp đồng, không phải trống hoàn toàn

Một máy đích vẫn có hệ điều hành, thư viện hệ thống, chính sách bảo mật và tài khoản người dùng. “Sạch” nghĩa là không dựa vào các thành phần ngoài hợp đồng phát hành, chẳng hạn IDE, compiler, checkout mã nguồn, môi trường ảo của lập trình viên, bộ nhớ đệm phụ thuộc hoặc bí mật phát triển.

Cần tách hai cam kết:

| Cam kết | Điều kiện cần xác minh trong hồ sơ máy | Kết luận không được suy diễn |
|---|---|---|
| Không cần công cụ phát triển | Không có IDE, mã nguồn, compiler và cấu hình phát triển | Không đồng nghĩa với không cần Python |
| Không cần Python cài riêng | Gói ứng dụng tự cung cấp phần chạy Python cần thiết | Không đồng nghĩa với chạy trên mọi hệ điều hành và CPU |

Một môi trường ảo mới trên máy lập trình chỉ giải quyết một phần vấn đề. Nó vẫn sử dụng Python nền và có thể dùng chung thư viện hệ thống, tài khoản, quyền, thư mục làm việc hoặc dịch vụ với máy đó. Tài liệu Python 3.13 cũng coi môi trường `venv` là thứ cần tái tạo, không phải thư mục có thể tùy ý di chuyển để phân phối. Vì vậy, sao chép `.venv` không thay thế được hợp đồng cài đặt hay gói ứng dụng độc lập. [Tài liệu Python 3.13 về venv](https://docs.python.org/3.13/library/venv.html).

### 1.2. Loại sản phẩm quyết định điều phải kiểm tra

| Hình thức phân phối | Máy người nhận được giả định có gì? | Trọng tâm xác minh |
|---|---|---|
| Wheel cho ứng dụng CLI | Python được hỗ trợ và cơ chế nhận phụ thuộc đã công bố | Phiên bản Python, phụ thuộc đầy đủ, điểm vào CLI, không dùng mã nguồn của người viết |
| Bundle ứng dụng độc lập | Hệ điều hành, kiến trúc CPU và thành phần hệ thống đã công bố | Có đủ runtime, module, tài nguyên; không gọi Python hay công cụ ngoài hợp đồng |
| Trình cài đặt | Điều kiện tiên quyết, quyền và chính sách cài đặt đã công bố | Trải nghiệm tiếp nhận, đặt tệp, nâng cấp, gỡ bỏ và bảo toàn dữ liệu |
| Ứng dụng web dùng từ trình duyệt | Trình duyệt và điều kiện truy cập đã công bố | Luồng người dùng phía trình duyệt; không nhầm với xác minh máy chủ Python |
| Dịch vụ Python tự vận hành | Runtime, cấu hình và dịch vụ ngoài được khai báo | Máy chủ WSGI/ASGI, cơ sở dữ liệu, worker nền là các thành phần riêng cần bằng chứng riêng |

Ví dụ, không thể kết luận gói web tự vận hành đã đầy đủ chỉ vì một trang HTML mở được. Ngược lại, người chỉ dùng trình duyệt không cần nhận một môi trường phát triển Python.

Wheel mang các thẻ tương thích theo cấu trúc `{python tag}-{abi tag}-{platform tag}`. Thẻ mô tả tính tương thích của gói, không phải chứng nhận toàn bộ ứng dụng hoạt động. `Requires-Python` khai báo phiên bản Python tương thích, còn `Requires-Dist` mô tả phụ thuộc phân phối. Khi đánh giá nhánh wheel, phải đối chiếu cả metadata và hợp đồng sản phẩm, không chỉ thấy hậu tố `.whl` rồi coi là ứng dụng độc lập. [PyPA: thẻ tương thích nền tảng](https://packaging.python.org/en/latest/specifications/platform-compatibility-tags/), [PyPA: metadata phụ thuộc và Python](https://packaging.python.org/en/latest/specifications/core-metadata/#requires-python).

Với một ví dụ công cụ cụ thể, tài liệu PyInstaller 6.11.1 mô tả bundle có chứa trình thông dịch Python; đầu ra gắn với nền tảng đích. Tài liệu cũng lưu ý rằng một số import động và tệp dữ liệu cần được khai báo thêm, và không phải mọi thư viện hệ thống Linux đều được gom vào gói. Điều này giải thích vì sao “đã đóng gói” vẫn cần kiểm tra trên hồ sơ máy đích. Đây không phải hướng dẫn dựng bundle hay khuyến nghị phiên bản công cụ. [PyInstaller 6.11.1: nguyên lý hoạt động](https://pyinstaller.org/en/v6.11.1/operating-mode.html).

## 2. Tình huống học tập: ứng dụng Sổ Mẫu

### 2.1. Hợp đồng giả định của bản phát hành

Nhóm sở hữu ứng dụng CLI ngoại tuyến **Sổ Mẫu 1.4.0**, dùng để đọc danh sách hàng mẫu, lưu một phiếu trong cơ sở dữ liệu cục bộ và xuất báo cáo văn bản. Hợp đồng học tập được chốt như sau:

- Gói nhận: một bundle dạng thư mục có mã định danh `SM-140-W64-A`. Phải nhận toàn bộ thư mục, không chỉ một tệp chạy bên trong.
- Môi trường đích: Windows 11, CPU x64, tài khoản thường, không có Python cài riêng, IDE, compiler hoặc mã nguồn dự án. Đây là phạm vi giả định của sản phẩm, không phải tuyên bố hỗ trợ từ công cụ đóng gói.
- Chức năng cốt lõi làm việc ngoại tuyến. Không có API, worker nền hoặc cơ sở dữ liệu mạng trong bài này.
- Thư mục ứng dụng chỉ cần đọc; dữ liệu cá nhân, cấu hình và báo cáo thuộc vùng riêng của người dùng giả lập.
- Đường dẫn có khoảng trắng và tiếng Việt phải được hỗ trợ. Chức năng không được phụ thuộc vào thư mục làm việc hiện hành.
- Mẫu báo cáo là tài nguyên đi cùng ứng dụng. Thiếu mẫu phải được phát hiện rõ ràng, không được tạo một báo cáo rỗng rồi báo thành công.
- Dữ liệu sai bị từ chối trước khi ghi phiếu. Không tự sửa tệp đầu vào, không ghi đè báo cáo có sẵn nếu chưa có sự đồng ý.
- Nâng cấp từ Sổ Mẫu 1.3.0 phải giữ được phiếu đã lưu và tùy chọn của người dùng. Gỡ ứng dụng không tự động xóa dữ liệu cá nhân.

Các yêu cầu trên là tiêu chí đánh giá trong tình huống. Chúng không mô tả một chương trình đã được tạo hoặc kiểm thử.

### 2.2. Dữ liệu nhỏ, vô hại và có đáp án xác định

Nội dung CSV giả định mang nhãn `INPUT-A`, mã hóa UTF-8:

```csv
item,quantity,unit_price_vnd
Bút mẫu,2,12000
Sổ mẫu,3,18000
```

Kết quả nghiệp vụ kỳ vọng:

- Có hai dòng hàng, tổng số lượng là `2 + 3 = 5`.
- Thành tiền lần lượt là `24 000` và `54 000` VND.
- Tổng là `78 000` VND, được biểu diễn bằng số nguyên `78000` trong hồ sơ đối chiếu.
- Tên hàng giữ nguyên dấu tiếng Việt. Tệp nguồn không thay đổi.
- Một lần tiếp nhận thành công tạo một phiếu gồm hai dòng, không phải hai phiếu.

Biến thể `INPUT-B` giống `INPUT-A` nhưng trường số lượng của dòng Sổ mẫu là chuỗi `ba`. Theo hợp đồng giả định, toàn bộ phiếu phải bị từ chối: không lưu riêng dòng Bút mẫu, không tạo báo cáo mới, nêu được dòng và trường sai. Mẫu dữ liệu này chỉ kiểm tra xử lý lỗi thông thường; không chứa nội dung gây hại.

### 2.3. Tách các vùng tệp theo mục đích

Sơ đồ sau là mô hình logic, không phải cấu trúc thư mục đã tồn tại:

```text
APP-RO       : chương trình và mẫu báo cáo, chỉ đọc
USER-A       : cấu hình, cơ sở dữ liệu và báo cáo của tài khoản mẫu A
USER-B       : vùng riêng của tài khoản mẫu B
FIXTURES     : INPUT-A, INPUT-B và bản sao dữ liệu giả lập cũ
EVIDENCE     : hồ sơ, nội dung kết quả và ghi chú tổng hợp đã khử thông tin riêng
```

Ứng dụng không nên coi thư mục chứa chương trình, thư mục hiện hành và thư mục dữ liệu người dùng là một. Nếu đổi thư mục hiện hành mà ứng dụng mất mẫu báo cáo, đó là dấu hiệu tài nguyên có thể đang được tìm theo sai gốc đường dẫn. Nếu chỉ tài khoản quản trị mới ghi được cơ sở dữ liệu, cần xem lại vị trí lưu và hợp đồng quyền, không mặc định yêu cầu mọi người chạy với quyền cao.

## 3. Thiết kế hồ sơ máy tiêu dùng sạch

### 3.1. Hồ sơ phải mô tả cả thứ có lẫn thứ không có

Trong bài, hồ sơ là văn bản tổng hợp có chủ sở hữu rõ ràng, không lấy bằng cách dò máy. Các thuộc tính cần ghi gồm hệ điều hành và bản phát hành, CPU, runtime được phép có, quyền tài khoản, tài nguyên đi kèm, thư mục hiện hành, đường dẫn dữ liệu, kết nối, trạng thái dữ liệu ban đầu và chính sách bảo vệ.

Không cần xóa Python, đổi `PATH` hay gỡ IDE trên máy cá nhân để “tạo máy sạch”. Người học chỉ đối chiếu hồ sơ đã được cấp. Khi một dự án thực tế cần phép thử có thực thi, đó là một công việc khác phải được cho phép và có môi trường dùng riêng; bài này không tiến hành bước đó.

| Hồ sơ tổng hợp | Thay đổi so với hợp đồng chuẩn | Câu hỏi đánh giá |
|---|---|---|
| `CLEAN-A` | Đúng hợp đồng, dữ liệu rỗng, nhận đủ bundle | Người dùng lần đầu có hoàn tất luồng chính không? |
| `PATH-B` | Như A, nhưng thư mục làm việc khác `APP-RO`; đường dẫn dữ liệu có khoảng trắng và tiếng Việt | Có phụ thuộc vào vị trí mở ứng dụng hoặc lỗi xử lý đường dẫn không? |
| `DATA-C` | Như A, có bản sao dữ liệu giả lập 1.3.0 với một phiếu hai dòng tổng 78000 | Nâng cấp có giữ dữ liệu và cấu hình không? |
| `LIMIT-D` | Như A, nhưng vùng xuất báo cáo được mô tả là không được phép ghi | Ứng dụng có báo lỗi rõ và giữ nguyên trạng thái không? |
| `USER-E` | Như A, có hai tài khoản mẫu với hai vùng dữ liệu riêng | Dữ liệu tài khoản này có bị lẫn sang tài khoản kia không? |
| `OUT-F` | Nhận bundle Windows x64 nhưng hồ sơ là Linux x86_64 | Có nhận diện đây là ngoài phạm vi hỗ trợ không? |

`OUT-F` là đối chứng về tính tương thích trên giấy, không phải yêu cầu thử chạy sai gói. Không tính trường hợp này là lỗi chức năng của Windows, cũng không dùng nó để tuyên bố hỗ trợ Linux.

### 3.2. Tránh nhiễm trạng thái giữa các ca

Một ca thử không nên vô tình thừa hưởng cấu hình hoặc dữ liệu của ca trước. Trong hồ sơ học tập, mỗi ca mang một mã trạng thái đầu vào: `EMPTY`, `OLD-130` hoặc `AFTER-IMPORT-A`. Chỉ dùng trạng thái có chủ ý; không coi mọi ca đều bắt đầu từ máy sạch nếu một ca đã giả định có dữ liệu nâng cấp.

Nếu hai hồ sơ vừa đổi hệ điều hành, vừa đổi quyền, vừa đổi dữ liệu, sự khác biệt kết quả khó giải thích. Nên có một hồ sơ chuẩn rồi thay đổi từng yếu tố có ý nghĩa. Sau đó bổ sung tổ hợp có rủi ro cao, chẳng hạn dữ liệu cũ nằm trong đường dẫn tiếng Việt dưới tài khoản thường. Không cần kiểm tra mọi tích Descartes; cần nói rõ tổ hợp nào được bao phủ và tổ hợp nào còn thiếu bằng chứng.

## 4. Ma trận kiểm tra từ tiếp nhận đến bảo toàn dữ liệu

Mỗi ca cần có đầu vào, trạng thái ban đầu, kỳ vọng và loại bằng chứng đủ để kết luận. Bảng dưới là **kế hoạch đối chiếu**, chưa phải nhật ký thử nghiệm:

| Mã | Hồ sơ và trạng thái đầu | Ý định kiểm tra | Kỳ vọng của Sổ Mẫu | Bằng chứng cần có |
|---|---|---|---|---|
| `T01` | CLEAN-A, EMPTY | Nhận đúng sản phẩm | Mã bản, nền tảng và danh mục tệp khớp hồ sơ phát hành; không thiếu tài nguyên | Manifest mẫu và biên bản đối chiếu đúng artifact |
| `T02` | CLEAN-A, EMPTY | Khả năng tiếp cận | Trợ giúp và phiên bản hiển thị được, không cần IDE hoặc Python ngoài gói | Bản ghi phiên bản, nội dung trợ giúp, nguồn gốc bản ghi |
| `T03` | CLEAN-A, EMPTY, INPUT-A | Hoàn tất công việc chính | Một phiếu, hai dòng, tổng số lượng 5, tổng 78000; báo cáo có tiếng Việt đúng | Đầu vào, bản ghi kết quả, phần dữ liệu liên quan trước/sau |
| `T04` | PATH-B, EMPTY, INPUT-A | Đường dẫn và tài nguyên | Kết quả nghiệp vụ như T03; mẫu được tìm thấy dù thư mục hiện hành khác | Hồ sơ đường dẫn và báo cáo mẫu |
| `T05` | CLEAN-A, EMPTY, INPUT-B | Lỗi dữ liệu | Chỉ rõ số lượng không hợp lệ; không ghi phiếu và không tạo báo cáo | Nội dung lỗi, trạng thái dữ liệu trước/sau |
| `T06` | LIMIT-D, AFTER-IMPORT-A | Lỗi ghi báo cáo | Báo không thể ghi; giữ phiếu hiện có; không báo đã xuất thành công | Nội dung lỗi và bằng chứng dữ liệu không đổi |
| `T07` | CLEAN-A, AFTER-IMPORT-A | Tính bền vững | Hồ sơ mở lại vẫn có đúng phiếu đã lưu; không tự nhập lại và tạo trùng | Hai bản đối chiếu trạng thái nối với cùng ca |
| `T08` | DATA-C, OLD-130 | Nâng cấp | Một phiếu cũ còn nguyên hai dòng tổng 78000; giữ tùy chọn; không nhân đôi | Bản sao trước nâng cấp, hồ sơ sau nâng cấp, đối chiếu nội dung |
| `T09` | USER-E, EMPTY ở B | Cách ly dữ liệu | B không thấy phiếu của A; xuất ở B không ghi vào vùng A | Hồ sơ A/B và bản ghi quyền sở hữu dữ liệu mẫu |
| `T10` | CLEAN-A, có báo cáo mẫu cũ | Không ghi đè ngoài ý muốn | Giữ báo cáo cũ nếu chưa được phép thay thế | Nội dung trước/sau và quyết định người dùng giả lập |
| `T11` | DATA-C, dữ liệu đã được giữ | Gỡ phần ứng dụng | Dữ liệu và bản sao lưu vẫn tồn tại theo hợp đồng, không xóa vùng người dùng | Danh mục logic phần bị bỏ và phần được giữ |

Không dừng ở `T02`: hiển thị phiên bản chỉ chứng minh một nhánh khởi động. Nó không bao phủ parser CSV, mẫu báo cáo, cơ sở dữ liệu hoặc thao tác lưu. Ngược lại, một ảnh chụp báo cáo đúng tổng không chứng minh tài liệu nguồn còn nguyên hay dữ liệu được giữ sau khi mở lại.

Với ứng dụng có nhánh API hoặc worker nền, cần thêm ca riêng cho các thành phần đó. Chỉ dùng hồ sơ dịch vụ giả lập và phản hồi lành tính được sở hữu; không gọi API thật để lấp ô trống. Nếu hợp đồng yêu cầu dịch vụ bên ngoài, tình trạng ngoại tuyến phải được đánh giá như một chế độ được xác định, không tự mặc định mọi ứng dụng đều phải hoạt động đầy đủ khi mất mạng.

## 5. Phân biệt kỳ vọng, bằng chứng và kết luận

### 5.1. Ba tầng thông tin không được trộn lẫn

1. **Kỳ vọng:** điều hợp đồng yêu cầu, như tổng 78000 và nguồn không đổi.
2. **Bằng chứng:** nội dung được cấp để đánh giá một ca cụ thể, kèm nguồn gốc và mức độ tin cậy.
3. **Kết luận:** so sánh bằng chứng với kỳ vọng, đồng thời giới hạn phạm vi khẳng định.

Quy ước trạng thái học tập:

- `CHƯA_CÓ_BẰNG_CHỨNG`: mới có kế hoạch hoặc thiếu chứng cứ cần thiết.
- `ĐẠT_MÔ_PHỎNG`: các chứng cứ tổng hợp của ca phù hợp kỳ vọng, chỉ trong mô hình.
- `KHÔNG_ĐẠT_MÔ_PHỎNG`: có chứng cứ tổng hợp trái với kỳ vọng.
- `BỊ_CHẶN`: chưa thể đánh giá hợp lệ, chẳng hạn không xác định được artifact hoặc chính sách không cho phép tiếp tục.
- `NGOÀI_PHẠM_VI`: hồ sơ không nằm trong hợp đồng; phải ghi lý do, không cộng thành đạt.

Không đổi `ĐẠT_MÔ_PHỎNG` thành “đã chạy thành công trên máy sạch”. Trong bài không có lần chạy thật nào để đưa ra câu đó.

Sơ đồ quyết định sau chỉ mô tả việc đọc hồ sơ và bằng chứng ngoại tuyến, không có bước chạy ứng dụng:

```mermaid
flowchart TD
    A["Hợp đồng và mã artifact"] --> B["Đối chiếu hồ sơ máy tổng hợp"]
    B --> C{"Hồ sơ trong phạm vi hỗ trợ?"}
    C -->|Không| D["Ghi NGOÀI_PHẠM_VI và lý do"]
    C -->|Có| E["Gắn ca với đầu vào và trạng thái ban đầu"]
    E --> F{"Bằng chứng đủ và đúng artifact?"}
    F -->|Không| G["Ghi CHƯA_CÓ_BẰNG_CHỨNG hoặc BỊ_CHẶN"]
    F -->|Có| H{"Bằng chứng khớp kỳ vọng?"}
    H -->|Không| I["Ghi KHÔNG_ĐẠT_MÔ_PHỎNG"]
    H -->|Có| J["Ghi ĐẠT_MÔ_PHỎNG"]
    D --> K["Tổng hợp kết luận có giới hạn"]
    G --> K
    I --> K
    J --> K
```

### 5.2. Mẫu biên bản tổng hợp

Đây là dữ liệu minh họa để đọc, không phải tệp cấu hình hay đầu ra từ phần mềm:

```json
{
  "evidence_kind": "synthetic_offline",
  "case_id": "T03",
  "artifact_id": "SM-140-W64-A",
  "profile_id": "CLEAN-A",
  "input_id": "INPUT-A",
  "initial_state": "EMPTY",
  "expected": {
    "receipts": 1,
    "lines": 2,
    "quantity_total": 5,
    "total_vnd": 78000,
    "input_unchanged": true
  },
  "supplied_synthetic_observation": {
    "receipts": 1,
    "lines": 2,
    "quantity_total": 5,
    "total_vnd": 78000,
    "input_unchanged": true,
    "vietnamese_text_preserved": true
  },
  "assessment": "DAT_MO_PHONG",
  "live_execution": false
}
```

Những giá trị trong `supplied_synthetic_observation` là dữ kiện hư cấu được cung cấp, không phải phép đo vừa thực hiện. Khi chưa được cấp bản ghi trước/sau, không được tự điền `input_unchanged: true` chỉ vì ứng dụng hứa không sửa nguồn.

Một bộ bằng chứng có ích còn cần xác định ai tạo hồ sơ, artifact nào được xét, ca nào dùng dữ liệu nào và kết quả có bị cắt thiếu không. Ở dự án thực tế, định danh bất biến hoặc digest đối chiếu từ nguồn phát hành đáng tin giúp tránh nhầm artifact; bản thân digest không chứng minh nhà phát hành đáng tin hoặc chương trình không có lỗi. Trong bài này chỉ dùng mã artifact học tập, không bịa giá trị băm như thể đã đo tệp thật.

### 5.3. Ví dụ chẩn đoán từ chứng cứ chưa đầy đủ

Giả sử được cấp hai mẩu bằng chứng tổng hợp:

| Mẩu | Nội dung giả định | Kết luận có thể đưa ra |
|---|---|---|
| `E-A` | T03 trên CLEAN-A có tổng 78000 và đủ bản ghi dữ liệu trước/sau | T03 đạt mô phỏng trong hồ sơ này |
| `E-B` | T04 trên PATH-B báo “Không tìm thấy mẫu báo cáo”; không có báo cáo được tạo | T04 không đạt mô phỏng; chưa đủ điều kiện chấp nhận artifact |

Giả thuyết hợp lý là việc tìm tài nguyên phụ thuộc thư mục hiện hành. Tuy nhiên, đó vẫn là **giả thuyết**, vì thiếu tệp trong bundle hoặc sai tên tài nguyên cũng có thể gây biểu hiện gần giống. Bước phân tích tiếp theo trong bài là yêu cầu manifest và bản mô tả cách định vị tài nguyên đã được phép cung cấp, không dò ổ đĩa hay mở tệp riêng của người dùng.

Việc T03 đạt không bù cho T04 lỗi: hợp đồng đã yêu cầu hỗ trợ đường dẫn và thư mục làm việc độc lập. Cũng không được ghi T05 đến T11 đạt vì “các ca tương tự chắc sẽ ổn”.

## 6. Bảo vệ dữ liệu và không làm sai lệch môi trường

### 6.1. Dữ liệu kiểm tra phải thật sự thuộc phạm vi được phép

Chỉ dùng phiếu mẫu, tài khoản mẫu và bản sao dữ liệu tổng hợp do nhóm sở hữu. Không lấy tệp từ Documents, trình duyệt, kho khóa, cơ sở dữ liệu đang dùng hay tài khoản khách hàng để “kiểm tra nhanh”. Không ghi tên thật, token, đường dẫn home thật hoặc nội dung cá nhân vào bằng chứng.

Mỗi ca thay đổi dữ liệu cần có trạng thái trước/sau và quy tắc giữ lại. Ví dụ, T08 dùng bản sao `OLD-130`, không dùng cơ sở dữ liệu đang phục vụ công việc. Điều cần bảo toàn là nội dung nghiệp vụ, quan hệ dữ liệu và tùy chọn đã cam kết. Không đòi tệp cơ sở dữ liệu sau migration phải giống từng byte với tệp cũ nếu cấu trúc đã thay đổi hợp lệ.

Không mặc định hạ phiên bản chương trình sẽ khôi phục được dữ liệu đã nâng cấu trúc. Nếu chưa có chính sách tương thích ngược, ghi là chưa có bằng chứng về khả năng quay lui. Phương án bảo toàn phải dựa vào bản sao dữ liệu thích hợp, không dựa vào việc chép đè chương trình cũ lên bản mới.

### 6.2. Không “sửa máy sạch” để làm kết quả đẹp hơn

Các hành động sau làm mất ý nghĩa kiểm tra hoặc tăng rủi ro:

- Chép thêm DLL, module hoặc mẫu báo cáo từ máy phát triển mà không ghi nhận thay đổi artifact.
- Cho thêm thư mục mã nguồn vào đường tìm kiếm rồi dùng kết quả đó chứng minh gói độc lập.
- Cấp quyền quản trị, nới quyền toàn bộ thư mục hoặc tắt cơ chế bảo vệ chỉ để ứng dụng mở được.
- Dùng dữ liệu thật, ghi đè cấu hình đang dùng hoặc xóa cả vùng dữ liệu để đưa ca về trạng thái ban đầu.
- Xem một thành công sau can thiệp như bằng chứng cho artifact ban đầu.

Nếu một hồ sơ có cảnh báo tin cậy hoặc ứng dụng bị chính sách chặn, ghi nhận trạng thái và dừng đánh giá phần chưa có bằng chứng. Không hướng dẫn vượt cảnh báo. Chẳng hạn Apple mô tả Gatekeeper, chữ ký Developer ID và notarization là các lớp kiểm tra cho phần mềm ngoài App Store; khả năng mở ứng dụng không thể tách khỏi chính sách này. Hồ sơ macOS cần ghi rõ trạng thái đó, nhưng bài không thao tác tạo ngoại lệ hay thay đổi cài đặt. [Apple: mở ứng dụng an toàn trên Mac](https://support.apple.com/en-us/102445).

Đóng gói thiếu là vấn đề cần sửa ở sản phẩm rồi đánh giá lại artifact mới, không phải yêu cầu người tiêu dùng cài thêm cả bộ công cụ phát triển. Nếu thành phần ngoài thực sự bắt buộc, nhóm phải quyết định công bố nó như một điều kiện tiên quyết, với phạm vi hỗ trợ và trải nghiệm rõ ràng. Không lặng lẽ đổi hợp đồng sau khi thấy ca không đạt.

## 7. Tổng hợp kết quả và ra quyết định đúng phạm vi

Biên bản kết luận nên trả lời được bốn câu hỏi:

1. **Đã xét cái gì?** Định danh artifact, bản ứng dụng, hình thức phân phối và hợp đồng môi trường.
2. **Dựa trên gì?** Danh sách hồ sơ, dữ liệu, ca kiểm tra và nguồn gốc bằng chứng.
3. **Còn rủi ro nào?** Ca không đạt, bị chặn, ngoài phạm vi hoặc thiếu chứng cứ.
4. **Được phép khẳng định đến đâu?** Kết luận mô phỏng hay kết quả từ một phép thử thực tế được xác nhận riêng.

Với riêng hai mẩu E-A và E-B, kết luận phù hợp là:

> Trong bộ hồ sơ tổng hợp ngoại tuyến, T03 phù hợp hợp đồng của Sổ Mẫu 1.4.0 trên CLEAN-A. T04 không phù hợp vì không tìm thấy mẫu báo cáo trên PATH-B. Chưa có đủ bằng chứng cho các ca còn lại. Artifact SM-140-W64-A chưa đáp ứng điều kiện chấp nhận của tình huống; không có kết quả kiểm thử máy thật và không có quyết định phát hành thực tế.

Nếu sau này hồ sơ mô phỏng được bổ sung đủ và mọi ca bắt buộc đều đạt, kết luận vẫn chỉ là đạt mô phỏng. Sự thay đổi nhãn bằng chứng không thể được thực hiện bằng cách viết lại câu kết luận.

Khi khắc phục một lỗi làm thay đổi gói, cần mã artifact mới và bằng chứng gắn với mã đó. Không gộp kết quả T03 của gói cũ với T04 của gói mới rồi tuyên bố một gói duy nhất đã đạt toàn bộ. Trường hợp tái sử dụng bằng chứng phải có lý do truy vết rõ ràng, không chỉ dựa vào tên phiên bản hiển thị giống nhau.

## Sản phẩm mẫu: biên bản nghiệm thu mô phỏng hoàn chỉnh

**Bối cảnh và đầu vào:** người đánh giá nhận hợp đồng Sổ Mẫu 1.4.0, ma trận T01–T11, hồ sơ CLEAN-A/PATH-B/OUT-F và mã artifact `SM-140-W64-A`. Bộ dữ kiện do nhóm sở hữu cấp cho ví dụ gồm JSON tổng hợp ở mục 5.2, E-A và E-B ở mục 5.3. Trong mô hình này, E-A còn xác nhận tên tiếng Việt được giữ và bản báo cáo có hai dòng đúng các giá trị của INPUT-A; E-B ghi thư mục hiện hành khác APP-RO và lỗi không tìm thấy mẫu. Không có chứng cứ cho các ca còn lại. Những bổ sung này là dữ kiện hư cấu của bài, không phải kết quả thu thập từ máy.

**Luồng đầu-cuối:** chốt hợp đồng và mã artifact → đọc hồ sơ đích → gắn dữ kiện với ca và trạng thái đầu → đối chiếu từng điều kiện của ca → ghi phần thiếu → tạo biên bản dưới đây. Sản phẩm cần bàn giao ở bài này là biên bản đánh giá bằng chứng, không phải bundle được dựng hoặc phần mềm được thực thi.

| Trường của biên bản | Nội dung đã hoàn thiện cho tình huống |
|---|---|
| Phạm vi và xuất xứ | Bằng chứng tổng hợp ngoại tuyến do nhóm học tập sở hữu; không dùng dữ liệu cá nhân, không có phép thử trực tiếp |
| Đối tượng xét | Sổ Mẫu 1.4.0; bundle thư mục `SM-140-W64-A`; Windows 11 x64; tài khoản thường; không có Python cài riêng hay bộ công cụ phát triển theo hồ sơ |
| T03: CLEAN-A, EMPTY, INPUT-A | `ĐẠT_MÔ_PHỎNG`: JSON mục 5.2 và E-A mô tả một phiếu, hai dòng, số lượng 5, tổng 78000, tiếng Việt đúng và nguồn không đổi |
| T04: PATH-B, EMPTY, INPUT-A | `KHÔNG_ĐẠT_MÔ_PHỎNG`: E-B mô tả không tìm thấy mẫu và không có báo cáo; chưa đáp ứng cam kết độc lập thư mục hiện hành |
| T01, T02, T05–T11 | `CHƯA_CÓ_BẰNG_CHỨNG`: chưa được cấp chứng cứ riêng đủ cho từng ca; không dùng thành công của T03 để điền thay |
| OUT-F | `NGOÀI_PHẠM_VI`: hồ sơ Linux x86_64 không thuộc hợp đồng Windows x64; không phải một ca đạt và không thử chạy gói |
| Bảo toàn dữ liệu | T03 có dữ kiện nguồn không đổi; chưa kết luận về từ chối toàn bộ INPUT-B, nâng cấp, cách ly tài khoản, ghi đè hoặc gỡ bỏ vì thiếu chứng cứ các ca tương ứng |
| Quyết định của tình huống | Chưa chấp nhận artifact: T04 không đạt và nhiều ca bắt buộc còn thiếu bằng chứng; không có quyết định phát hành thực tế |
| Phần cần bổ sung | Manifest và mô tả định vị tài nguyên đã được phép cung cấp để phân tích T04; hồ sơ trước/sau riêng cho các ca còn thiếu. Không dò máy, cài đặt hay can thiệp chính sách để lấp chỗ trống |

**Câu kết luận bàn giao:** “SM-140-W64-A chỉ có T03 đạt mô phỏng theo bộ dữ kiện đã cấp; T04 không đạt mô phỏng và T01, T02, T05–T11 chưa có đủ bằng chứng. Artifact chưa đáp ứng điều kiện chấp nhận của bài; không có kết quả kiểm thử máy thật hoặc quyết định phát hành.”

Ba lựa chọn thiết kế của biên bản:

1. **Gắn mã artifact với từng kết luận:** tránh dùng cùng tên phiên bản để trộn bằng chứng của hai gói khác nhau; bản gói sửa phải được đánh giá riêng.
2. **Tách trạng thái từng ca:** một lỗi đường dẫn không bị che bởi tổng tiền đúng; ca chưa có chứng cứ không bị đếm nhầm thành đạt hoặc không đạt.
3. **Ghi giới hạn dữ liệu và nguồn gốc:** biết nguồn INPUT-A không đổi không chứng minh nâng cấp an toàn; nhãn tổng hợp ngoại tuyến ngăn biến bài đọc hồ sơ thành tuyên bố đã thực thi.

**Nhánh ngoại lệ:** nếu E-B không ghi được artifact nào, không gán ngay lỗi đó cho SM-140-W64-A; ghi T04 `BỊ_CHẶN` do chưa xác định đối tượng bằng chứng. Yêu cầu đúng hồ sơ đã được phép cung cấp và giữ nguyên dữ liệu hiện có. Ngay cả khi nhánh này xảy ra, artifact vẫn chưa đủ điều kiện chấp nhận vì T04 chưa được xác minh, không tự đổi thành đạt.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Dùng DEV-X không có IDE để chứng minh bundle không cần Python | Python ngoài gói và checkout có thể che phụ thuộc thiếu; hồ sơ không khớp cam kết | Đối chiếu danh sách có/không có của CLEAN-A; chỉ kết luận trong hồ sơ đúng hợp đồng |
| Thấy trợ giúp hoặc phiên bản đúng rồi cho toàn bộ ma trận đạt | Nhánh khởi động chưa bao phủ parser, tài nguyên, lưu dữ liệu và nâng cấp | Giữ T02 riêng; yêu cầu bằng chứng cho từng ca T03–T11, không suy diễn từ một màn hình |
| T04 thiếu mẫu nên chép mẫu từ máy phát triển hoặc tăng quyền | Đã đổi artifact hoặc quyền tài khoản, làm mất giá trị bằng chứng cho gói ban đầu | Ghi ca không đạt theo chứng cứ hiện có; phân tích manifest được cấp và đánh giá riêng artifact sửa, không thay đổi máy |
| Đánh dấu INPUT-B được từ chối chỉ vì có thông báo lỗi | Có thể đã ghi một phần phiếu trước khi báo lỗi, trái yêu cầu toàn bộ hoặc không ghi gì | Đối chiếu số phiếu và dòng trước/sau; nếu còn dòng Bút mẫu mới thì T05 không đạt dù thông báo đúng |
| Yêu cầu dữ liệu nâng cấp giống từng byte hoặc dùng dữ liệu đang làm việc | Migration hợp lệ có thể đổi cấu trúc; dữ liệu thật có nguy cơ bị mất hoặc lộ | Chỉ xét bản sao tổng hợp OLD-130; đối chiếu định danh, quan hệ, số phiếu, tổng và tùy chọn thay vì đồng nhất byte |
| Gộp T03 của gói cũ với T04 của gói mới thành một lần nghiệm thu | Không còn một artifact duy nhất được các chứng cứ cùng xác nhận | Tách biên bản theo mã artifact; phần tái sử dụng bằng chứng phải nêu lý do truy vết, không dựa vào tên phiên bản |
| Ghi “đã kiểm thử máy sạch” từ bảng kỳ vọng hoặc JSON tổng hợp | Nhầm kế hoạch với quan sát, rồi nâng quá mức độ tin cậy của kết luận | Ghi rõ nguồn `synthetic_offline`, trạng thái mô phỏng và phần thiếu; không tự điền kết quả chưa được cấp |

## Bài thực hành

### Đề bài

Chỉ dùng hợp đồng Sổ Mẫu, INPUT-A/INPUT-B và các dữ kiện tổng hợp dưới đây. Không thao tác trên máy hoặc tạo thêm kết quả quan sát:

1. Một hồ sơ `DEV-X` ghi “không có IDE”, nhưng có Python, checkout mã nguồn và biến tìm module trỏ vào checkout. Hồ sơ báo luồng nhập thành công. Nó có chứng minh cam kết không cần Python cài riêng không? Nêu hai vấn đề về tính độc lập.
   **Đầu ra:** một kết luận có/không, hai yếu tố gây nhiễm hồ sơ và điều kiện để hồ sơ phù hợp hợp đồng.
2. Với INPUT-B, bằng chứng tổng hợp ghi “báo lỗi ở số lượng dòng Sổ mẫu” nhưng cơ sở dữ liệu sau đó có một phiếu chứa dòng Bút mẫu. Đánh giá T05 và giải thích điều nào trong hợp đồng bị vi phạm.
   **Đầu ra:** trạng thái T05, điều kiện bị vi phạm và trạng thái dữ liệu đúng lẽ ra phải giữ nếu ban đầu EMPTY.
3. T08 được cấp bằng chứng trước nâng cấp có một phiếu hai dòng tổng 78000; sau nâng cấp cũng có hai dòng tổng 78000 nhưng không có mã phiếu, tùy chọn hay thông tin số phiếu. Có thể kết luận bảo toàn đầy đủ không? Còn thiếu gì?
   **Đầu ra:** kết luận đúng mức và danh sách tối thiểu ba thuộc tính cần bổ sung để đối chiếu trước/sau.
4. Nhóm chỉ có E-A và E-B ở mục 5.3. Viết kết luận hai câu, phân biệt phần đạt, phần không đạt và phần chưa có chứng cứ. Có được phát hành thực tế theo bài tập này không?
   **Đầu ra:** đúng hai câu kết luận, có mã artifact và giới hạn bằng chứng mô phỏng; không thêm kết quả ca chưa được cấp.
5. Người đánh giá đề xuất cho quyền quản trị và chép thêm mẫu từ máy lập trình để đổi T04 thành đạt. Vì sao cách này không chứng minh artifact ban đầu đáp ứng hợp đồng?
   **Đầu ra:** hai yếu tố bị thay đổi và một quy tắc nghiệm thu lại cho artifact đã sửa, không đề xuất can thiệp máy thật.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. Không. `DEV-X` không thỏa hồ sơ đích của bundle: đã có Python ngoài gói; mã nguồn và đường tìm module có thể che thiếu module/tài nguyên. “Không có IDE” là điều kiện yếu hơn nhiều so với hợp đồng đã chọn. Kết quả đó không được thay thế CLEAN-A.
2. T05 không đạt mô phỏng. Báo đúng lỗi chưa đủ; việc đã lưu một phần phiếu vi phạm yêu cầu từ chối toàn bộ đầu vào sai. Tổng hoặc thông báo thành công ở ca khác không bù được lỗi này.
3. Chưa thể kết luận đầy đủ. Cần biết phiếu cũ có được giữ đúng định danh và quan hệ hay không, số phiếu có bị nhân đôi không, và tùy chọn có còn nguyên không. Hai dòng cùng tổng có thể thuộc trạng thái khác với dữ liệu ban đầu.
4. Có thể viết: “T03 đạt mô phỏng trên CLEAN-A, còn T04 không đạt mô phỏng trên PATH-B do thiếu mẫu báo cáo. Các ca khác chưa có đủ bằng chứng; artifact chưa đáp ứng điều kiện chấp nhận của tình huống và không có kết quả thử máy thật.” Không có thao tác hoặc quyết định phát hành thực tế trong bài.
   Bản hai câu có định danh: “Với SM-140-W64-A, T03 đạt mô phỏng trên CLEAN-A còn T04 không đạt mô phỏng trên PATH-B vì không tìm thấy mẫu báo cáo. Các ca còn lại chưa có đủ bằng chứng nên artifact chưa được chấp nhận trong tình huống; đây không phải kết quả thử máy thật hoặc quyết định phát hành thực tế.”
5. Cả quyền tài khoản lẫn tập tệp đã thay đổi. Kết quả sau can thiệp không còn đánh giá đúng môi trường và artifact ban đầu; hơn nữa việc tăng quyền trái hợp đồng tài khoản thường. Cần ghi nhận lỗi và đánh giá hồ sơ artifact đã sửa riêng, không làm nhẹ chính sách bảo vệ.

Ở bài 1, hồ sơ phù hợp phải loại trừ Python cài riêng, checkout và cấu hình phát triển theo hợp đồng; đây là yêu cầu cho hồ sơ tổng hợp, không phải yêu cầu gỡ phần mềm trên máy. Ở bài 2, EMPTY phải vẫn không có phiếu và không có báo cáo mới vì toàn bộ INPUT-B bị từ chối.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “không cần công cụ phát triển” không đồng nghĩa với “không cần Python cài riêng”?
2. Thẻ tương thích wheel và `Requires-Python` có chứng minh luồng nghiệp vụ của ứng dụng hoạt động không?
3. Tại sao hồ sơ PATH-B cần tách thư mục hiện hành khỏi thư mục chứa chương trình?
4. Khi nào dùng `NGOÀI_PHẠM_VI` thay cho `KHÔNG_ĐẠT_MÔ_PHỎNG`?
5. Vì sao một tổng tiền đúng không đủ chứng minh dữ liệu cũ được giữ nguyên sau nâng cấp?
6. Nếu toàn bộ ca bắt buộc đạt trong bộ chứng cứ tổng hợp, có được gọi đó là kết quả chạy trên máy thật không? Vì sao?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Máy có thể không có IDE hay compiler nhưng vẫn cần Python do người dùng cài. Hình thức wheel và bundle có hợp đồng runtime khác nhau nên phải kiểm tra từng cam kết riêng.
2. Không. Chúng khai báo tính tương thích của gói và phiên bản Python, không chứng minh có đủ tài nguyên, lưu dữ liệu đúng hay hoàn tất tác vụ người dùng.
3. Để phát hiện việc tìm tài nguyên dựa nhầm vào thư mục mở ứng dụng. Nếu chỉ dùng một vị trí, mẫu báo cáo tồn tại trong checkout có thể che lỗi định vị hoặc đóng gói.
4. Dùng ngoài phạm vi khi hồ sơ không thuộc hợp đồng, như OUT-F nhận bundle Windows trong hồ sơ Linux. Ca trong phạm vi có chứng cứ trái kỳ vọng mới là không đạt mô phỏng; thiếu chứng cứ không tự động là lỗi chức năng.
5. Những phiếu khác nhau hoặc dữ liệu bị nhân đôi vẫn có thể tạo tổng giống nhau trong phần trích dẫn. Phải đối chiếu thêm định danh, quan hệ, số phiếu và tùy chọn đã cam kết.
6. Không. Tính đầy đủ của chứng cứ không đổi nguồn gốc của nó; đạt mô phỏng chỉ xác nhận sự phù hợp trong bộ hồ sơ hư cấu, không tạo ra một lần thực thi thực tế.

</details>

## Checklist trước khi xuất bản

Checklist này nghiệm thu **biên bản học tập**, không cấp phép phát hành ứng dụng thật:

- [ ] Ghi đúng mã artifact, phiên bản, loại sản phẩm và hợp đồng hệ điều hành/CPU đang xét.
- [ ] Hồ sơ chuẩn nêu rõ runtime được phép có và không dựa vào IDE, checkout hay cấu hình phát triển ngoài hợp đồng.
- [ ] Mỗi ca gắn với hồ sơ, đầu vào và trạng thái ban đầu cụ thể, không vô tình thừa hưởng dữ liệu ca khác.
- [ ] Kỳ vọng và bằng chứng nằm ở các trường riêng; mọi quan sát tổng hợp được ghi đúng xuất xứ.
- [ ] Luồng chính đối chiếu đủ một phiếu, hai dòng, số lượng 5, tổng 78000 và tiếng Việt, không chỉ màn hình phiên bản.
- [ ] Ca đường dẫn khác thư mục hiện hành và thiếu tài nguyên có trạng thái riêng, không bị gộp vào ca chuẩn.
- [ ] Ca dữ liệu sai và lỗi quyền ghi nêu rõ điều kiện không ghi một phần, không ghi đè hoặc báo thành công sai.
- [ ] Hồ sơ nâng cấp, mở lại, cách ly tài khoản và gỡ bỏ có tiêu chí đối chiếu dữ liệu trước/sau; phần thiếu vẫn được đánh dấu thiếu.
- [ ] Không có dữ liệu cá nhân, token, đường dẫn home thật hoặc thao tác làm yếu chính sách bảo vệ trong hồ sơ.
- [ ] Bằng chứng không bị trộn giữa các artifact; ca ngoài phạm vi và bị chặn không được cộng thành đạt.
- [ ] Kết luận phân biệt đạt, không đạt và chưa có bằng chứng, đồng thời nêu rõ chưa có phép thử hoặc phát hành thực tế.
- [ ] Không có yêu cầu dò máy, chạy ứng dụng, dựng gói, cài đặt hay truy cập dịch vụ để hoàn tất bài ngoại tuyến.

## Tổng kết

Điểm cốt lõi: một bản phân phối đáng tin không chỉ mở được trên máy của người viết. Nó phải đáp ứng một hợp đồng môi trường rõ ràng, hoàn thành luồng nghiệp vụ và giữ dữ liệu an toàn, với bằng chứng đủ sức hỗ trợ từng kết luận. Trong thực hành ngoại tuyến này, kỹ năng cần đạt là thiết kế và đọc bằng chứng chính xác, không biến mô phỏng thành tuyên bố đã kiểm thử hay phát hành thật.

## Tài liệu tham khảo

- [Python 3.13: venv](https://docs.python.org/3.13/library/venv.html): tra cứu vai trò, tính tái tạo và giới hạn di chuyển môi trường ảo khi phân biệt môi trường phát triển với sản phẩm phân phối.
- [PyPA: Platform compatibility tags](https://packaging.python.org/en/latest/specifications/platform-compatibility-tags/): tra cứu ý nghĩa các thẻ Python, ABI và nền tảng của wheel, tránh coi hậu tố gói là chứng nhận ứng dụng độc lập.
- [PyPA: Core metadata, Requires-Python](https://packaging.python.org/en/latest/specifications/core-metadata/#requires-python): tra cứu khai báo phiên bản Python và các trường phụ thuộc để đối chiếu điều kiện tiên quyết của máy đích.
- [PyInstaller 6.11.1: Operating mode](https://pyinstaller.org/en/v6.11.1/operating-mode.html): tra cứu thành phần bundle, giới hạn theo nền tảng và các tài nguyên có thể cần khai báo thêm; không phải hướng dẫn dựng gói trong bài.
- [Apple: Safely open apps on your Mac](https://support.apple.com/en-us/102445): tra cứu vai trò các lớp kiểm tra tin cậy trên macOS để ghi nhận trạng thái bị chặn mà không hướng dẫn vượt cảnh báo.
