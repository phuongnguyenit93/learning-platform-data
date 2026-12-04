# LANG, LC_* và mức ưu tiên của locale

Một script chạy tốt trên máy phát triển nhưng khi đưa lên CI lại sắp xếp tên tệp khác, dấu phẩy thập phân biến thành dấu chấm, thông báo lỗi đổi từ tiếng Việt sang tiếng Anh hoặc ký tự có dấu hiển thị sai. Cùng lệnh `date` có thể in tên tháng theo hai ngôn ngữ, trong khi `sort` cùng một danh sách lại cho kết quả khác nhau. Đó có thể là tác động của **locale** chứ không phải lỗi của dữ liệu hay của riêng một ngôn ngữ lập trình.

Bài học thuộc chương **Ngôn ngữ và mã hóa** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Chúng ta tập trung vào cách shell và chương trình nhận các biến môi trường `LANG`, `LC_ALL`, `LC_CTYPE`, `LC_COLLATE`, `LC_TIME`, `LC_NUMERIC`, `LC_MESSAGES` và các nhóm `LC_*` khác; xác định thứ tự ưu tiên; chọn locale cho phiên tương tác hoặc một câu lệnh; và chẩn đoán khác biệt khi chạy script trong Bash, POSIX `sh`, PowerShell, container hay CI. Nội dung không phụ thuộc riêng vào runtime của một ngôn ngữ lập trình.

> **Quy tắc trọng tâm:** Khi chương trình sử dụng cơ chế locale POSIX và tôn trọng môi trường, giá trị hiệu lực của **mỗi nhóm locale** thường được chọn theo thứ tự **`LC_ALL` không rỗng → `LC_<nhóm>` không rỗng → `LANG` không rỗng → locale mặc định `C`/`POSIX`**. Đây là quy tắc về **locale categories**, không phải bảo đảm mọi ứng dụng đều dùng cùng ngôn ngữ hoặc cùng mã hóa cho mọi luồng dữ liệu.

## 1. Locale là gì và vì sao shell cần quan tâm?

**Locale** là tập quy ước văn hóa/ngôn ngữ mà chương trình có thể dùng khi định dạng và xử lý dữ liệu. Một locale có thể ảnh hưởng đến:

- Ngôn ngữ của thông báo do chương trình hỗ trợ dịch thuật phát ra.
- Cách hiển thị ngày tháng, tên thứ, tên tháng và định dạng thời gian.
- Dấu thập phân và cách định dạng số ở phần mềm tôn trọng `LC_NUMERIC`.
- Thứ tự sắp xếp và phép so sánh văn bản dựa trên quy tắc đối chiếu.
- Phân loại ký tự theo chữ cái, chữ số hoặc ký tự có dấu.
- Định dạng tiền tệ và một số thông tin theo vùng.
- Lựa chọn character encoding/charmap của những chương trình dùng cơ chế locale tương ứng.

Locale không phải là một hệ thống phiên dịch tự động: nếu ứng dụng không có bản dịch tiếng Việt, `LANG=vi_VN.UTF-8` không thể tự tạo bản dịch. Tương tự, locale không phải phép chuyển mã tệp: đặt một biến environment không làm nội dung đã lưu ở một encoding khác tự biến thành UTF-8.

### 1.1. Ba khái niệm cần phân biệt

| Khái niệm | Câu hỏi nó trả lời | Ví dụ |
| --- | --- | --- |
| **Ngôn ngữ/địa phương** | Thông báo, ngày tháng, số và sort được xử lý theo quy ước nào? | `vi_VN`, `en_US` |
| **Character encoding** | Ký tự được ánh xạ thành byte như thế nào? | UTF-8, UTF-16, Windows-1258 |
| **Terminal rendering** | Terminal giải mã byte và hiển thị glyph ra sao? | Terminal chọn font/encoding, console code page |

Ba lớp này liên quan nhưng **không đồng nhất**. Một chương trình có locale UTF-8 vẫn có thể cố ý đọc tệp ISO-8859-1; một terminal có font hiển thị tiếng Việt chưa chắc script đang xuất UTF-8; một JSON protocol có quy tắc encoding riêng bất kể `LC_TIME`.

### 1.2. Một tên locale nói lên điều gì?

Các tên thường gặp trên hệ dùng libc/POSIX:

```text
C
POSIX
C.UTF-8
en_US.UTF-8
vi_VN.UTF-8
de_DE.UTF-8
```

Tên như `vi_VN.UTF-8` thường mô tả phần ngôn ngữ `vi`, vùng `VN` và codeset `UTF-8`. Một số hệ còn có modifier sau dấu `@`. Tên, alias và bộ locale **được cài sẵn** khác giữa GNU/Linux, BSD, macOS và container. `C.UTF-8` cũng **không phải tên POSIX bắt buộc hiện diện trên mọi hệ**.

Vì vậy, tên locale nhìn có vẻ hợp lệ không bảo đảm hệ thống hỗ trợ nó. Không gán `vi_VN.UTF-8` cho toàn bộ server rồi cho rằng mọi process sẽ dùng thành công.

## 2. Các biến `LANG`, `LC_ALL` và `LC_*` có vai trò khác nhau

`LANG` cung cấp **giá trị mặc định** cho các nhóm locale không bị chỉ định riêng. Các biến `LC_<nhóm>` điều chỉnh **một loại hành vi**. `LC_ALL` có mức ưu tiên cao nhất trong việc lựa chọn locale cho **tất cả các nhóm** theo quy tắc POSIX.

| Biến | Nhóm tác động | Ví dụ ứng dụng |
| --- | --- | --- |
| `LANG` | Fallback cho các nhóm locale | Mặc định theo vùng/ngôn ngữ |
| `LC_ALL` | Override tất cả các nhóm locale | Chạy một công cụ trong môi trường `C` |
| `LC_CTYPE` | Phân loại ký tự và charmap theo locale | Regex character classes, xử lý multibyte |
| `LC_COLLATE` | Quy tắc đối chiếu và sắp xếp chuỗi | `sort`, phạm vi biểu thức trong một số utility |
| `LC_TIME` | Định dạng ngày giờ theo locale | `date`, tên tháng, thứ |
| `LC_NUMERIC` | Dấu thập phân/định dạng số | Một số formatter và chương trình tính toán |
| `LC_MONETARY` | Định dạng giá trị tiền tệ | Phần mềm format tiền tệ |
| `LC_MESSAGES` | Ngôn ngữ thông báo của chương trình hỗ trợ | Thông báo lỗi, bản dịch hệ thống |

Một số hệ, đặc biệt các triển khai GNU, còn hỗ trợ `LC_PAPER`, `LC_NAME`, `LC_ADDRESS`, `LC_TELEPHONE`, `LC_MEASUREMENT`, `LC_IDENTIFICATION`... Đây **không phải danh sách bắt buộc giống nhau trên mọi POSIX implementation**; chỉ dùng category nào được platform/program của bạn thực sự hỗ trợ.

### 2.1. `LANG` không chỉ có nghĩa “ngôn ngữ hiển thị”

`LANG=vi_VN.UTF-8` có thể ảnh hưởng đến **nhiều nhóm** nếu không có override. Ví dụ bạn chỉ muốn tên tháng tiếng Việt nhưng vẫn muốn sort theo thứ tự byte, không nên mặc định rằng `LANG` là nút “đổi ngôn ngữ giao diện” vô hại.

### 2.2. `LC_ALL` không phải một locale mới

`LC_ALL` là biến điều khiển chọn locale với **quyền ưu tiên bao trùm**. Nó không phải một nhóm định dạng riêng tương đương `LC_TIME` hoặc `LC_COLLATE`. Đặt `LC_ALL=C` khiến những nhóm thông thường cùng dùng locale `C` trong phạm vi áp dụng, cho dù `LANG` hoặc `LC_TIME` đang trỏ tên khác.

### 2.3. Biến `LC_*` được hiểu bởi chương trình, không phải shell nào cũng như nhau

Các công cụ POSIX thường dùng dữ liệu locale thông qua C library/OS API, nhưng ứng dụng có thể:

- Không gọi cơ chế chọn locale theo environment.
- Dùng thư viện quốc tế hóa riêng (ICU, Java/.NET hoặc framework).
- Cố định output protocol theo encoding/locale khác.
- Chỉ hỗ trợ một số category và bản dịch.
- Cho phép option/setting riêng ưu tiên hơn environment.

**Đừng xem environment như một phép ép tuyệt đối đối với mọi ứng dụng.** Thứ tự ưu tiên dưới đây là cơ chế **chọn locale category**, sau đó mới đến hành vi của chương trình thực.

## 3. Thứ tự ưu tiên chính xác cho một locale category

Đối với một nhóm X, ví dụ `LC_TIME`:

**Quy tắc tra cứu:**

1. Nếu `LC_ALL` được đặt thành một giá trị **không rỗng**, dùng `LC_ALL`.
2. Nếu không, nếu `LC_TIME` **không rỗng**, dùng `LC_TIME`.
3. Nếu không, nếu `LANG` **không rỗng**, dùng `LANG`.
4. Nếu cả ba không cung cấp giá trị, dùng locale mặc định `C`/`POSIX`.

Dùng cùng quy tắc cho `LC_CTYPE`, `LC_COLLATE`, `LC_NUMERIC`, `LC_MESSAGES` và các category được hỗ trợ. Không có chuyện `LC_TIME` override `LC_NUMERIC`: mỗi biến riêng chỉ nhắm một nhóm, trừ `LC_ALL`.

### 3.1. Sơ đồ quyết định

```text
               Chọn locale cho nhóm X
                         |
                LC_ALL không rỗng?
                   /           \
                 Có            Không
                 |               |
             dùng LC_ALL     LC_X không rỗng?
                              /       \
                             Có      Không
                             |          |
                         dùng LC_X   LANG không rỗng?
                                      /      \
                                     Có      Không
                                     |         |
                                  dùng LANG  dùng C/POSIX
```

