# Đọc release notes, hướng dẫn migration và thay đổi không tương thích của Python cùng framework trước khi lập kế hoạch nâng cấp

> **Trọng tâm bài học:** Chuyển ghi chú phát hành đúng phiên bản thành sổ bằng chứng, ma trận tương thích tĩnh và quyết định có phạm vi rõ ràng cho ứng dụng Python. **Nguyên tắc cốt lõi:** Tách sự kiện chính thức khỏi dữ kiện ứng dụng và suy luận; một quan hệ được tài liệu hỗ trợ không chứng minh toàn bộ ứng dụng chạy đúng hoặc đã được phép phát hành.

## Mục tiêu học tập

- Phân loại thay đổi thành tính năng mới, deprecated, removed, đổi mặc định, đổi hành vi hoặc nâng mức tối thiểu.
- Khóa đường cơ sở và ứng viên; liên kết mỗi nhận định với nguồn đúng nhánh và giới hạn của nguồn đó.
- Tính giao ràng buộc phiên bản và lập ma trận với nhãn `DOC-OK`, `BLOCKED`, `UNKNOWN`, `N/A` theo bộ dữ kiện được cho.
- Xác định điều kiện dừng, bằng chứng để mở lại và điều kiện phải xét lại một kết luận `N/A`.
- Viết hồ sơ quyết định tương thích tĩnh, không biến kết luận tài liệu thành tuyên bố đã nâng cấp hay kiểm chứng động.

## 1. Đầu ra của việc đọc tài liệu nâng cấp

Trong hiện đại hóa dự án Python, thay số phiên bản chỉ là một phần nhỏ của quyết định. Ứng dụng còn phụ thuộc vào bộ đóng gói, thư viện trực tiếp và gián tiếp, cơ sở dữ liệu, cấu hình, máy chủ WSGI hoặc ASGI, giao diện dòng lệnh và tác vụ nền. Một tổ hợp có thể được framework liệt kê là hỗ trợ nhưng vẫn không đáp ứng ràng buộc của một thư viện mà ứng dụng sử dụng.

Bài này hướng dẫn chuyển tài liệu phát hành thành **hồ sơ đánh giá tương thích trước khi lập kế hoạch nâng cấp**. Kết quả cần có là:

- Đường cơ sở và đích dự kiến có số phiên bản rõ ràng.
- Danh mục nguồn chính thức đúng nhánh, đúng mốc phát hành.
- Sổ thay đổi phân biệt sự kiện từ tài liệu, dữ kiện ứng dụng và suy luận.
- Ma trận tương thích tĩnh, trong đó phần chưa biết được giữ nguyên là chưa biết.
- Điều kiện dừng và bằng chứng còn thiếu để người có thẩm quyền cân nhắc bước tiếp theo.

Đây là bài đọc và phân tích trên giấy cho một ứng dụng thư viện sách hư cấu. Không cài hay nâng cấp gói, không thực thi đoạn mã, không chạy kiểm thử hoặc migration, không gọi API, không kết nối cơ sở dữ liệu và không truy cập dịch vụ đang vận hành. Không cần tài khoản, thông tin đăng nhập hoặc dữ liệu người dùng. Mọi kết quả bên dưới là nhận định tài liệu, không phải kết quả chạy ứng dụng.

Sau bài học, người học cần giải thích được vì sao “có hỗ trợ phiên bản Python” chưa đủ để kết luận “ứng dụng sẵn sàng phát hành”.

## 2. Phân biệt các loại tài liệu và thay đổi

### 2.1. Tài liệu nào trả lời câu hỏi nào?

| Loại nguồn | Câu hỏi chính | Giới hạn cần nhớ |
| --- | --- | --- |
| Release notes hoặc What's New | Phiên bản này thêm, đổi, bỏ gì? | Không tự mô tả mọi đường đi của ứng dụng |
| Hướng dẫn upgrade/migration | Dự án khuyến nghị đọc và xử lý thay đổi theo cách nào? | Quy trình chung không thay cho kiểm kê phụ thuộc |
| Deprecation timeline | API nào đã bị đánh dấu ngừng khuyến nghị, mốc bỏ là khi nào? | Phải đối chiếu mốc thực tế với release notes của đích |
| API/configuration reference đúng phiên bản | Chữ ký, giá trị mặc định, điều kiện sử dụng của API tại mốc đó là gì? | Đọc nhầm nhánh có thể đưa ra kết luận sai |
| Changelog của bản vá | Giữa hai patch có sửa hành vi liên quan nào? | “Sửa lỗi” cũng có thể làm đổi kết quả mà ứng dụng từng dựa vào |
| Metadata và ghi chú của phụ thuộc | Bản cụ thể này tuyên bố chấp nhận tổ hợp nào? | Tuyên bố hỗ trợ không chứng minh toàn bộ nghiệp vụ đúng |