### 3.2. Bảng tình huống

Giả sử các locale trong bảng có sẵn trên host:

| `LC_ALL` | `LC_TIME` | `LANG` | Locale chọn cho nhóm thời gian |
| --- | --- | --- | --- |
| Không đặt | Không đặt | `en_US.UTF-8` | `en_US.UTF-8` |
| Không đặt | `vi_VN.UTF-8` | `en_US.UTF-8` | `vi_VN.UTF-8` |
| `C` | `vi_VN.UTF-8` | `en_US.UTF-8` | **`C`** |
| Không đặt | Chuỗi rỗng | `en_US.UTF-8` | `en_US.UTF-8` |
| Không đặt | Chuỗi rỗng | Chuỗi rỗng | `C`/`POSIX` |
| `de_DE.UTF-8` | `vi_VN.UTF-8` | `en_US.UTF-8` | **`de_DE.UTF-8`** |

Không cần học thuộc tên locale trong ví dụ. Điều cần nhớ là **cái nào đang được chọn ở từng bước**. Một máy có thể không cài `vi_VN.UTF-8`, trong trường hợp đó chương trình có thể cảnh báo, lỗi hoặc fallback theo triển khai; bảng chỉ nói về **độ ưu tiên biến**, không bảo đảm một locale name luôn usable.

### 3.3. Unset khác chuỗi rỗng nhưng cả hai đều không chọn locale ở mức đó

Trong shell POSIX:

```sh
unset LC_ALL

# Biến tồn tại với chuỗi rỗng:
LC_TIME=''
export LC_TIME
```

Về lựa chọn locale category theo quy tắc môi trường, một giá trị `LC_TIME` rỗng **không chặn** `LANG` bên dưới. Tuy nhiên sự khác biệt giữa “unset” và “set thành chuỗi rỗng” vẫn có thể quan trọng với những chương trình tự đọc environment mà không dùng quy tắc locale POSIX chuẩn.

## 4. Đọc locale thực tế bằng các công cụ có sẵn

Trên nhiều hệ POSIX/GNU có utility `locale`:

```sh
locale
```

Output thường liệt kê `LANG`, `LC_CTYPE`, `LC_TIME`, `LC_NUMERIC`, `LC_ALL` và các nhóm khác tùy hệ.

### 4.1. Phân biệt environment raw và locale được giải quyết

```sh
printf 'LANG=%s\n' "${LANG-<unset>}"
printf 'LC_ALL=%s\n' "${LC_ALL-<unset>}"
printf 'LC_TIME=%s\n' "${LC_TIME-<unset>}"
```

Đoạn trên in **biến shell/environment trong phiên**; nếu không dùng `export`, một biến shell cục bộ có thể không xuất hiện trong **môi trường của process con**. `locale` là chương trình riêng khi được gọi từ shell, nên nó nhận environment được export; output của nó có thể dùng dấu quote để biểu thị giá trị chọn theo fallback. Đừng nhầm giá trị được in có dấu quote với dấu quote thật nằm trong biến environment.

### 4.2. Xem danh sách locale được hệ thống hỗ trợ

```sh
locale -a
```

`locale -a` thường liệt kê các locale được cài/biết đến trên hệ. Ví dụ hệ tối giản có thể chỉ có `C`, `POSIX` và một tên UTF-8 tùy platform. Một kết quả `locale -a` khác máy đồng nghiệp **không nhất thiết là lỗi**; image/container và OS có thể cài tập locale khác nhau.

### 4.3. Xem charmap/encoding của locale

```sh
locale charmap
```

Ví dụ output có thể là `UTF-8` hoặc một tên codeset khác. Đây là thông tin **charmap theo locale hiệu lực của chương trình `locale`**, không kiểm tra chắc chắn encoding của mọi tệp trên ổ đĩa và không chứng minh terminal đang dùng cùng kiểu decode.

### 4.4. Khi utility `locale` không tồn tại

Một image tối giản hoặc Windows CMD có thể không cung cấp POSIX `locale`. Đừng kết luận `LANG` không tồn tại chỉ vì thiếu utility. Hãy dùng công cụ phù hợp với runtime thực (environment APIs, tài liệu OS/application, chương trình cần kiểm tra) và phân biệt **khả năng của tool** với **cơ chế locale của OS**.

## 5. Demo an toàn nhất: dùng locale `C` cho một lệnh

Trên nhiều shell Unix/POSIX:

```sh
LC_ALL=C date
```

Biến assignment ngay trước command thường đặt `LC_ALL=C` **chỉ trong environment của lần gọi command đó**, không đổi vĩnh viễn locale User/Machine hay mọi terminal khác.

Một ví dụ khác:

```sh
LC_ALL=C sort input.txt
```

**Chú ý:** Đây là ví dụ chạy một công cụ đọc input và tạo output; `input.txt` phải tồn tại nếu thực hành. Không dùng `LC_ALL=C` như giải pháp vạn năng cho dữ liệu Unicode: ở một số công cụ, regex, classification và xử lý multibyte sẽ chuyển sang hành vi phù hợp locale C thay vì hành vi UTF-8.

### 5.1. Chọn locale cho nhóm cụ thể

Để chỉ thay nhóm thời gian:

```sh
LC_TIME=C date '+%A %B %d'
```

Nhưng nếu **`LC_ALL` không rỗng và đã được export** trong environment, `LC_TIME=C` không thắng được nó. Trong trường hợp cần cho phép override riêng, phải xử lý `LC_ALL` có chủ đích, không cứ thêm `LC_TIME` rồi kỳ vọng kết quả đổi.

### 5.2. Ví dụ minh họa sự “đè” của `LC_ALL`

```sh
LC_ALL=C LC_TIME=vi_VN.UTF-8 date '+%A'
```

Giả sử chương trình dùng cơ chế locale POSIX, `LC_ALL=C` vẫn ưu tiên, nên nhóm thời gian dùng `C`. Đoạn này không đòi cài tiếng Việt nếu `C` có hiệu lực, nhưng nếu một chương trình kiểm tra các biến khác theo cách riêng thì vẫn cần xem implementation.

### 5.3. Không gán các biến môi trường tùy tiện ở cấp hệ thống

Một demo dùng `LC_ALL=C command` không tương đương việc thêm `export LC_ALL=C` vào mọi startup file hay sửa `/etc/default/locale`. Phạm vi ảnh hưởng và quyền thay đổi hoàn toàn khác nhau; bài học tập trung vào **quan sát và kiểm soát theo process**, không đòi quản trị máy.

## 6. `LC_CTYPE`: phân loại ký tự và cách chương trình hiểu chuỗi

`LC_CTYPE` liên quan việc xác định một byte sequence biểu diễn ký tự nào trong **locale hiện tại**, và việc phân loại ký tự thành chữ, số, khoảng trắng... theo các API của hệ thống.

Ví dụ các chương trình dùng character classes trong regular expression:

```sh
printf 'A\n9\né\n' | grep '[[:alpha:]]'
```

Nếu chương trình `grep` tôn trọng locale và đang dùng một locale UTF-8 hỗ trợ ký tự liên quan, các chữ cái ngoài ASCII có thể thuộc `[:alpha:]`. Trong locale `C`, nhiều công cụ theo quy tắc ASCII/byte-oriented sẽ xử lý chúng khác.

### 6.1. Character class không tương đương một dãy byte cố định

Cách viết:

```text
[[:alpha:]]
[[:digit:]]
[[:space:]]
```

là **cú pháp lớp ký tự** trong regular expressions được hỗ trợ, không phải mô tả bắt buộc một tập byte giống nhau trong mọi locale. Ý nghĩa `alpha` có thể thay khi `LC_CTYPE` và thư viện regex thay đổi.

### 6.2. `LC_CTYPE=C` không chuyển đổi file Unicode

```sh
LC_CTYPE=C grep '[[:alpha:]]' data.txt
```

Nếu `data.txt` chứa UTF-8, đặt `LC_CTYPE=C` có thể làm thuật toán chỉ nhận diện ASCII/byte theo locale C. **Nội dung file vẫn giữ nguyên byte**. Locale không phải lệnh `iconv`, cũng không chỉnh encoding của terminal.

### 6.3. Hậu quả khi script xử lý tên tệp Unicode

Các utility xử lý pathname trên Unix thường nhận **dãy byte** từ filesystem. Khi tên tệp có ký tự tiếng Việt, một ứng dụng có thể hiển thị nó theo UTF-8, escape byte không hợp lệ hoặc báo lỗi tùy locale/terminal/tool. Không sửa vấn đề chỉ bằng cách bật `LANG` nếu:

- Dữ liệu gốc dùng encoding khác UTF-8.
- Terminal giải mã output bằng encoding không tương ứng.
- Font thiếu glyph.
- Đường truyền/log mang byte không đúng hoặc cắt giữa multibyte sequences.
- Ứng dụng tự chọn encoding độc lập locale.

Hãy lần lượt xác minh **byte gốc → cách decode của chương trình → byte xuất ra → terminal decode/render**.

## 7. `LC_COLLATE`: thứ tự sắp xếp không luôn giống thứ tự byte

`LC_COLLATE` quy định cách đối chiếu chuỗi theo locale trong những công cụ/API hỗ trợ, đặc biệt liên quan đến `sort` và một số xử lý range/regex.

### 7.1. Một ví dụ không phụ thuộc locale ngoài `C`

```sh
printf 'b\nA\na\nB\n' | LC_ALL=C sort
```

Với `C` trên một hệ dùng ASCII-compatible encoding cho các ký tự ví dụ, sort kiểu byte thường cho thứ tự:

```text
A
B
a
b
```

Trong locale ngôn ngữ/vùng khác, chữ hoa/chữ thường có thể được nhóm và đối chiếu theo quy tắc khác. Không lấy một bảng sort duy nhất làm kết quả bảo đảm cho mọi libc/platform.

### 7.2. Chỉ chọn nhóm collation

```sh
printf 'b\nA\na\nB\n' | LC_COLLATE=C sort
```

Nếu không có `LC_ALL` không rỗng, lệnh sort có thể nhận `LC_COLLATE=C` cho **nhóm sắp xếp** trong khi `LC_CTYPE` vẫn theo `LANG` hoặc override riêng. Đây là cách tác động hẹp hơn `LC_ALL=C`.

### 7.3. Sort cho dữ liệu máy và sort cho người dùng khác mục tiêu

| Mục tiêu | Lựa chọn thường hợp lý | Điều cần ghi nhớ |
| --- | --- | --- |
| Pipeline byte-stable theo POSIX tools | `LC_ALL=C sort` hoặc `LC_COLLATE=C` nếu đủ | Thứ tự byte không phải thứ tự ngôn ngữ tự nhiên |
| Danh sách tên hiển thị cho người dùng | Locale phù hợp người dùng và dữ liệu | Kết quả có thể đổi giữa thư viện/phiên bản |
| Phần mềm cần sort có kết quả cross-platform xác định | Thuật toán/collation library với version được pin | Không chỉ trông chờ `LANG` |
| So sánh file nhị phân | Dùng công cụ binary/byte comparison | Locale không thay định nghĩa byte equality |

### 7.4. `sort -u` và chuyện “trùng nhau”

Trong một số triển khai, quy tắc collation có thể ảnh hưởng cách `sort` so sánh và phân biệt chuỗi trong trường hợp có `-u`. Đừng coi `sort -u` là bộ lọc định danh Unicode tổng quát có quy tắc chuẩn hóa NFC/NFD. Nếu ứng dụng yêu cầu phân biệt dữ liệu hoặc khóa ID chính xác theo byte, phải quy định **cách normalize và so sánh** rõ ràng.

## 8. `LC_TIME`: tên ngày/tháng và định dạng thời gian

`LC_TIME` có thể tác động đến các biểu diễn tên thứ, tên tháng và mẫu ngày/giờ của utility tôn trọng locale. Ví dụ:

```sh
LC_TIME=C date '+%A %B %d'
```

`%A` là tên thứ dạng đầy đủ, `%B` là tên tháng đầy đủ và `%d` là ngày trong tháng theo các quy ước của `date` phổ biến. Trong locale `C`, tên ngày/tháng thường ở dạng tiếng Anh theo quy tắc locale C.

### 8.1. Đổi ngôn ngữ mà không đổi giờ máy

Giả sử hệ đã cài `vi_VN.UTF-8` và không có `LC_ALL` override:

```sh
LC_TIME=vi_VN.UTF-8 date '+%A %B'
```

Chương trình có thể xuất tên ngày/tháng theo định nghĩa locale đó. Nếu tên locale chưa được cài, công cụ có thể cảnh báo hoặc không thay đổi như bạn kỳ vọng.

**Quan trọng:** `LC_TIME` không tự đổi timezone, đồng hồ hệ thống hoặc thời điểm Unix timestamp. Những vấn đề đó thuộc **`TZ`, time zone database và ứng dụng**, tách biệt với cách tên ngày/tháng được trình bày.

### 8.2. Khi output là dữ liệu máy, ưu tiên định dạng rõ

Một log hay giao thức không nên dựa vào tên tháng phụ thuộc locale:

```sh
LC_ALL=C date -u '+%Y-%m-%dT%H:%M:%SZ'
```

Trên những implementation `date` có `-u` và các format directives này, kết quả dùng UTC và dạng thời gian có định dạng xác định. `-u` liên quan timezone, `LC_ALL=C` liên quan locale: **hai trách nhiệm khác nhau**.

Với chương trình quan trọng, dùng chuẩn thời gian, timezone và parser được định nghĩa rõ; không xem mẫu shell ngắn là bộ xử lý timezone đầy đủ cho mọi trường hợp.

## 9. `LC_NUMERIC`: dấu chấm và dấu phẩy trong số

Một số chương trình/tầng định dạng theo locale có thể in số thập phân với dấu `.` hoặc `,`, và có thể dùng cách tách nhóm chữ số khác nhau. `LC_NUMERIC` điều khiển nhóm quy ước này **nếu chương trình sử dụng**.

### 9.1. Khi nào việc này gây lỗi?

Ví dụ một ứng dụng báo cáo cho người dùng:

```text
English-style:  1234.50
Một số locale: 1234,50
```

Nếu một pipeline được thiết kế parse trường số theo dấu chấm cố định, việc bất ngờ nhận dấu phẩy sẽ khiến dữ liệu bị hiểu sai. Nhưng CSV dùng dấu phẩy làm delimiter là **quy tắc file format**, không tự được định nghĩa chỉ bởi `LC_NUMERIC`.

### 9.2. Đọc định nghĩa số của locale

Trên những hệ có tiện ích `locale` hỗ trợ:

```sh
locale -k LC_NUMERIC
```

Tùy implementation, output có thể liệt kê các khóa như `decimal_point` và `thousands_sep`. Format/flag `-k` được hỗ trợ theo những hệ tương ứng; nếu thiếu, dùng tài liệu API locale của hệ hoặc công cụ khác, không giả định đây là output portable đồng nhất.

### 9.3. Tránh phỏng đoán mọi `printf` đều tôn trọng cùng một locale

`printf` có thể là shell builtin hoặc external utility; một số triển khai dùng locale để format float, số khác có quy tắc riêng. Ứng dụng như Python/Java/.NET còn có API format theo locale riêng.

Đừng kết luận chỉ từ một phép thử `printf '%.2f'` rằng **mọi** chương trình trên máy có quy tắc dấu thập phân giống nhau. Hãy thử chính utility/runtime mà pipeline dùng.

### 9.4. Tách máy đọc số khỏi người xem số

- **Machine protocol:** Chọn format độc lập locale, ví dụ JSON với số theo cú pháp JSON, parser phù hợp.
- **UI:** Format số theo locale của người dùng sau khi đã có giá trị số đúng.
- **Data import:** Xác định format nguồn trước, không tự suy từ `LANG` của máy đọc.
- **Test:** Chạy với locale khác nhau để phát hiện code vô tình lệ thuộc dấu thập phân.

## 10. `LC_MONETARY` và những nhóm định dạng khác

`LC_MONETARY` cung cấp quy ước định dạng tiền tệ (ký hiệu tiền, dấu phân cách, vị trí ký hiệu, dấu âm...) cho thư viện/chương trình có hỗ trợ. Nó không tự quy định **tỷ giá**, đồng tiền nghiệp vụ đang dùng hay cách làm tròn của hệ thống kế toán.

Ví dụ cùng một số tiền có thể được trình bày khác nhau theo người dùng, nhưng ứng dụng vẫn phải quản lý **currency code và arithmetic** độc lập locale. Không dùng một chuỗi formatted để làm khóa dữ liệu hoặc số tiền tính toán.

Một số category mở rộng như `LC_PAPER`, `LC_MEASUREMENT` có thể mô tả kích thước giấy hoặc quy ước đo lường trong hệ hỗ trợ. Trong hệ tối giản hoặc ngoài GNU, không chắc các category đó tồn tại. Đừng lấy danh sách `locale` trên một bản Linux làm tiêu chuẩn cho mọi OS.

## 11. `LC_MESSAGES`, `LANGUAGE` và ngôn ngữ thông báo

`LC_MESSAGES` là nhóm locale liên quan lựa chọn và định dạng thông báo cho chương trình sử dụng cơ chế dịch thuật tương ứng.

```sh
LC_MESSAGES=C some-command
```

Đây là **mẫu cú pháp**, `some-command` là placeholder cho một công cụ đã được xác định và được phép chạy. Với `C`, thông báo thường trở về ngôn ngữ/chuỗi nguồn của chương trình (nhiều tool hệ thống dùng tiếng Anh), nhưng không có nghĩa mọi application phải có cùng text.

### 11.1. `LANGUAGE` không phải một category `LC_*` theo POSIX

Một số phần mềm, đặc biệt phần mềm dùng **GNU gettext**, có thể tham khảo biến `LANGUAGE` để chọn **thứ tự ưu tiên bản dịch**, ví dụ:

```sh
LANGUAGE='vi:en'
export LANGUAGE
```

Danh sách `vi:en` mang ý nghĩa ưu tiên tìm bản dịch tiếng Việt rồi tiếng Anh theo cơ chế gettext phù hợp. Nhưng:

- `LANGUAGE` là **phần mở rộng**, không phải category POSIX `LC_*` chung.
- Chỉ những chương trình có tích hợp cơ chế tương ứng mới có thể chú ý đến nó.
- Locale `C`/`POSIX` có những ngoại lệ liên quan việc gettext dùng bản dịch.
- Việc chọn catalog theo `LANGUAGE` có thể khác phép giải quyết locale của `LC_MESSAGES`; không áp dụng bảng ưu tiên `LC_ALL → LC_MESSAGES → LANG` một cách máy móc cho **mọi hệ thống dịch thuật**.

### 11.2. Phân biệt “locale nào?” và “bản dịch nào?”

Quy tắc `LC_ALL`, `LC_MESSAGES`, `LANG` xác định **locale category của chương trình POSIX**. Sau đó, cơ chế bản dịch (gettext hoặc framework khác) có thể dùng quy tắc chọn catalog riêng, thậm chí thêm `LANGUAGE`. Hai quá trình **liên quan nhưng không đồng nhất**.

Khi chẩn đoán output tiếng Anh dù `LANG=vi_VN.UTF-8`, cần hỏi:

1. `LC_ALL` hoặc `LC_MESSAGES` có đang override không?
2. Locale tiếng Việt có cài/khả dụng trên host không?
3. Ứng dụng có hỗ trợ dịch và có catalog `vi` không?
4. `LANGUAGE` có được ứng dụng hỗ trợ không, giá trị là gì?
5. Ứng dụng tự đặt language bằng config/option khác không?
6. Đó có phải thông báo cố ý **không dịch** để ổn định log/API không?