Với Django, hướng dẫn nâng cấp yêu cầu đọc ghi chú của từng bản phát hành tính năng bị đi qua, xem lịch ngừng hỗ trợ API và chú ý phần không tương thích. Hướng dẫn cũng đề cập phụ thuộc và cảnh báo trước khi nâng cấp. Trong bài này, các ý đó được dùng để lập danh mục tài liệu và khoảng trống bằng chứng, không chuyển thành lệnh thực thi. [How to upgrade Django, nhánh 5.0](https://docs.djangoproject.com/en/5.0/howto/upgrade-version/#required-reading).

### 2.2. Không gom mọi thay đổi vào nhãn “breaking”

- **Tính năng mới:** Có thêm lựa chọn. Nếu không sử dụng, thường không tạo đầu việc bắt buộc cho chính tính năng đó.
- **Deprecated:** API bị đánh dấu nên thay thế. Cần ghi rõ mốc cảnh báo, mốc dự kiến loại bỏ và phạm vi liên quan; không đồng nhất với việc đã bị xóa.
- **Removed:** API hoặc thành phần không còn trong phạm vi mà tài liệu chỉ ra. Nếu dự án phụ thuộc vào nó, đây là khoảng trống phải giải quyết trước khi chấp nhận tổ hợp đích.
- **Đổi mặc định:** Mã vẫn giữ nguyên nhưng giá trị được kế thừa có thể khác. Cần biết cấu hình hiệu lực, không chỉ tìm dòng cấu hình tại một tệp.
- **Thay đổi hành vi hoặc sửa lỗi:** API vẫn tồn tại nhưng kết quả, kiểu lỗi hay vòng đời tài nguyên có thể đổi.
- **Nâng mức tối thiểu:** Một thành phần nền tảng có thể nằm ngoài phạm vi được hỗ trợ, dù mã ứng dụng chưa đổi.

“Migration guide” còn có nghĩa là hướng dẫn chuyển đổi mã hoặc cấu hình. Nó không đồng nghĩa với việc phải tạo hay áp dụng database migration. Tác động đến lược đồ, dữ liệu hoặc định dạng tệp là những câu hỏi riêng cần bằng chứng riêng.

## 3. Khóa mốc đọc và lập chuỗi nguồn

### 3.1. Khóa cả đường cơ sở lẫn đích

Một yêu cầu như “đưa Python và Django lên bản mới” chưa đủ để đánh giá. Cần tách tối thiểu:

1. Phiên bản interpreter, framework và phụ thuộc đang được mô tả.
2. Phiên bản ứng viên đang được cân nhắc.
3. Môi trường giả định: hệ điều hành, kiến trúc, bộ công cụ build, thư viện hệ thống.
4. Phạm vi quyết định: đánh giá tài liệu, cho phép thử nghiệm riêng hay phê duyệt phát hành.

Không suy ra phiên bản đang dùng từ một biểu thức khoảng phiên bản. Ví dụ, một ràng buộc `Django>=4.2,<5` chưa cho biết bản cụ thể đã được chọn. Tương tự, tên tệp khóa chưa đủ nếu không biết nó đại diện cho nền tảng và thời điểm nào.

### 3.2. Bộ mốc lịch sử của bài

Ca học tập sử dụng các số cố định sau để tránh việc từ “mới nhất” làm thay đổi đề bài:

| Thành phần | Đường cơ sở hư cấu | Ứng viên hư cấu |
| --- | --- | --- |
| CPython | 3.11.8 | 3.12.2 |
| Django | 4.2.8 | 5.0.2 |
| SQLite được liên kết với interpreter | 3.40.1 theo hồ sơ cơ sở | Chưa có hồ sơ ứng viên |
| Máy chủ | Bộ tiếp hợp WSGI hư cấu `sach-gateway` 1.0 | Chưa xác định phiên bản |

Python có các trang phát hành riêng cho [3.11.8](https://www.python.org/downloads/release/python-3118/) và [3.12.2](https://www.python.org/downloads/release/python-3122/). Chúng giúp định danh mốc, không phải bằng chứng ứng dụng chạy được.

Đây là **ví dụ lịch sử, không phải khuyến nghị chọn các bản này cho dự án hiện tại**. Trang tài liệu Django 5.0 hiện có cảnh báo nhánh đã hết hỗ trợ. Khi làm hồ sơ thực tế, tình trạng duy trì và bản vá phù hợp là một cổng quyết định riêng; tương thích không thay thế việc xem xét vòng đời. [Cảnh báo trên tài liệu Django 5.0](https://docs.djangoproject.com/en/5.0/releases/5.0/).

### 3.3. Nhánh tài liệu không phải ảnh chụp bất biến

Đường dẫn có `/3.12/` hoặc `/5.0/` khóa nhánh tài liệu nhưng có thể được cập nhật theo các patch sau đó. Vì vậy:

- Khi dùng tài liệu nhánh, chỉ gán cho mốc đang xét những thay đổi có nhãn phiên bản phù hợp.
- Với hành vi được sửa ở patch, phải đọc đúng ghi chú patch đó, không suy từ trang tổng quan.
- Một hồ sơ cần kiểm toán nên lưu ngày đối chiếu và revision/ảnh chụp nguồn nếu có; không tự tạo revision hoặc mã băm chưa thu thập.
- Nếu không có nguồn đủ hẹp cho một nhận định về patch cụ thể, ghi `UNKNOWN` thay vì kéo kết luận của nhánh xuống patch.

Các nhận định tương thích framework–Python trong bài được giới hạn ở **dòng phiên bản mà nguồn liệt kê**. Chúng không chứng nhận mọi patch cũ và không ghi đè chính sách chỉ hỗ trợ patch mới nhất của nhà phát hành.

### 3.4. Thứ tự đọc có mục đích

Đối với cặp mốc trên, lập danh mục: thay đổi Python 3.12, tài liệu chuyển đổi liên quan, Django 5.0, Django 5.0.1, Django 5.0.2 và ghi chú 4.2.8 xác định mốc hỗ trợ Python ở đường cơ sở. Nếu một công việc riêng còn thay patch trong nhánh 4.2, phải bổ sung các ghi chú patch đi qua của công việc đó; không coi đó là thay đổi đã được bao phủ ở đây.

Đọc phần nền tảng được hỗ trợ, phần bị bỏ và không tương thích trước; sau đó đọc hướng dẫn chuyển đổi, deprecation và sửa lỗi có liên quan. Tính năng mới được ghi nhận sau, để việc đánh giá tương thích không biến thành một đợt thiết kế lại tính năng.

## 4. Bộ dữ kiện ứng dụng “Sổ Mượn”

Toàn bộ dữ kiện ở mục này là **giả lập do bài học cung cấp**, không phải mô tả một hệ thống thật hay metadata của gói trên kho công khai.

Ứng dụng quản lý danh mục sách và phiếu mượn, gồm:

- Web Django trả trang danh mục và API JSON đơn giản do nhóm tự viết, không dùng framework API bổ sung.
- Một công cụ dòng lệnh xuất CSV tổng hợp lượt mượn.
- Một tác vụ nền nội bộ dùng cùng hàm xuất CSV; bài không cung cấp bộ lập lịch hay dịch vụ hàng đợi.
- SQLite với backend có sẵn của Django.
- Giao diện phục vụ web hiện tại là WSGI, không phải ASGI.

Hồ sơ phát hành hư cấu cho biết:

| Mã dữ kiện | Nội dung được cung cấp | Phạm vi |
| --- | --- | --- |
| F01 | Đường cơ sở có CPython 3.11.8 và Django 4.2.8 | Chỉ xác nhận số phiên bản trong hồ sơ |
| F02 | Có helper runtime chứa import `LooseVersion` từ `distutils.version` | CLI và tác vụ nền cùng tham chiếu helper |
| F03 | Tập cấu hình đầy đủ không khai báo `USE_TZ`, không có ghi đè từ môi trường; có `TIME_ZONE` như trích đoạn dưới | Đủ để xét việc kế thừa mặc định trong ca này |
| F04 | Phụ thuộc hư cấu `sach-csv` 1.3.0 khai báo Python `>=3.10,<3.12` và Django `>=4.2,<5` | Ràng buộc được cung cấp để tính trên giấy |
| F05 | Không có hồ sơ cho bản `sach-csv` khác; chưa có danh mục phụ thuộc gián tiếp | Không được tự giả định đã có bản thay thế |
| F06 | Hồ sơ cơ sở ghi SQLite 3.40.1; chưa biết thư viện SQLite liên kết với interpreter ứng viên | Không được mang thông số cơ sở sang đích |
| F07 | Hồ sơ gói không khai báo `setuptools` là phụ thuộc runtime; tài liệu build chưa đủ | Không chứng minh thành phần này vắng mặt ở mọi môi trường |
| F08 | Chưa có tài liệu tương thích của `sach-gateway` cho ứng viên; không có kết quả kiểm chứng động | Tất cả nhận định chỉ ở cấp tài liệu |

Trích đoạn mã cũ, chỉ để đọc:

```python
# legacy_version.py trong ứng dụng hư cấu, không thực thi trong bài
from distutils.version import LooseVersion
```

Trích đoạn cấu hình cũ, chỉ để đọc:

```python
# Trích từ tập cấu hình hư cấu mà F03 mô tả là đầy đủ về USE_TZ
TIME_ZONE = "Asia/Ho_Chi_Minh"
# Không khai báo USE_TZ tại bất kỳ lớp cấu hình nào trong bộ dữ kiện.
```

Không suy ra ứng dụng thực tế có cùng cấu trúc. Ngoài đời, một đoạn cấu hình đơn lẻ thường không đủ để kết luận về giá trị hiệu lực. Chính F03, chứ không phải sự vắng mặt trong vài dòng trích, cho phép suy luận ở đây.

## 5. Trích sự kiện chính thức, không trộn với suy luận

### 5.1. Sổ sự kiện nguồn

Mỗi dòng dưới đây chỉ phát biểu một nhóm sự kiện ngắn. Phần áp dụng cho ứng dụng được để ở mục sau.

| Mã nguồn | Sự kiện đã đối chiếu | Nguồn chính thức và vị trí |
| --- | --- | --- |
| S01 | Python 3.12 loại `distutils` khỏi thư viện chuẩn | [What's New 3.12, distutils](https://docs.python.org/3.12/whatsnew/3.12.html#distutils) |
| S02 | Từ Python 3.12, `setuptools` không còn là phụ thuộc lõi của `venv` | [venv 3.12, thay đổi theo phiên bản](https://docs.python.org/3.12/library/venv.html#creating-virtual-environments) |
| S03 | PEP 632 chỉ hướng thay `distutils.version` bằng gói `packaging`; mục tư vấn này không được duy trì cập nhật liên tục | [PEP 632, Migration Advice](https://peps.python.org/pep-0632/#migration-advice) |
| S04 | Django 4.2.8 bổ sung tương thích Python 3.12 | [Ghi chú Django 4.2.8](https://docs.djangoproject.com/en/4.2/releases/4.2.8/) |
| S05 | Django 5.0 liệt kê Python 3.10, 3.11 và 3.12; tài liệu nêu chính sách hỗ trợ patch mới nhất trong mỗi dòng | [Django 5.0, Python compatibility](https://docs.djangoproject.com/en/5.0/releases/5.0/#python-compatibility) |
| S06 | Mặc định `USE_TZ` đổi từ `False` sang `True` ở Django 5.0; khi bật, Django sử dụng datetime có thông tin múi giờ nội bộ | [Settings 5.0, USE_TZ](https://docs.djangoproject.com/en/5.0/ref/settings/#use-tz) |
| S07 | Tài liệu cơ sở dữ liệu của Django 5.0 đặt ngưỡng SQLite từ 3.27.0 | [Databases 5.0, SQLite notes](https://docs.djangoproject.com/en/5.0/ref/databases/#sqlite-notes) |
| S08 | Bản 5.0.1 có sửa hồi quy liên quan `ModelAdmin.list_filter` với khóa ngoại | [Django 5.0.1, Bugfixes](https://docs.djangoproject.com/en/5.0/releases/5.0.1/#bugfixes) |
| S09 | Bản 5.0.2 có sửa vòng đời `request_finished` khi Django được phục vụ qua ASGI | [Django 5.0.2, Bugfixes](https://docs.djangoproject.com/en/5.0/releases/5.0.2/#bugfixes) |

Không cần chép toàn bộ release notes. Một ghi chú có thể chứa nhiều thay đổi ngoài phạm vi; mục tiêu là đọc đủ để phân loại, không phải biến mọi thay đổi thành yêu cầu sửa dự án. Những thông báo an toàn, nếu có, chỉ được ghi nhận theo phạm vi phiên bản, mức ưu tiên và yêu cầu đối chiếu chính thức; bài không phân tích hay tái hiện lỗ hổng.

### 5.2. Mẫu bản ghi bằng chứng

Một URL đơn lẻ chưa cho biết nó chứng minh điều gì. Có thể biểu diễn bản ghi bằng văn bản tĩnh:

```text
ID: COMP-01
Mệnh đề cần xem xét: Helper runtime có cơ sở tương thích với đích hay chưa?
Sự kiện nền tảng: S01
Dữ kiện ứng dụng: F02, F07
Suy luận: Không thể tiếp tục dựa vào việc thư viện chuẩn cung cấp API cũ.
Giới hạn: Chưa đánh giá giải pháp thay thế, chưa thực thi mã.
Trạng thái: BLOCKED cho việc chấp nhận helper hiện tại ở đích.
Bằng chứng còn cần: Đặc tả so sánh phiên bản, phương án phụ thuộc mới,
                  đánh giá khác biệt hành vi của phương án đó.
```

Mẫu này không khẳng định đã quan sát được một exception. Nó chỉ ghi nhận một giả định tương thích đã mất cơ sở. Nếu có lớp tương thích do một gói ngoài cung cấp, lớp đó phải được khai báo và đánh giá riêng, không được suy ra từ việc máy của một người từng chạy được.

## 6. Chuyển sự kiện thành tác động ứng dụng

### 6.1. Phụ thuộc runtime và công cụ build là hai câu hỏi

Đọc F02 cùng S01 cho thấy helper là điểm cần xử lý trước khi chấp nhận interpreter ứng viên. Đọc thêm F07 và S02 cho thấy không có cơ sở coi môi trường mới sẽ tự cung cấp một gói bên ngoài để che đi phụ thuộc đó. Đây là hai quan sát liên quan nhưng khác nhau:

- Mã runtime đang yêu cầu thành phần nào?
- Quy trình build và môi trường runtime tuyên bố cung cấp thành phần nào?

Không kết luận rằng mọi gói dùng một backend build đều phải khai báo backend ấy ở runtime. Ngược lại, nếu ứng dụng trực tiếp import một API ở runtime, không nên coi một công cụ build tình cờ có mặt là hợp đồng phụ thuộc ổn định.

S03 là điểm bắt đầu để khảo sát phương án cho helper, không phải phép thay tên tự động. Nhóm cần định nghĩa tập chuỗi phiên bản mà nghiệp vụ cho phép, quy tắc sắp thứ tự và cách xử lý giá trị không hợp lệ. Một API so sánh cũ và một bộ phân tích mới có thể khác miền đầu vào hoặc ngữ nghĩa. Trong bài không sửa import, không chọn một phiên bản `packaging` và không chạy ví dụ so sánh.

### 6.2. Thay đổi mặc định cần lần theo cấu hình hiệu lực

Từ F03 và S06, có cơ sở ghi nhận rủi ro thay đổi cách diễn giải thời gian. Không được suy ra rằng mọi ứng dụng Django đều bị đổi hành vi: nếu một ứng dụng khác khai báo rõ giá trị hiệu lực và giữ nguyên nó, tác động của chính thay đổi mặc định phải được đánh giá khác.

Với “Sổ Mượn”, các câu hỏi còn mở là:

- Dữ liệu thời điểm mượn đang được hiểu theo hợp đồng nghiệp vụ nào?
- CSV và JSON phải biểu diễn thời điểm ra sao, có yêu cầu kèm độ lệch múi giờ hay không?
- CLI, web và tác vụ nền có cùng cách diễn giải hay không?
- Ai có quyền phê duyệt một thay đổi trong định dạng hoặc ý nghĩa thời gian?

Chưa có dữ kiện để kết luận mất dữ liệu, để chỉ định chuyển đổi dữ liệu hay để chọn một giá trị cấu hình thay thế. Đầu ra đúng là một yêu cầu làm rõ hợp đồng, không phải một database migration do người đọc tự nghĩ ra.

### 6.3. Mức tối thiểu không thay cho thông số của ứng viên

S07 cho một ngưỡng tài liệu. F06 chỉ có con số của đường cơ sở. Vì hai dữ kiện nói về hai đối tượng khác nhau, không thể dùng chúng để tuyên bố ứng viên đã đạt ngưỡng.

Bằng chứng cần thêm là hồ sơ thư viện SQLite thực sự được liên kết với interpreter ứng viên và nền tảng tương ứng. Không dùng số phiên bản của một công cụ dòng lệnh khác để thay cho thông tin này. Trong bài chỉ ghi yêu cầu hồ sơ, không kiểm tra máy hoặc mở cơ sở dữ liệu.

### 6.4. Đọc cả patch và điều kiện áp dụng

S08 là ví dụ rằng phải đọc bản vá nằm giữa mốc tính năng và patch đích. Tuy vậy F01–F08 không cho biết ứng dụng có cấu hình admin liên quan; mức tác động của ghi chú đó vẫn là `UNKNOWN`, không phải tự động `N/A`.

S09 có điều kiện phục vụ cụ thể. Với phạm vi WSGI của ca này, có thể ghi `N/A` cho **điều kiện ASGI của riêng ghi chú đó**. Không được mở rộng kết luận thành “WSGI không có rủi ro nâng cấp”. Nếu hồ sơ sau này đổi sang ASGI, quyết định `N/A` phải được mở lại. Những phần khác trong cùng bản vá vẫn cần được sàng lọc riêng.

## 7. Xây dựng ma trận tương thích tĩnh

Luồng sau mô tả việc xử lý hồ sơ, không phải luồng thực thi nâng cấp. Nhánh quay lại chỉ yêu cầu bổ sung tài liệu hoặc dữ kiện trong phạm vi đánh giá.

```mermaid
flowchart TD
    A["Khóa đường cơ sở và ứng viên"] --> B["Chọn nguồn đúng mốc"]
    B --> C["Tách sự kiện và giới hạn nguồn"]
    C --> D["Ghép dữ kiện ứng dụng và tính ràng buộc"]
    D --> E{"Có xung đột bắt buộc?"}
    E -->|Có| F["HOLD và ghi cổng bị chặn"]
    E -->|Không| G{"Còn bằng chứng bắt buộc chưa rõ?"}
    G -->|Có| H["Giữ UNKNOWN và yêu cầu hồ sơ cụ thể"]
    G -->|Không| I["Chỉ đề nghị xét bước kiểm chứng riêng"]
    F --> J["Ghi bằng chứng cần để mở lại"]
    H --> J
    J --> D
```

### 7.1. Dùng nhãn phản ánh mức bằng chứng

Trong bài, các nhãn có nghĩa:

- `DOC-OK`: Có tài liệu phù hợp cho đúng quan hệ đang xét. Không đồng nghĩa kiểm chứng động hoặc chấp thuận phát hành.
- `BLOCKED`: Có xung đột đã biết hoặc thiếu điều kiện bắt buộc khiến chưa thể chấp nhận ứng viên.
- `UNKNOWN`: Chưa đủ nguồn hoặc dữ kiện để kết luận.
- `N/A`: Có điều kiện phạm vi rõ ràng khiến riêng vấn đề đó không áp dụng.

`BLOCKED` không nhất thiết có nghĩa đã thấy lỗi khi chạy. Một ràng buộc phiên bản xung đột đã đủ để chặn việc phê duyệt tổ hợp trên hồ sơ. `UNKNOWN` không phải dạng nhẹ hơn của “đã đạt”.

### 7.2. Trước hết xét các trục độc lập

| Quan hệ cần xét | Nhận định tĩnh | Căn cứ | Không được suy rộng thành |
| --- | --- | --- | --- |
| Django cơ sở với dòng Python ứng viên | DOC-OK ở cấp dòng phiên bản | S04 | Chứng nhận toàn bộ bộ phụ thuộc hoặc mọi patch cũ |
| Django ứng viên với dòng Python ứng viên | DOC-OK ở cấp dòng phiên bản | S05 | Ứng dụng đã chạy đúng |
| `sach-csv` 1.3.0 với Python ứng viên | BLOCKED | F04 | Nhà phát hành đã có một bản khác hỗ trợ |
| `sach-csv` 1.3.0 với Django ứng viên | BLOCKED | F04 | Có thể tự bỏ giới hạn metadata mà không đánh giá |
| Helper runtime tại đích | BLOCKED | F02, F07, S01–S03 | Đã quan sát được một lỗi cụ thể trên máy |
| Hợp đồng thời gian tại đích | BLOCKED cho phê duyệt hành vi | F03, S06 | Chắc chắn phải đổi dữ liệu |
| Django ứng viên với SQLite của ứng viên | UNKNOWN | F06, S07 | Con số của đường cơ sở vẫn giữ nguyên |
| Máy chủ WSGI với bộ ứng viên | UNKNOWN | F08 | Có chữ WSGI là đủ tương thích |
| Ghi chú S09 trong phạm vi web hiện tại | N/A cho điều kiện ASGI | Phạm vi WSGI đã cho | Toàn bộ bản vá không cần đọc |
| Phụ thuộc gián tiếp | UNKNOWN | F05 | Không có mục kê khai tức là không có phụ thuộc |

### 7.3. Tính giao ràng buộc trước khi chọn thứ tự

Theo F04, một tổ hợp chỉ thỏa metadata của `sach-csv` 1.3.0 nếu **đồng thời** thỏa cả hai khoảng. So sánh số phiên bản theo từng thành phần, không so sánh chuỗi chữ.

```text
Điều kiện Python của gói giả lập: 3.10 <= Python < 3.12
Điều kiện Django của gói giả lập: 4.2 <= Django < 5

Python 3.12.2 nằm ngoài khoảng Python.
Django 5.0.2 nằm ngoài khoảng Django.
Không điều kiện nào có thể được bù bằng việc điều kiện kia đúng.
```

Từ đó lập bảng tổ hợp, chỉ xét ràng buộc F04:

| Tổ hợp | Python | Django | Kết quả theo F04 |
| --- | --- | --- | --- |
| A: cơ sở | 3.11.8 | 4.2.8 | Nằm trong cả hai khoảng; không phải bằng chứng chạy đúng |
| B: chỉ đổi interpreter | 3.12.2 | 4.2.8 | BLOCKED bởi giới hạn Python |
| C: chỉ đổi framework | 3.11.8 | 5.0.2 | BLOCKED bởi giới hạn Django |
| D: đổi cả hai | 3.12.2 | 5.0.2 | BLOCKED bởi cả hai giới hạn |

Việc tách nâng cấp theo từng trục giúp khoanh vùng thay đổi trong một kế hoạch tương lai, nhưng không tự tạo ra tổ hợp trung gian hợp lệ. Với gói hiện tại, cả B và C đều bị chặn. Không nên chọn một thứ tự chỉ vì nó nghe có vẻ tuần tự.

### 7.4. Kết luận là phép hội điều kiện, không phải bỏ phiếu

Một ứng viên chỉ đủ hồ sơ để cân nhắc bước tiếp theo khi các quan hệ bắt buộc đều đã được giải quyết ở mức bằng chứng mà bước đó yêu cầu. Chín dòng thuận lợi không bù được một phụ thuộc bắt buộc xung đột.

Kết luận tài liệu cho D hiện tại là **HOLD/BLOCKED**. Ngay cả khi các dòng `UNKNOWN` sau này trở thành `DOC-OK`, những xung đột đã biết vẫn cần được xử lý. Nếu mọi dòng đều đạt ở cấp tài liệu, kết luận tối đa ở bài này vẫn chỉ là “đủ hồ sơ để xin xét bước kiểm chứng riêng”, chưa phải sẵn sàng phát hành.

## 8. Điều kiện dừng và bằng chứng để mở lại

Điều kiện dừng phải nói rõ dừng quyết định nào. Bài này dừng việc chấp nhận tổ hợp ứng viên và chưa lập lịch triển khai; không yêu cầu dừng một dịch vụ thật.

| Mã cổng | Dừng khi | Bằng chứng cần để mở lại | Vai trò hư cấu phụ trách |
| --- | --- | --- | --- |
| G01: phạm vi | Chưa xác định ứng viên hoặc tài liệu trỏ sang nhánh khác | Mốc cố định và nguồn khớp mốc | Người lập hồ sơ |
| G02: phụ thuộc | Còn xung đột F04 hoặc thiếu danh mục liên quan | Hồ sơ một phương án phụ thuộc cụ thể, đủ ràng buộc và ghi chú chuyển đổi | Người phụ trách phụ thuộc |
| G03: runtime/build | Còn dựa vào giả định của helper cũ | Quyết định thiết kế helper, phụ thuộc khai báo và tác động ngữ nghĩa | Người phụ trách đóng gói |
| G04: hành vi | Chưa rõ hợp đồng thời gian | Đặc tả đầu vào, lưu trữ, CSV/JSON và quyết định nghiệp vụ | Người phụ trách nghiệp vụ |
| G05: nền tảng | Chưa có thông số SQLite hoặc tài liệu máy chủ ứng viên | Hồ sơ runtime, nền tảng và máy chủ khớp ứng viên | Người phụ trách nền tảng |
| G06: vòng đời | Mốc lịch sử bị dùng như đề xuất triển khai hiện tại | Đánh giá vòng đời và lựa chọn mốc hiện hành trong một công việc riêng | Người duyệt phát hành |

Một điều kiện mở lại không nên chỉ là “đã kiểm tra” hoặc “đã sửa”. Nó cần trỏ tới một đầu ra có thể đọc và đối chiếu: bản ghi nguồn, đặc tả hoặc quyết định có phạm vi cụ thể. Bài này không tạo ra và không giả lập kết quả kiểm chứng động để đóng các cổng đó.

Những gì **không** đủ để mở cổng:

- Một bài blog không ghi phiên bản nói rằng “chỉ cần đổi import”.
- Một tệp yêu cầu gói đã được chỉnh nhưng chưa có hồ sơ về các ràng buộc liên quan.
- Khẳng định “bản vá nên không cần đọc”.
- Lập luận “không thấy cảnh báo” khi không có bằng chứng nào về độ phủ hay cách thu thập cảnh báo.
- Một kết quả thành công của riêng web được dùng để đại diện cho CLI, CSV và tác vụ nền.

## 9. Sản phẩm mẫu: Hồ sơ quyết định tương thích Sổ Mượn

Đầu vào của sản phẩm mẫu là toàn bộ F01–F08: ứng dụng web WSGI, CLI và tác vụ nền đang được mô tả ở CPython 3.11.8 / Django 4.2.8, với ứng viên CPython 3.12.2 / Django 5.0.2. Đường đi đầu-cuối gồm khóa mốc ở mục 3, đối chiếu S01–S09 ở mục 5, tính giao F04 và lập ma trận ở mục 7, rồi chuyển các dòng chưa đạt thành cổng G01–G06 ở mục 8. Sản phẩm đầu ra là bản ghi quyết định dưới đây, dùng cho người lập kế hoạch đọc và đối chiếu; không phải mã nâng cấp hay kết quả chạy ứng dụng.

### 9.1. Viết kết luận phục vụ lập kế hoạch

Một bản kết luận tốt tách ba nhóm đầu việc tương lai:

1. **Làm rõ:** Bổ sung dữ kiện hoặc nguồn để khép khoảng trống, chưa quyết định sửa mã.
2. **Thiết kế phương án:** Chọn cách xử lý một xung đột đã biết và xác định tác động dự kiến.
3. **Kiểm chứng riêng:** Chỉ được đề xuất ở mức yêu cầu bằng chứng sau này, không thực hiện trong bài đọc.

Ví dụ bản ghi quyết định tĩnh:

```text
Hồ sơ: SO-MUON-COMP-01, tình huống học tập hư cấu
Phạm vi: Đánh giá tài liệu CPython 3.11.8 / Django 4.2.8
         sang CPython 3.12.2 / Django 5.0.2.
Quyết định: HOLD, chưa đủ cơ sở chấp nhận ứng viên hoặc lập lịch phát hành.

Xung đột chính:
- Gói sach-csv hiện tại loại trừ các mốc ứng viên theo F04.
- Helper runtime còn phụ thuộc giả định nền tảng đã thay đổi.
- Hợp đồng thời gian chưa được phê duyệt cho hành vi đích.

Khoảng trống:
- Phụ thuộc gián tiếp, bộ build, SQLite ứng viên và máy chủ WSGI.
- Phạm vi admin liên quan các ghi chú bản vá.
- Đánh giá vòng đời nếu dùng ca lịch sử cho một đề xuất hiện tại.

Ưu tiên chuẩn bị:
1. Xác định một phương án sach-csv khả thi bằng hồ sơ, không tự bỏ ràng buộc.
2. Làm rõ hợp đồng so sánh phiên bản và thời gian.
3. Bổ sung hồ sơ runtime/build và nguồn đúng mốc.

Giới hạn: Không chạy mã, không cài gói, không đổi hệ thống hay dữ liệu.
Kết luận này không phê duyệt triển khai.
```

Không ước lượng một thời hạn hoàn tất bằng cách đếm số dòng trong release notes. Một dòng thay đổi có thể ảnh hưởng nhiều đường nghiệp vụ; nhiều dòng khác có thể không liên quan. Chỉ nên lập lịch sau khi đã thấy đường phụ thuộc công việc và khoảng trống bằng chứng quan trọng.

Việc quay về phiên bản mã cũ cũng không tự chứng minh khôi phục được trạng thái dữ liệu. Ở giai đoạn đánh giá tài liệu, chỉ ghi câu hỏi về khả năng tương thích định dạng và dữ liệu giữa các mốc. Không tự viết hoặc thực hiện quy trình rollback khi chưa có phương án thay đổi cụ thể.

### 9.2. Phân tích thiết kế và nhánh ngoại lệ

1. **Giữ mã F, S và G xuyên suốt:** Một kết luận có thể lần ngược về dữ kiện, nguồn và cổng quyết định. Nhờ vậy, khi nguồn hoặc dữ kiện đổi, người đọc biết dòng nào phải mở lại thay vì sửa toàn bộ hồ sơ theo cảm giác.
2. **Tách trục tương thích:** Bảng A–D cho thấy xung đột của Python và Django là hai điều kiện đồng thời. Cách này tránh đề xuất nâng từng bước qua B hoặc C dù gói hiện tại vẫn loại trừ chúng.
3. **Tách xung đột khỏi khoảng trống:** `BLOCKED` của F04 không bị làm mờ bởi `UNKNOWN` của SQLite, máy chủ hay phụ thuộc gián tiếp. Một tài liệu mới về máy chủ không tự gỡ chặn của gói CSV.
4. **Giới hạn quyền kết luận:** Bản ghi ghi rõ `HOLD`, bằng chứng còn thiếu và việc chưa phê duyệt triển khai. Người tiếp nhận không thể dùng một dòng `DOC-OK` làm bằng chứng đã chạy đúng CLI, web và tác vụ nền.

**Nhánh ngoại lệ có điều kiện:** Nếu hồ sơ hư cấu được sửa để dùng ASGI thay WSGI, chỉ căn cứ loại trừ điều kiện ASGI của S09 mất hiệu lực. Dòng đó phải mở lại đánh giá áp dụng; dòng máy chủ vẫn `UNKNOWN` khi chưa có hồ sơ phù hợp, còn các chặn F04 và helper không thay đổi. Vì vậy quyết định tổng thể vẫn `HOLD`; không tạo ra kết quả thực thi để lấp chỗ trống.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể trên hồ sơ |
| --- | --- | --- |
| Dùng S05 để ghi “ứng dụng sẵn sàng phát hành” | Nhầm tương thích framework–interpreter với toàn bộ bộ phụ thuộc và hành vi | Ghi `DOC-OK` chỉ cho quan hệ được nguồn liệt kê; giữ nguyên các chặn F04, helper và khoảng trống nền tảng |
| Chọn B vì “nâng Python trước sẽ đơn giản hơn” | Bỏ qua giao hai khoảng của F04, nên tổ hợp trung gian vẫn không thỏa metadata | Ghi riêng điều kiện Python và Django cho A–D; chỉ A thỏa cả hai khoảng của gói hiện tại, chưa chứng minh chạy đúng |
| Chép SQLite 3.40.1 của cơ sở sang cột ứng viên | Nhầm thông số của hai runtime khác nhau, tạo bằng chứng giả về ngưỡng S07 | Để ô ứng viên là chưa biết và nhãn `UNKNOWN`; yêu cầu hồ sơ thư viện liên kết của chính ứng viên |
| Ghi `N/A` cho S08 chỉ vì đề không nhắc admin | Coi thiếu dữ kiện là bằng chứng loại trừ | Giữ `UNKNOWN` cho mức áp dụng S08; chỉ dùng `N/A` khi nêu được điều kiện loại trừ như phạm vi WSGI đối với S09 |
| Kết luận cấu hình hiệu lực chỉ từ vài dòng trích | Có thể bỏ sót lớp cấu hình hoặc ghi đè, rồi suy sai tác động đổi mặc định | Trong ca này dẫn F03 vì nó mô tả tập cấu hình đầy đủ; nếu không có dữ kiện tương đương thì giữ câu hỏi cấu hình là chưa giải quyết |
| Ghi “thay import là xong” cho helper | Hướng migration không chứng minh miền đầu vào và ngữ nghĩa so sánh tương đương | Ghi yêu cầu đặc tả chuỗi hợp lệ, thứ tự so sánh và cách xử lý đầu vào không hợp lệ; giữ G03 mở khi chưa có quyết định thiết kế |

## Bài thực hành

Chỉ dùng bộ dữ kiện F01–F08 và các sự kiện S01–S09 trong bài. Không mở ứng dụng, không tra gói hư cấu trên kho công khai và không thực thi bất kỳ lệnh nào.

### Đề bài

1. Phân loại S01, S02, S06 và S09 theo loại thay đổi. Chỉ ra vì sao S06 khác một API đã bị bỏ.
2. Một đồng nghiệp viết: “S05 xác nhận ứng dụng nâng cấp được.” Hãy viết lại thành nhận định có phạm vi đúng và chỉ ra ít nhất ba giới hạn.
3. Với F04, chọn A, B, C hay D có thể thỏa metadata của `sach-csv` hiện tại. Giải thích vì sao nâng Python trước không giải quyết được xung đột.
4. Điền một bản ghi bằng chứng cho vấn đề SQLite ứng viên, gồm sự kiện, dữ kiện, suy luận, nhãn và bằng chứng còn thiếu.
5. Cho biết có đủ căn cứ ghi `N/A` đối với S08 không. So sánh với S09.
6. Viết kết luận tối đa 120 từ cho hồ sơ D, có quyết định, hai xung đột, hai khoảng trống và giới hạn của bằng chứng.
7. Xét hai thay đổi giả định độc lập bên dưới; với từng thay đổi, chỉ cập nhật các dòng chịu ảnh hưởng, không cộng dồn hai ca:
   - **Ca X:** Có hồ sơ một gói thay thế hư cấu chấp nhận Python `>=3.11,<3.13` và Django `>=4.2,<5.1`; chưa có dữ kiện nào khác.
   - **Ca Y:** Có xác nhận bộ ứng viên sẽ dùng ASGI thay cho WSGI; chưa có hồ sơ máy chủ.

<details>
<summary>Đáp án gợi ý cho 7 bài thực hành</summary>

### Hướng tự đối chiếu

1. S01 thuộc nhóm loại bỏ; S02 thuộc thay đổi thành phần môi trường được cung cấp mặc định; S06 thuộc đổi mặc định; S09 là sửa lỗi có điều kiện phạm vi. S06 cần xét cấu hình hiệu lực trước khi suy tác động.
2. Cách viết phù hợp: “Tài liệu framework liệt kê dòng interpreter ứng viên trong phạm vi tương thích; bộ phụ thuộc và hành vi ứng dụng chưa được chứng minh.” Các giới hạn có thể gồm patch lịch sử, F04, helper, cấu hình thời gian, SQLite và máy chủ.
3. A nằm trong cả hai khoảng. B, C và D đều bị chặn theo bảng ở mục 7.3. Đúng một khoảng không đủ vì hai điều kiện là đồng thời.
4. Căn cứ là F06 và S07. Kết luận `UNKNOWN` cho SQLite ứng viên. Cần hồ sơ thư viện liên kết của chính runtime ứng viên; không lấy 3.40.1 của cơ sở để điền cho đích.
5. S08 còn `UNKNOWN` về mức áp dụng vì chưa có dữ kiện admin. S09 có cơ sở loại trừ điều kiện ASGI trong phạm vi WSGI được cho. Hai kết luận khác nhau do khác mức dữ kiện, không phải do một bản vá quan trọng hơn bản kia.
6. Đáp án phải giữ `HOLD/BLOCKED`, nhắc được giới hạn phiên bản của gói và helper hoặc hợp đồng thời gian, đồng thời không tuyên bố đã chạy kiểm thử. Một danh sách dài nhưng thiếu quyết định vẫn chưa đạt.

   Ví dụ: “Hồ sơ D giữ HOLD. Gói `sach-csv` hiện tại loại trừ cả Python 3.12.2 và Django 5.0.2; helper còn dựa vào API đã bị bỏ khỏi thư viện chuẩn. Chưa có thông số SQLite ứng viên và tài liệu máy chủ phù hợp. Cần phương án phụ thuộc và hồ sơ nền tảng trước khi xét tiếp. Đây chỉ là phân tích tài liệu, chưa có kiểm chứng động và không phê duyệt phát hành.”

7. Ca X gỡ được xung đột khoảng phiên bản của phương án gói trên giấy, chưa chứng minh chuyển đổi gói tương đương và chưa gỡ các cổng khác. Ca Y làm mất căn cứ `N/A` của dòng S09; phải mở lại đánh giá vòng đời ASGI và máy chủ. Không được coi một bản vá framework là bằng chứng cho mọi máy chủ ASGI.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một API đang deprecated không đồng nghĩa với một API đã removed?
2. Đường dẫn tài liệu có `/5.0/` có đủ để coi mọi nội dung trên trang là ảnh chụp bất biến của 5.0.2 không? Hồ sơ cần ghi giới hạn gì?
3. Vì sao một công cụ build tình cờ có mặt không đủ làm hợp đồng phụ thuộc runtime cho helper?
4. Đọc một “migration guide” có đồng nghĩa ứng dụng bắt buộc cần database migration không?
5. Vì sao một kế hoạch chỉ quay lại phiên bản mã cũ chưa chứng minh được khả năng khôi phục dữ liệu?

<details>
<summary>Đáp án gợi ý cho 5 câu hỏi tự kiểm tra</summary>

1. Deprecated chỉ dấu API nên được thay thế và có thể nêu mốc bỏ sau này; removed nói thành phần đã bị loại ở mốc tài liệu xác định. Cần ghi cả mốc và phạm vi vì cách xử lý không thể chỉ dựa vào cùng một nhãn “breaking”.
2. Không. Tài liệu nhánh có thể được cập nhật theo các patch sau; hồ sơ phải phân biệt sự kiện cấp dòng với sự kiện patch, dẫn ghi chú patch phù hợp và ghi ngày/revision nguồn nếu thực sự thu thập được. Chưa có nguồn đủ hẹp thì không hạ kết luận của nhánh xuống một patch cụ thể.
3. Thành phần có mặt ngẫu nhiên không đảm bảo môi trường ứng viên sẽ cung cấp nó. Nếu helper cần API ở runtime, cần hồ sơ phụ thuộc runtime và ngữ nghĩa tương ứng; điều đó không có nghĩa mọi backend build đều là phụ thuộc runtime của ứng dụng.
4. Không. Từ “migration” có thể chỉ chuyển đổi mã hoặc cấu hình. Tác động lược đồ và dữ liệu phải có căn cứ riêng, nên không tự suy ra yêu cầu thay đổi cơ sở dữ liệu từ tên tài liệu.
5. Mã và trạng thái dữ liệu là hai đối tượng khác nhau; dữ liệu hoặc định dạng đã thay đổi có thể không còn được mã cũ diễn giải đúng. Ở phạm vi bài chỉ ghi yêu cầu bằng chứng tương thích giữa các mốc, không coi việc quay mã là chứng minh đã khôi phục.

</details>

## Checklist nghiệm thu

Trước khi chuyển hồ sơ cho người lập kế hoạch, tự hỏi:

Đánh dấu chỉ khi hồ sơ có nội dung để đối chiếu từng điều kiện đạt dưới đây; câu trả lời chưa có phải được ghi thành khoảng trống, không được tự điền bằng phỏng đoán.

- [ ] Phân loại từng phiên bản thành số cố định, khoảng khai báo hoặc giá trị chưa biết; không lấy khoảng để thay số đã chọn.
- [ ] Gắn từng mệnh đề về framework/Python với nguồn chính thức đúng nhánh và vị trí có thể tìm lại.
- [ ] Ghi rõ giới hạn tài liệu nhánh so với patch; không coi trang nhánh là ảnh chụp bất biến của patch đích.
- [ ] Tách F01–F08 hư cấu, S01–S09 từ nhà phát hành và phần suy luận thành các vai trò bằng chứng khác nhau.
- [ ] Ghi điều kiện loại trừ và điều kiện mở lại cho mỗi `N/A`, kể cả khi giao diện phục vụ đổi từ WSGI sang ASGI.
- [ ] Giữ `DOC-OK` ở mức tài liệu; tách nó khỏi bằng chứng chạy đúng, đánh giá vòng đời và quyền phê duyệt phát hành.
- [ ] Đặt câu hỏi tác động cho CLI, API, web, tác vụ nền, đóng gói và dữ liệu khi thay đổi liên quan; không dùng một giao diện để đại diện tất cả.
- [ ] Gắn mỗi cổng G01–G06 chưa đạt với một đầu ra bằng chứng cụ thể để mở lại, thay vì chỉ ghi “đã kiểm tra” hoặc “đã sửa”.
- [ ] Rà toàn bộ hồ sơ để xác nhận chỉ có phân tích tĩnh: không có lệnh nâng cấp, kết quả chạy giả định, truy cập dịch vụ thật hay thông tin đăng nhập.

Giá trị của việc đọc trước nâng cấp nằm ở chỗ làm rõ điều gì đã biết, điều gì xung đột và điều gì chưa thể kết luận. Với một hồ sơ tốt, nhóm có thể xây kế hoạch dựa trên bằng chứng thay vì dựa vào cảm giác rằng hai số phiên bản trông khá gần nhau.

## Tài liệu tham khảo

1. [Python 3.12 — What's New, mục distutils](https://docs.python.org/3.12/whatsnew/3.12.html#distutils)
   Tra thay đổi loại bỏ `distutils` ở Python 3.12, làm căn cứ S01; không dùng trang nhánh làm chứng nhận ứng dụng ở một patch cụ thể.
2. [PEP 632 — Migration Advice](https://peps.python.org/pep-0632/#migration-advice)
   Tra hướng chuyển đổi các API `distutils`, gồm `distutils.version`; đây là điểm bắt đầu đánh giá phương án, không phải bảo đảm tương đương hành vi.
3. [Django 5.0 — How to upgrade Django](https://docs.djangoproject.com/en/5.0/howto/upgrade-version/#required-reading)
   Tra yêu cầu đọc các ghi chú phát hành đi qua, thay đổi không tương thích và thông tin deprecation trước khi xây hồ sơ nâng cấp.
4. [Django 5.0 release notes — Python compatibility](https://docs.djangoproject.com/en/5.0/releases/5.0/#python-compatibility)
   Tra phạm vi dòng Python mà framework liệt kê và giới hạn chính sách patch; dùng cùng hồ sơ phụ thuộc, không thay thế hồ sơ đó.
5. [Django 5.0.1 release notes — Bugfixes](https://docs.djangoproject.com/en/5.0/releases/5.0.1/#bugfixes)
   Tra ghi chú bản vá giữa mốc tính năng và ứng viên, cụ thể sự kiện S08 cần dữ kiện về admin để đánh giá áp dụng.
6. [Django 5.0.2 release notes — Bugfixes](https://docs.djangoproject.com/en/5.0/releases/5.0.2/#bugfixes)
   Tra sự kiện S09 và điều kiện ASGI; đối chiếu phạm vi WSGI hư cấu trước khi gán `N/A` có điều kiện.