Không tự kết luận locale hỏng khi chương trình không có bản dịch.

## 12. Chọn locale cho một lệnh, một phiên và một process con

Về thực hành shell, sự khác biệt giữa **gán biến**, **export** và **gán cho một command** quan trọng không kém quy tắc ưu tiên locale.

### 12.1. Một command: tác động hẹp nhất

```sh
LC_ALL=C sort input.txt
```

Với `sort` được thực thi như chương trình bên ngoài, assignment trước command là một cách truyền environment riêng cho **lần gọi đó**, không ghi vào file cấu hình user hay sửa giá trị môi trường của toàn hệ thống.

### 12.2. Toàn bộ shell con: dùng subshell để không làm nhiễm phiên gốc

```sh
(
  unset LC_ALL
  LANG=C
  LC_TIME=C
  export LANG LC_TIME

  locale
  date '+%A %B'
)
```

Những thay đổi trong dấu ngoặc đơn `( ... )` được thực hiện trong **subshell environment** theo semantics shell POSIX. Sau khi khối kết thúc, shell cha không tự nhận những thay đổi biến ở bên trong.

Nếu bài thử cần locale UTF-8, hãy tra `locale -a` rồi thay `LANG=C` bằng tên có sẵn. Không sử dụng một tên giả định như `vi_VN.UTF-8` nếu image chưa cài nó.

### 12.3. Toàn bộ session interactive: `export` tác động đến lệnh sau

```sh
# Chỉ chạy trong shell demo nếu muốn đổi locale cho lệnh sau:
LANG=C
export LANG
```

Các process con tạo sau thường nhận `LANG=C`. Nhưng nếu `LC_ALL` không rỗng trong environment, `LANG=C` vẫn bị override ở phép chọn locale category.

Một điểm kỹ thuật: một số shell cập nhật quy tắc locale của **builtin/globbing trong chính shell** khi biến thay đổi, còn một số hành vi được cố định ở lúc process/shell khởi tạo. Nếu đang kiểm tra một hành vi nội bộ shell, hãy thử **shell mới** với environment xác định để tránh kết luận nhầm.

### 12.4. Environment trong process con khác environment của shell cha

```sh
LANG=C LC_ALL=C sh -c 'locale'
```

Lời gọi này thường chỉ ảnh hưởng process con `sh` và chương trình `locale` do nó chạy. Chương trình mẹ **không tự đổi biến** vì child đã dùng giá trị khác. Khi một shell rc/profile tự sửa LANG, đó là **logic startup trong child**, không phải User/Machine environment đã đồng bộ ngược.

### 12.5. Một cách loại override trong subshell

Khi muốn thử `LC_TIME` mà shell cha đang có `LC_ALL=C`:

```sh
(
  unset LC_ALL
  LC_TIME=C
  export LC_TIME
  date '+%A %B'
)
```

Bước `unset LC_ALL` không chỉ là trang trí: nếu giữ `LC_ALL` không rỗng, nó vẫn thắng `LC_TIME` theo thứ tự ưu tiên. Khi cần kiểm chứng một locale khác ngoài `C`, trước tiên bảo đảm locale đó có sẵn.

## 13. Vì sao `LANG` đặt rồi nhưng `date`/`sort` không đổi?

Giả sử bạn chạy:

```sh
LANG=vi_VN.UTF-8
export LANG
date '+%A'
```

nhưng kết quả vẫn dùng tên thứ tiếng Anh. Có nhiều giả thuyết:

1. `LC_ALL=C` đã được export và có ưu tiên cao hơn `LANG`.
2. `LC_TIME=C` đã được export và không rỗng.
3. Locale `vi_VN.UTF-8` không được hệ thống cài đặt hoặc có tên khác.
4. Chương trình `date` được thay thế bởi implementation không dùng locale theo cách bạn nghĩ.
5. Lệnh đang chạy ở process/container/remote host khác.
6. Shell/ứng dụng được tạo trước khi environment thay đổi, hoặc tự override bằng startup config.
7. `LANG` chỉ được gán như biến local nhưng chưa export tới chương trình con.
8. Tên thứ được cố ý định dạng theo format hoặc option cố định trong ứng dụng.

### 13.1. Kiểm tra theo thứ tự, không sửa mọi biến cùng lúc

```sh
printf 'LANG=%s\n' "${LANG-<unset>}"
printf 'LC_ALL=%s\n' "${LC_ALL-<unset>}"
printf 'LC_TIME=%s\n' "${LC_TIME-<unset>}"
locale -a
locale
```

Đoạn này **đọc thông tin**. Nếu terminal đang truy cập hệ thống nhạy cảm, không dump toàn bộ environment; chỉ những biến locale cụ thể ở đây thường đủ.

### 13.2. Kiểm tra bằng locale chắc chắn sẵn có

```sh
LC_ALL=C date '+%A %B'
```

Nếu `C` hoạt động nhưng tên locale khác báo lỗi hoặc không làm thay đổi kết quả, ưu tiên điều tra **locale installation và behavior của chương trình**, không tự sửa global `LANG` nhiều lần.

### 13.3. Thứ tự ưu tiên là theo category, không theo thời gian gán

Nếu bạn làm:

```sh
LANG=C
LC_TIME=vi_VN.UTF-8
LC_ALL=C
export LANG LC_TIME LC_ALL
```

thì `LC_ALL` **vẫn** thắng `LC_TIME`, dù bạn gán `LC_TIME` sau hay trước trong file script. Đừng nhầm thứ tự dòng lệnh shell với độ ưu tiên logic của locale variables.

## 14. Không có locale hoặc tên locale không hợp lệ: phản ứng thế nào?

Trong container nhỏ hoặc máy chưa cài locale tiếng Việt, bạn có thể thấy các cảnh báo kiểu:

```text
warning: cannot change locale
locale: Cannot set LC_* to default locale
unsupported locale setting
```

Thông báo cụ thể phụ thuộc shell, libc và ứng dụng; đây chỉ là những **dạng triệu chứng minh họa**, không phải chuỗi bắt buộc.

### 14.1. Cách chẩn đoán không cần quyền quản trị

```sh
locale -a
printf 'LANG=%s\n' "${LANG-}"
printf 'LC_ALL=%s\n' "${LC_ALL-}"
locale charmap
```

Nếu locale mong muốn không nằm trong danh sách, đó là dấu hiệu hệ chưa cung cấp locale ấy theo utility đang dùng. Một image có thể chỉ hỗ trợ `C`/`POSIX`, hoặc thêm `C.UTF-8`/`C.utf8` theo implementation.

### 14.2. Không đồng nghĩa phải cài toàn bộ locale vào CI

Nếu ứng dụng chỉ cần **sort byte-stable** hoặc log theo format xác định, dùng `LC_ALL=C` cho bước cụ thể có thể đủ. Nếu ứng dụng cần **xử lý Unicode theo locale**, cần runtime/codeset được hỗ trợ; khi đó có thể phải chọn image có locale UTF-8 thích hợp hoặc quy định API riêng.

### 14.3. Locale generation khác nhau giữa distro

Các công cụ như `locale-gen`, `localedef` hoặc quản lý gói locale có thể tồn tại trên một số Linux, nhưng tên lệnh, đường dẫn và quyền của chúng không portable. Tạo/cài locale là **thao tác quản trị image/OS**, không nên để một script học tập tự chạy trên máy user.

Nếu cần triển khai production, đưa locale requirement vào **Dockerfile, image definition hoặc provisioning được quản lý**, pin runtime và xác minh kết quả trong image thực tế.

## 15. `C`, `POSIX` và `C.UTF-8` khác nhau ở đâu?

| Tên | Ý nghĩa thực dụng | Lưu ý |
| --- | --- | --- |
| `C` | Locale tối thiểu, thường có, quy tắc truyền thống POSIX | Xử lý ký tự multibyte có thể khác UTF-8 locale |
| `POSIX` | Tên tương đương/được liên hệ với locale C theo POSIX | Phần lớn là alias của hành vi C |
| `C.UTF-8` hoặc `C.utf8` | Locale kiểu C kết hợp charmap UTF-8 trên hệ hỗ trợ | Không thuộc tập locale POSIX bắt buộc trên mọi host |
| `en_US.UTF-8` | Locale tiếng Anh vùng Hoa Kỳ với UTF-8 nếu được cài | Có thể có collation/format khác C |
| `vi_VN.UTF-8` | Locale tiếng Việt vùng Việt Nam với UTF-8 nếu được cài | Không bảo đảm bản dịch cho mọi chương trình |

### 15.1. Vì sao `LC_ALL=C` thường được thấy trong script?

- Tránh sai khác collation khi sử dụng `sort`/`comm` với các công cụ POSIX.
- Làm thông báo của một số công cụ ổn định hơn để người vận hành đọc log.
- Giảm biến thiên trong một số phép so khớp kiểu byte/ASCII.
- Có sẵn trên nhiều môi trường Unix, kể cả image tối giản.

**Đánh đổi:** Nếu chương trình cần phân loại chữ cái Unicode, xử lý upper/lowercase hoặc số theo ngôn ngữ, ép `C` toàn cục có thể làm mất hành vi mong muốn.

### 15.2. `C.UTF-8` không bảo đảm collation giống `C` trên mọi hệ

Một môi trường đặt `LANG=C.UTF-8` có thể dùng UTF-8 làm charmap và giữ một số quy ước đơn giản của locale C. Nhưng **không suy rằng mọi category đều có cùng hành vi byte-order với C**, hoặc mọi host định nghĩa `C.UTF-8` giống nhau.

Khi cần thứ tự byte chính xác cho dữ liệu máy, hãy dùng `LC_COLLATE=C`/`LC_ALL=C` ở bước thích hợp hoặc một algorithm comparator được pin rõ. Khi cần Unicode, chọn runtime được hỗ trợ và kiểm thử với dữ liệu thực.

### 15.3. Unicode normalization là câu chuyện khác

Hai chuỗi nhìn giống nhau như một ký tự có dấu dưới dạng **code point dựng sẵn** và dạng **base letter + combining mark** có thể có byte sequence khác nhau. Chọn `LANG` hay `LC_COLLATE` không tự bảo đảm toàn bộ dữ liệu được normalize NFC/NFD.

Nếu ứng dụng cần các chuỗi Unicode làm khóa, tên tệp hoặc danh tính, phải xác định chính sách normalize và compare trong **application/data model**, không phó mặc cho locale.

## 16. Nguồn cấp locale trong phiên login, shell và chương trình

Một process thường nhận environment khi được khởi chạy; các file shell startup có thể điều chỉnh tiếp. Các nguồn có thể gồm:

- System/user session environment được chuẩn bị lúc đăng nhập.
- Cấu hình của terminal emulator, IDE hoặc launcher.
- Shell profile như `~/.profile`, `~/.bash_profile`, `~/.bashrc` theo mode.
- Environment assignment trong chính script hoặc command.
- Runtime/service manager như systemd, cron, SSH, CI/CD, container.
- Cấu hình riêng hoặc command-line options của ứng dụng.

### 16.1. Interactive shell khác non-interactive script

Một developer có `export LANG=vi_VN.UTF-8` trong `~/.bashrc`, nhưng CI chạy `bash ./job.sh` trong môi trường non-interactive có thể **không đọc rc file** ấy. Khi đó `LANG` có thể khác, kể cả cùng machine/user.

Bài học chung của module runtime/shell là: **không để script lệ thuộc ngầm vào cấu hình tương tác**. Hãy khai báo những biến locale thật sự ảnh hưởng kết quả trong job definition hoặc tại command cần chúng.

### 16.2. Biến được export mới là input environment của child

```sh
LANG=C
sh -c 'printf "LANG=%s\n" "${LANG-unset}"'
```

Nếu `LANG` không được export từ shell hiện tại hoặc đã từng được export trước đó, kết quả có thể khác. Để **bảo đảm** child nhận `LANG=C` từ câu lệnh:

```sh
LANG=C sh -c 'printf "LANG=%s\n" "${LANG-unset}"'
```

Gán trước command là cách rõ ràng hơn để xây dựng ví dụ độc lập trạng thái shell.

### 16.3. Cấu hình ở file không đồng nghĩa có hiệu lực ngay

Nếu bạn sửa một file profile mà **process đã khởi chạy từ trước**, script/chương trình hiện có không tự đọc lại file. Phải xác định startup mode và liệu profile đó có thực sự được source khi tạo process mới.

Ngay cả khi file được nạp, nếu có `LC_ALL`/`LC_*` khác được đặt sau đó hoặc launcher override, kết quả cuối vẫn phải được kiểm tra tại process thực thi.

## 17. Locale trong CI, cron, service và container

| Môi trường | Vì sao locale khác terminal cá nhân? | Thiết kế đáng tin |
| --- | --- | --- |
| CI runner | Image/agent và env của job, không nhất thiết login shell | Khai báo locale/encoding cần thiết tại job |
| Cron | Environment có thể tối giản; shell không tương tác | Không phụ thuộc `~/.bashrc`; set cho lệnh cần |
| systemd service | Environment do service manager/unit cấp | Xác định locale của service, không suy từ terminal |
| Container | Base image có thể không cài locale nhiều ngôn ngữ | Kiểm tra `locale -a` trong image và pin setup |
| SSH command | Client/server có thể truyền hoặc không truyền `LANG`/`LC_*` | Xác minh trên remote process thực |
| IDE task | Task runner có thể không dùng shell/profile như tab tương tác | Kiểm tra config task và environment effective |

### 17.1. Ví dụ chọn locale cho bước CI

```sh
# Lệnh chạy trong job nếu có file dữ liệu:
LC_ALL=C sort input.txt > sorted.txt
```

Đây là ví dụ **ghi file** `sorted.txt`; chỉ chạy trong môi trường test được phép và biết rõ chính sách overwrite. Nếu job còn các bước xử lý Unicode khác, đừng áp `LC_ALL=C` toàn bộ pipeline chỉ để làm sort ổn định.

### 17.2. Container tối giản và charmap

Container có thể dùng `LANG=C` do thiết lập image hoặc do không có locale UTF-8 được cài. Một application kỳ vọng UTF-8 có thể gặp lỗi decode/regex khác nhau. Đôi khi giải pháp là **cấu hình application encoding rõ ràng**, đôi khi là dùng image cung cấp locale UTF-8; cần xem runtime thật.

### 17.3. systemd và cron dùng format cấu hình riêng

Cấu hình kiểu:

```text
LANG=C.UTF-8
LC_TIME=C
```

có thể xuất hiện trong một số file config, nhưng cách parse của **systemd Environment=, EnvironmentFile=, crontab và shell script là khác nhau**. Không tự dùng `source` một file EnvironmentFile của service hay copy nguyên cú pháp vào mọi định dạng mà chưa kiểm chứng.

## 18. SSH và `sudo`: locale có thể bị lọc khi qua ranh giới process

Một lệnh chạy qua SSH hoặc dưới quyền user khác **không nhất thiết nhận locale từ terminal gốc**.

### 18.1. SSH chuyển biến theo chính sách client/server

Một số cấu hình OpenSSH dùng `SendEnv` (client) và `AcceptEnv` (server) để chuyển các biến như `LANG` hoặc `LC_*`. Nhưng server có thể không chấp nhận; remote login profile có thể ghi đè; và tên locale được gửi **chưa chắc có trên máy remote**.

```sh
# Chỉ minh họa, dùng với host được phép truy cập:
# ssh trusted-host 'printf "LANG=%s LC_ALL=%s\n" "$LANG" "$LC_ALL"'
```

Trong lời gọi qua SSH, chuỗi command đi qua các lớp quoting của shell local và remote. Không ghép input người dùng chưa được kiểm soát thành mã shell remote.

### 18.2. `sudo` có thể thay environment

Chính sách `sudo` thường giới hạn những biến được phép giữ lại khi chạy với identity khác. Một command chạy trực tiếp với `LANG=vi_VN.UTF-8` có thể khác command tương ứng chạy qua `sudo`. Không tự chọn `sudo -E` làm phép “sửa locale” vì nó có tác động bảo mật và phụ thuộc policy.

**Quy tắc:** Với job đặc quyền, cấu hình locale bằng cơ chế được **ủy quyền** cho service/runner; xác minh biến bên trong process đích, không chỉ ở terminal user.

## 19. Encoding, locale và terminal là các lớp riêng

`LANG=vi_VN.UTF-8` **không phải lệnh chuyển mã mọi file thành UTF-8**.

```text
File/socket/pipe: dãy byte nguồn
          |
          v
Chương trình đọc: chọn encoding để giải mã
          |
          v
Chương trình xử lý: locale / dữ liệu / nghiệp vụ
          |
          v
Chương trình ghi: chọn encoding cho byte output
          |
          v
Terminal / file consumer: giải mã byte và render/parse
```

Nếu một lớp dùng encoding không tương ứng, kết quả có thể là ký tự thay thế `�` hoặc chuỗi lỗi. `LC_CTYPE` có thể ảnh hưởng các API xử lý ký tự, nhưng không buộc tất cả ứng dụng **tự đoán đúng** encoding của file.

### 19.1. Phân biệt charset và font

- **Encoding/charmap:** ánh xạ ký tự và byte.
- **Unicode:** hệ thống code point và quy tắc liên quan.
- **Font:** glyph mà terminal hiển thị.
- **Locale:** quy ước ngôn ngữ/vùng, collation và cách diễn giải ký tự trong API hỗ trợ.

Một terminal hiển thị tiếng Việt đẹp không bảo đảm output redirect sang file là UTF-8; một file UTF-8 không bảo đảm chương trình đọc nó bằng UTF-8.

### 19.2. Khi cần chuyển encoding thật

Dùng một bộ chuyển mã được hỗ trợ như `iconv` hoặc thư viện encoding của ứng dụng **với encoding nguồn/đích đã được xác minh**. Đặt `LC_ALL=C` không chuyển dữ liệu từ Windows-1258 sang UTF-8. Thử trên bản sao, xác minh kết quả trước khi xử lý file quan trọng.

### 19.3. Unicode normalization không tự xảy ra

Hai chuỗi nhìn giống hệt nhau vẫn có thể gồm các code point khác nhau (dựng sẵn so với combining marks). Locale không tự bảo đảm NFC/NFD cho mọi file/tên file; nếu ứng dụng cần khóa chuỗi Unicode ổn định, phải định nghĩa chính sách normalize/compare **trong data model**.

## 20. CMD/PowerShell trên Windows khác POSIX locale

Trên Windows, CMD và PowerShell sử dụng những cơ chế định dạng/encoding của Windows, .NET và ứng dụng. Không mặc định rằng `LANG` hoặc `LC_ALL` sẽ điều khiển mọi cmdlet giống các POSIX utilities trên Linux.

### 20.1. PowerShell có thể đọc biến nhưng không đồng nghĩa dùng chúng

```powershell
$env:LANG
$env:LC_ALL
$env:LC_TIME
```

Đây là **environment variables**, không phải bằng chứng PowerShell/.NET đang sử dụng POSIX categories để format dữ liệu.

### 20.2. Culture của PowerShell/.NET

```powershell
Get-Culture
Get-UICulture
$PSCulture
$PSUICulture
```

Các giá trị liên quan culture/UI culture của PowerShell/.NET và có thể do OS/runtime/host quyết định. Chúng **không bắt buộc là bản sao của `LANG` hoặc `LC_ALL`**. Một ứng dụng .NET có thể format số theo culture, còn utility POSIX trong WSL lại dựa trên POSIX locale riêng.

### 20.3. Console code page trong CMD

```bat
chcp
```

`chcp` thường hiển thị code page console hiện hành. `chcp 65001` có thể đổi code page theo cơ chế Windows trên console phù hợp, nhưng **không tự chuyển encoding của file**, không bảo đảm mọi executable con dùng UTF-8, và không tương đương đặt `LC_CTYPE=UTF-8`.

PowerShell 5.1, PowerShell 7+, Windows Terminal và ứng dụng native có thể chọn encoding input/output khác nhau. Khi xuất hiện mojibake, kiểm tra **writer, byte output, reader và console** thay vì chỉ sửa `LANG` hoặc `chcp`.

### 20.4. WSL và Git Bash có runtime riêng

WSL Bash chạy môi trường Linux, nơi `LANG`/`LC_*` thường được các công cụ POSIX tôn trọng. Git Bash/MSYS dùng lớp runtime trên Windows và có quy tắc environment/encoding riêng. Một tab Windows Terminal chạy WSL không tự chia sẻ đầy đủ locale với tab PowerShell bên cạnh.

## 21. Thiết kế script ổn định mà vẫn xử lý Unicode đúng

| Tác vụ | Nhu cầu chính | Cách chọn |
| --- | --- | --- |
| `sort`/`comm` theo thứ tự byte | Kết quả ổn định | `LC_COLLATE=C` hoặc `LC_ALL=C` chỉ tại bước cần |
| Tên ngày/tháng cho người dùng | Giao diện theo địa phương | `LC_TIME` phù hợp nếu program hỗ trợ |
| Timestamp log | Format/timezone xác định | Formatter chuẩn và UTC/offset rõ |
| Regex trên chữ Unicode | Phân loại ký tự có ý nghĩa | Runtime/locale UTF-8 và API Unicode |
| JSON hoặc protocol machine-readable | Cú pháp/encoding cố định | Encoder/parser chuẩn, không parse UI |
| Format tiền tệ | Quy ước hiển thị và currency | API format cùng currency code |
| Chọn ngôn ngữ UI | Catalog thực tế | `LC_MESSAGES`, `LANGUAGE` hoặc framework tương ứng |

### 21.1. Chỉ đổi locale cho bước cần thiết

```sh
# Chỉ chạy khi input/output là file thử được phép:
LC_ALL=C sort input.txt > output-sorted.txt

# Hiển thị cho người dùng theo môi trường hiện hành:
date '+%A'

# Timestamp UTC dạng xác định:
LC_ALL=C date -u '+%Y-%m-%dT%H:%M:%SZ'
```

Mẫu `sort` **ghi đè** `output-sorted.txt` nếu file có sẵn. Không nên export `LC_ALL=C` cho toàn bộ phiên chỉ vì một bước sort cần thứ tự byte.

### 21.2. Không parse văn bản tiếng người như API

```sh
# KHÔNG khuyến nghị:
# mytool status | grep 'Success'
```

Ngôn ngữ thông báo có thể thay theo locale, bản dịch và phiên bản tool. Ưu tiên exit status, JSON/structured output hoặc interface máy đọc. Nếu buộc parse text, cố định locale/phiên bản **cho command đó**, tài liệu hóa rủi ro và kiểm tra lỗi.

### 21.3. `LC_ALL=C` không chống command injection

Locale C không tự xử lý path traversal, Unicode confusables, command injection hay filename chứa newline. Script vẫn phải quote tham số như `"$file"`, phân tách data/code, validate input và chạy với quyền thích hợp.

## 22. Bảng chẩn đoán lỗi locale

| Triệu chứng | Nguyên nhân cần kiểm tra | Cách phân biệt |
| --- | --- | --- |
| `LANG` tiếng Việt, `date` vẫn tiếng Anh | `LC_ALL`/`LC_TIME` override; locale chưa cài | Đọc ba biến và `locale -a` |
| `sort` khác giữa CI và máy dev | `LC_COLLATE` khác | So locale trong đúng process |
| `grep` không nhận chữ có dấu | `LC_CTYPE`, regex engine, input encoding | Kiểm tra byte và charmap |
| Dấu thập phân thay đổi | `LC_NUMERIC` hoặc formatter riêng | Kiểm tra category và công cụ |
| Thông báo vẫn tiếng Anh | Không có translation, `LC_MESSAGES` hoặc `LANGUAGE` | Kiểm tra framework/catalog |
| Container báo unsupported locale | Locale name chưa cài | `locale -a` trong image |
| Terminal hiển thị `�` | Decode byte/font/encoding mismatch | So raw bytes với reader |
| SSH command khác local | Environment filtering, remote profile | Xem locale ở remote process |
| `sudo` khác user bình thường | Policy lọc env và user account | Kiểm tra chính sách được ủy quyền |
| PowerShell khác Bash trong WSL | .NET culture vs POSIX locale | `Get-Culture` và `locale` |
| Ép `LC_ALL=C` giúp sort nhưng regex sai | `LC_CTYPE` bị override quá rộng | Giới hạn `LC_COLLATE=C` khi đủ |
| Cron/CI khác terminal | Không đọc startup profile, env khác | Đo trên chính runner/job |

### 22.1. Điều tra từ đúng layer

1. Ghi process, host, shell và **công cụ tạo kết quả**.
2. Phân biệt lỗi **ngôn ngữ**, **format**, **collation** hay **byte encoding**.
3. Đọc `LANG`, `LC_ALL` và `LC_<nhóm>` có liên quan.
4. Xác minh locale name bằng `locale -a` trên đúng OS/container.
5. Kiểm tra `locale charmap` nếu lỗi ký tự/encoding.
6. Tái hiện bằng locale `C` ở phạm vi lệnh nếu phép thử phù hợp.
7. Giải quyết override `LC_ALL` trước khi thử một category riêng.
8. Kiểm tra chương trình có tôn trọng POSIX locale hay dùng API riêng.
9. Nếu có dữ liệu Unicode, xác minh byte input/output và encoding parser.
10. Sửa ở đúng layer rồi kiểm tra lại trong runtime thực.

### 22.2. Phân biệt quan sát với giả thuyết

```text
Observed:
  CI: LC_ALL=C
  Developer: LANG=vi_VN.UTF-8
  sort results differ

Hypothesis:
  Collation locale differs.

Candidate:
  Use LC_COLLATE=C only for this deterministic sort.

Validation:
  Compare exact output bytes in both environments.
```

Không suy từ một biến environment rằng mọi tool sẽ xử lý giống nhau; hậu điều kiện là **kết quả thực của bước cần kiểm chứng**.

## 23. Thử độ ưu tiên mà không cần cài locale mới

Locale `C` hầu như luôn có sẵn, nên có thể dùng nó để thử **cơ chế ưu tiên**. Với bài muốn so sánh hai ngôn ngữ thật, hãy chọn locale đã xuất hiện trong `locale -a`.

### 23.1. Chỉ có `LANG`

```sh
(
  unset LC_ALL LC_TIME
  LANG=C
  export LANG
  locale
)
```

Nhóm thời gian không có `LC_ALL` hoặc `LC_TIME`, nên lấy `LANG=C`. Các nhóm khác vẫn có thể bị biến `LC_*` riêng ảnh hưởng.

### 23.2. `LC_TIME` riêng được chọn trước `LANG`

```sh
(
  unset LC_ALL
  LANG=C
  LC_TIME=C
  export LANG LC_TIME
  locale
)
```

Trong demo cả hai cùng là `C`, nên không nhìn thấy khác biệt qua tên thứ. Nhưng **logic chọn category** ưu tiên `LC_TIME`. Nếu hệ có locale khác, thay `LC_TIME` bằng tên được `locale -a` xác nhận rồi đối chiếu.

### 23.3. `LC_ALL` có mức ưu tiên cao nhất

```sh
(
  LC_ALL=C
  LC_TIME=C
  LANG=C
  export LC_ALL LC_TIME LANG
  locale
)
```

`LC_ALL=C` quyết định locale cho mọi category theo quy tắc POSIX. Thay `LC_TIME` bên dưới bằng một giá trị khác (trên host hỗ trợ) sẽ không thắng `LC_ALL`.

### 23.4. Chuỗi rỗng không chặn fallback

```sh
(
  unset LC_ALL
  LC_TIME=''
  LANG=C
  export LC_TIME LANG
  locale
)
```

`LC_TIME` rỗng nên fallback `LANG=C` được dùng. Unset và giá trị rỗng có thể khác với API tự đọc biến, nhưng trong lựa chọn locale POSIX đều không cung cấp giá trị ở bước này.

### 23.5. Không có ba biến liên quan

```sh
(
  unset LC_ALL LC_TIME LANG
  locale
)
```

Đối với category thời gian, thứ tự ưu tiên dẫn tới `C`/`POSIX`. Đối với category khác, phải xem biến `LC_<category>` tương ứng, không tự kết luận mọi category đều cùng fallback.

**Vì sao dùng `( ... )`?** Để các phép gán/`unset` chỉ nằm trong một subshell, tránh làm đổi giá trị của phiên chính. Subshell **không cách ly filesystem hay network**; ví dụ chỉ sử dụng các lệnh đọc thông tin.

## 24. Playbook khắc phục theo nguyên nhân

1. Xác định vấn đề là **thông báo**, **sort**, **ngày tháng**, **định dạng số** hay **encoding**.
2. Xác định command nào, shell nào và process/container nào đang tạo kết quả.
3. Đọc `LANG`, `LC_ALL` và `LC_<category>` liên quan ngay tại process đó.
4. Đọc `locale -a` khi platform cung cấp utility, không giả định tên locale luôn có sẵn.
5. Áp thứ tự **`LC_ALL` → category → `LANG` → `C`**.
6. Nếu lỗi ký tự, kiểm tra charmap và encoding của **byte dữ liệu**.
7. Phân biệt chương trình POSIX locale với .NET culture, Windows code page hoặc thư viện application.
8. Thử override **cho một command** hoặc trong subshell, không thay machine-wide.
9. Kiểm thử trường hợp thiếu locale, thiếu bản dịch, non-ASCII và không có TTY.
10. Xác nhận hậu điều kiện trên **runner/host thực tế**, không chỉ terminal phát triển.

| Nhu cầu | Phạm vi sửa thường phù hợp |
| --- | --- |
| Sort byte-stable | `LC_COLLATE=C` cho riêng bước sort |
| Một utility cần output human text cố định | Locale riêng cho utility; ưu tiên structured API |
| Container thiếu UTF-8 locale mà ứng dụng cần | Image/runtime provisioning có version |
| Terminal của user cần giao diện ngôn ngữ địa phương | Cấu hình session/ứng dụng, không đè CI |
| Timestamp log không phụ thuộc ngôn ngữ | Format chuẩn, timezone rõ, parser đúng |
| PowerShell và WSL cho format khác nhau | Xác định .NET culture và POSIX locale theo runtime |

Tránh tự chỉnh `/etc/locale.conf`, `/etc/default/locale`, Registry, profile người khác hoặc cài các gói locale lên máy production chỉ để quan sát một ví dụ về precedence.

## 25. Bài thực hành có đáp án

**Nguyên tắc:** Các ví dụ chỉ đọc thông tin hoặc thay environment trong process/subshell. Không chỉnh locale toàn máy hay profile người khác. Tên locale ngoài `C` là tình huống giả định có sẵn trên host.

### Bài A — Ba biến cùng có giá trị

```text
LANG=en_US.UTF-8
LC_TIME=vi_VN.UTF-8
LC_ALL=C
```

**Đáp án:** Locale của category thời gian là `C` vì `LC_ALL` có mức ưu tiên cao nhất.

### Bài B — Không có `LC_ALL`

```text
LANG=en_US.UTF-8
LC_TIME=vi_VN.UTF-8
LC_ALL=(unset)
```

**Đáp án:** Category thời gian chọn `vi_VN.UTF-8` nếu locale có sẵn; các category khác vẫn có thể fallback theo `LANG`.

### Bài C — `LC_TIME` rỗng

```text
LANG=en_US.UTF-8
LC_TIME=""
LC_ALL=(unset)
```

**Đáp án:** Category thời gian lấy `LANG=en_US.UTF-8` vì chuỗi rỗng không chặn fallback.

### Bài D — Cả ba không được đặt

```text
LANG=(unset)
LC_TIME=(unset)
LC_ALL=(unset)
```

**Đáp án:** Category thời gian fallback `C`/`POSIX`; chưa đủ thông tin để kết luận về các category khác.

### Bài E — Sort byte-stable

```sh
LC_COLLATE=C sort input.txt
```

**Đáp án:** Nếu `LC_ALL` không override, chỉ nhóm collation được cố định thành `C` cho lệnh sort. Các category khác vẫn có thể theo `LANG` hoặc `LC_*` riêng.

### Bài F — Vì sao đổi `LC_TIME` không có tác dụng?

```sh
LC_TIME=vi_VN.UTF-8 date '+%A'
```

**Giả sử:** Shell cha đã export `LC_ALL=C`.

**Đáp án:** `LC_ALL` thắng `LC_TIME`. Phải loại override trong phạm vi thử nghiệm trước khi kiểm tra nhóm thời gian.

### Bài G — Messages và numeric có thể khác nhau?

```text
LANG=vi_VN.UTF-8
LC_MESSAGES=en_US.UTF-8
LC_NUMERIC=C
LC_ALL=(unset)
```

**Đáp án:** Category messages chọn `en_US.UTF-8`, numeric chọn `C`, các category còn lại có thể theo `LANG`. Chương trình vẫn phải hỗ trợ locale tương ứng.

### Bài H — `locale -a` kiểm tra gì?

```sh
locale -a
```

**Đáp án:** Các locale hiện có theo hệ/utility. Không tự kết luận mọi tên dạng `xx_YY.UTF-8` luôn được cài sẵn.

### Bài I — `locale charmap` có chứng minh file UTF-8?

```sh
locale charmap
```

**Đáp án:** Không. Nó phản ánh charmap của locale hiệu lực cho utility, không phải byte encoding của mọi file.

### Bài J — Đổi `LANG` có tự dịch chương trình?

**Đáp án:** Không. Tool phải có translation catalog và tích hợp cơ chế dịch; nhiều chương trình cố định message hoặc dùng config ngôn ngữ riêng.

### Bài K — `LC_ALL=C` đặt sai phía của pipeline

```sh
LC_ALL=C printf 'b\nA\n' | sort
```

**Đáp án:** Assignment chỉ áp cho command `printf` ở **bên trái**, không tự áp vào `sort` ở bên phải. Muốn sort theo `C`, viết:

```sh
printf 'b\nA\n' | LC_ALL=C sort
```

### Bài L — `LANGUAGE=vi:en` là POSIX category?

**Đáp án:** Không. Đây là cơ chế ưu tiên bản dịch được những ứng dụng như GNU gettext hỗ trợ; không áp dụng cho mọi phần mềm hoặc thay đổi quy tắc chọn `LC_NUMERIC`/`LC_TIME`.

### Bài M — `LC_COLLATE=C` có đổi timezone?

**Đáp án:** Không. Nó liên quan collation; timezone được xử lý riêng qua `TZ`/OS/app. `LC_TIME` cũng chủ yếu điều khiển cách trình bày ngày giờ, không sửa đồng hồ hệ thống.

### Bài N — `LC_NUMERIC` có đổi grammar JSON?

**Đáp án:** Không. JSON có grammar cho số độc lập locale. Một encoder chuẩn không nên sinh JSON với dấu phẩy thập phân chỉ vì người dùng đổi locale.

### Bài O — `C.UTF-8` có mặt trên mọi Unix?

**Đáp án:** Không. `C`/`POSIX` là cơ sở portable hơn; `C.UTF-8` là locale cụ thể của implementation, cần xem `locale -a`.

### Bài P — `C.UTF-8` có chắc sort giống `C`?

**Đáp án:** Không thể khẳng định trên mọi implementation. Nếu cần sort byte-ordered, chọn `LC_COLLATE=C` hoặc định nghĩa comparator phù hợp.

### Bài Q — Vì sao đổi `LC_CTYPE` có thể đổi regex?

```sh
grep '[[:alpha:]]' input.txt
```

**Đáp án:** `[:alpha:]` có thể phụ thuộc phân loại ký tự của locale và regex engine. Ứng dụng cần xử lý chữ có dấu phải có encoding/locale phù hợp.

### Bài R — `LANG=C` đã export, child có chắc nhận không?

**Đáp án:** Thường có nếu child được tạo với environment kế thừa và launcher không override. Tuy nhiên `LC_ALL`/category riêng cũng có thể được export và thắng `LANG` ở lúc chọn locale.

### Bài S — `LC_TIME=C` làm thay file UTF-8 không?

**Đáp án:** Không. Nó thay quy tắc locale nhóm thời gian của chương trình sử dụng, không chuyển mã byte của file.

### Bài T — Bash tương tác và cron có dùng cùng `LANG`?

**Đáp án:** Không được giả định. Cron có environment/startup khác; phải đọc giá trị trong đúng job và khai báo yêu cầu script nếu cần.

### Bài U — SSH gửi locale nhưng remote không nhận

**Đáp án:** Kiểm tra cả phía client (`SendEnv`), server (`AcceptEnv`), startup config remote và tập locale được cài. Không suy locale remote từ terminal local.

### Bài V — `sudo` làm mất `LC_TIME`

**Đáp án:** Policy lọc environment có thể loại biến. Cấu hình locale ở lớp job/service phù hợp với quyền được cấp, không lách chính sách bằng cách giữ toàn bộ environment.

### Bài W — Container chỉ có `C` và `POSIX`

**Đáp án:** Tên `vi_VN.UTF-8` không tự khả dụng. Kiểm tra image; nếu ứng dụng cần locale UTF-8 cụ thể, chọn/cấu hình image cung cấp nó qua quy trình deploy.

### Bài X — Tiếng Việt hiển thị `�` dù `LANG` đúng

**Đáp án:** Có thể byte nguồn, decoder, output encoding hoặc terminal không khớp. `LANG` đúng không chứng minh cả đường đi của byte là UTF-8.

### Bài Y — PowerShell trên Windows có biến `LANG`

```powershell
$env:LANG = 'vi_VN.UTF-8'
Get-Culture
```

**Đáp án:** Không bảo đảm `Get-Culture` thay giá trị tương ứng. .NET/PowerShell culture và POSIX environment locale là cơ chế khác nhau.

### Bài Z — `chcp 65001` có đổi file Windows-1258 thành UTF-8?

**Đáp án:** Không. Code page console không chuyển mã file có sẵn; cần xác định encoding nguồn và dùng converter/reader phù hợp.

### Bài AA — Cùng locale nhưng app format ngày khác nhau

**Đáp án:** App có thể sử dụng option riêng, framework date formatting hoặc fixed protocol. Kiểm tra implementation, không chỉ giá trị `LANG`.

### Bài AB — `LC_ALL=C` làm sort ổn nhưng xử lý Unicode khác

**Đáp án:** Locale C ảnh hưởng cả `LC_CTYPE`. Chỉ giới hạn `LC_COLLATE=C` cho sort khi đủ, giữ bước xử lý Unicode trong môi trường cần thiết.

### Bài AC — Có thể dùng message text để quyết định status?

```sh
# Không khuyến nghị:
# mytool status | grep 'Success'
```

**Đáp án:** Text có thể được dịch theo locale. Dùng exit status/structured output của chương trình. Nếu bất khả kháng, cố định format/locale và test đủ trường hợp lỗi.

### Bài AD — Cách giải quyết lỗi khác locale đáng tin cậy nhất?

**Đáp án:** Ghi bằng chứng ở process thực → đọc `LC_ALL`, category, `LANG` → kiểm tra locale được cài → phân biệt encoding với formatting → sửa **phạm vi tối thiểu** → kiểm chứng output và mã lỗi trong runner thật.

## 26. Câu hỏi tự kiểm tra

1. **Locale là gì?** Tập quy ước ngôn ngữ/vùng mà chương trình có thể dùng để xử lý/hiển thị.
2. **Locale có tự chuyển encoding của file không?** Không.
3. **`LANG` có vai trò gì?** Giá trị fallback cho các category không bị override.
4. **`LC_ALL` có ưu tiên thế nào?** Cao nhất trong phép chọn locale categories POSIX.
5. **`LC_TIME` ảnh hưởng nhóm nào?** Quy ước định dạng thời gian/ngày tháng.
6. **`LC_NUMERIC` liên quan gì?** Dấu thập phân và cách biểu diễn số theo locale của tool hỗ trợ.
7. **`LC_COLLATE` dùng để làm gì?** Quy tắc đối chiếu/sắp xếp chuỗi.
8. **`LC_CTYPE` ảnh hưởng gì?** Charmap và phân loại ký tự trong API hỗ trợ.
9. **`LC_MESSAGES` liên quan gì?** Locale của thông báo do chương trình hỗ trợ bản dịch sử dụng.
10. **`LC_MONETARY` có phải tỷ giá không?** Không, nó liên quan định dạng tiền tệ.
11. **`LC_ALL=C` và `LC_TIME=vi_VN.UTF-8` cùng tồn tại, ai thắng?** `LC_ALL`.
12. **`LC_ALL` unset, `LC_TIME` đặt, `LANG` đặt, ai thắng cho thời gian?** `LC_TIME`.
13. **`LC_TIME` rỗng thì sao?** Fallback `LANG`, nếu `LC_ALL` không rỗng thì `LC_ALL` vẫn thắng.
14. **Không có biến locale liên quan thì fallback gì?** `C`/`POSIX`.
15. **`LC_ALL` là một category riêng có dữ liệu định dạng không?** Không; nó override các category.
16. **Có phải mọi locale `vi_VN.UTF-8` đều được cài?** Không; kiểm tra `locale -a`.
17. **`C.UTF-8` có phải tên locale POSIX bắt buộc không?** Không.
18. **`C` và `C.UTF-8` giống mọi category không?** Không được giả định.
19. **`locale` cho biết gì?** Các setting/category locale theo utility/platform.
20. **`locale -a` cho biết gì?** Locale được hệ thống/utility biết.
21. **`locale charmap` có chứng minh encoding của file không?** Không.
22. **`locale -k LC_NUMERIC` có luôn portable đồng nhất không?** Không; kiểm tra implementation.
23. **Làm sao đặt locale chỉ cho một command?** Ví dụ `LC_ALL=C sort file`.
24. **Đặt `LC_ALL=C` trước command đầu pipeline có ảnh hưởng command sau không?** Không tự động.
25. **`export LANG` giúp gì?** Đưa giá trị vào environment của child theo quy tắc shell.
26. **Thay biến trong subshell có đổi shell cha không?** Thông thường không.
27. **`LC_ALL=C` có an toàn cho mọi xử lý Unicode không?** Không; nó có thể thay `LC_CTYPE`.
28. **Regex `[[:alpha:]]` có thể phụ thuộc locale không?** Có, theo utility/regex engine.
29. **`LC_TIME` có tự đổi timezone không?** Không; `TZ`/OS/app là lớp khác.
30. **`LANGUAGE` là POSIX `LC_*` category không?** Không; đây là extension được một số framework dịch như GNU gettext dùng.
31. **`LANG=vi_VN.UTF-8` có bảo đảm bản dịch tiếng Việt không?** Không; tool cần có catalog/hỗ trợ.
32. **`sort -u` có tự normalize Unicode NFC/NFD không?** Không thể xem là công cụ normalize tổng quát.
33. **SSH có bảo đảm chuyển `LANG`/`LC_*` qua server không?** Không; phụ thuộc cấu hình.
34. **`sudo` có thể lọc `LC_ALL` không?** Có, theo chính sách environment.
35. **CI có phải đọc `~/.bashrc` của developer không?** Không thể giả định.
36. **`Get-Culture` PowerShell có bắt buộc bằng `$env:LANG` không?** Không.
37. **`chcp` trên CMD có cùng cơ chế `LC_CTYPE` không?** Không.
38. **Vì sao không parse output `Success` làm giao thức?** Text có thể thay theo locale/phiên bản.
39. **Dùng `LC_ALL=C` có thay việc quote filename không?** Không.
40. **Nguyên tắc sửa locale đáng tin là gì?** Đo trên đúng runtime, phân biệt category/encoding, sửa phạm vi nhỏ và xác minh hậu điều kiện.

## 27. Checklist cấu hình locale an toàn, dễ kiểm tra

### 27.1. Đọc đúng loại cấu hình

- [ ] Đã xác định **shell/interpreter, process, host/container và OS** đang chạy command?
- [ ] Đã phân biệt locale với encoding tệp và rendering terminal?
- [ ] Đã biết `LANG` là fallback, không phải override cao nhất?
- [ ] Đã biết `LC_ALL` không rỗng thắng các category và `LANG`?
- [ ] Đã kiểm tra đúng `LC_<category>` của tác vụ thay vì xem mọi biến cùng vai trò?
- [ ] Đã hiểu một category rỗng không chặn fallback theo POSIX?
- [ ] Đã kiểm tra biến shell có được **export** cho chương trình con không?
- [ ] Đã dùng `locale -a` để xác minh tên locale thực sự khả dụng khi có utility?
- [ ] Đã dùng `locale charmap` đúng mục đích và không nhầm với encoding file?
- [ ] Đã phân biệt category POSIX phổ biến với `LC_*` mở rộng tùy hệ?
- [ ] Đã kiểm tra `LANGUAGE` chỉ áp dụng khi ứng dụng/framework hỗ trợ?
- [ ] Đã tránh khẳng định mọi chương trình sẽ tự dùng locale từ environment?

### 27.2. Cố định output nhưng không phá Unicode

- [ ] Đã quyết định output nào dành cho **người dùng** và output nào là **giao thức máy đọc**?
- [ ] Đã dùng locale chỉ cho **bước cần thiết**, không ép `LC_ALL=C` toàn hệ thống?
- [ ] Với sort, đã biết `LC_COLLATE=C` khác việc override toàn bộ categories?
- [ ] Với regex/Unicode, đã kiểm tra `LC_CTYPE` và encoding input?
- [ ] Với ngày giờ, đã tách `LC_TIME` khỏi `TZ` và timezone của dữ liệu?
- [ ] Với số, đã kiểm tra formatter có thực sự tôn trọng `LC_NUMERIC`?
- [ ] Với tiền tệ, đã xử lý currency code và arithmetic riêng khỏi locale?
- [ ] Với JSON/CSV/log, đã quy định format, encoding và parser theo protocol?
- [ ] Không parse message text có thể được dịch nếu có structured API?
- [ ] Đã nhận diện dữ liệu Unicode cần normalization khi làm khóa hay so sánh?
- [ ] Đã tránh dùng locale C như cơ chế thay thế quote/validate/sanitize input?

### 27.3. Triển khai qua shell, CI và OS

- [ ] Đã thử cùng command trong interactive và non-interactive environment nếu liên quan?
- [ ] Đã tránh phụ thuộc vào profile/alias cá nhân để cấp locale cho CI?
- [ ] Đã kiểm tra `LC_ALL`/category trong **runtime CI/container thật**?
- [ ] Đã xác định base image có locale UTF-8 mong muốn hay không?
- [ ] Đã kiểm tra cấu hình cron/systemd theo parser riêng của chúng?
- [ ] Đã xác minh locale ở remote host thay vì chỉ xem local SSH client?
- [ ] Đã cân nhắc chính sách lọc environment của `sudo` hoặc service manager?
- [ ] Đã hiểu PowerShell/.NET culture không đồng nhất với locale POSIX?
- [ ] Đã hiểu CMD `chcp` không phải `LC_CTYPE` và không chuyển mã file có sẵn?
- [ ] Đã xác định WSL/Git Bash/Windows PowerShell có runtime khác nhau khi so sánh?
- [ ] Đã tránh sửa file locale system-wide hoặc Registry khi chỉ cần một lệnh thử?

### 27.4. Xác minh kết quả

- [ ] Đã dùng **input mẫu** có ký tự ASCII và non-ASCII thích hợp?
- [ ] Đã thử locale `C` khi cần đường đối chứng ổn định?
- [ ] Đã thử trường hợp category override bị `LC_ALL` chặn?
- [ ] Đã thử locale không được cài và xử lý lỗi phù hợp?
- [ ] Đã kiểm tra output byte khi sự cố là encoding, không chỉ xem hình hiển thị?
- [ ] Đã kiểm tra mã thoát, stderr và format stdout sau thay đổi?
- [ ] Đã ghi đúng công cụ/version/runtime để tái hiện trên máy khác?
- [ ] Đã tách điều đã **quan sát** khỏi giả thuyết nguyên nhân?
- [ ] Đã có cách khôi phục environment nếu thực hành trong shell hiện tại?
- [ ] Đã giữ quyền tối thiểu và không làm lộ secret trong log chẩn đoán?

**Ghi nhớ:** `LANG` cung cấp locale mặc định, `LC_<category>` ghi đè riêng từng nhóm và `LC_ALL` không rỗng ghi đè **mọi nhóm** theo quy tắc POSIX: **`LC_ALL → LC_<category> → LANG → C/POSIX`**. Những biến này có thể làm thay đổi collation, phân loại ký tự, ngày giờ, số hoặc thông báo, nhưng **không tự đổi byte của file, không bảo đảm có bản dịch, và không áp dụng giống hệt cho mọi runtime**. Hãy chọn locale cho phạm vi nhỏ nhất đáp ứng mục tiêu, kiểm tra tên locale được cài, phân biệt POSIX locale với Windows culture/code page và luôn xác minh kết quả ngay trong process/CI/container thực tế.
