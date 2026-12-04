# Ảnh hưởng của locale tới sắp xếp và so khớp

Một script chạy đúng trên máy phát triển nhưng kiểm thử thất bại trong CI vì danh sách tệp xuất ra theo thứ tự khác. Một lệnh `grep '[a-z]'` bất ngờ so khớp thêm ký tự ngoài bảng chữ cái ASCII. Một script đếm giá trị duy nhất lại cho kết quả khác khi chuyển ngôn ngữ hệ thống. Hoặc trong PowerShell, các chuỗi khác dấu và khác chữ hoa/chữ thường được sắp xếp theo quy tắc văn hóa thay vì thứ tự mã ký tự.

Những hiện tượng ấy thường liên quan **locale** — bộ quy tắc về ngôn ngữ/vùng được process và thư viện sử dụng khi xử lý văn bản. Locale có thể ảnh hưởng **thứ tự sắp xếp (collation)**, **phân loại ký tự**, **chuyển chữ hoa/thường**, **biểu diễn số/ngày giờ** và các thông báo. Vì vậy, cùng một tập byte hoặc Unicode strings có thể tạo ra kết quả khác nhau tùy môi trường, phần mềm, thư viện và dữ liệu Unicode đang cài.

Bài **“Ảnh hưởng của locale tới sắp xếp và so khớp”** thuộc chương **Ngôn ngữ và mã hóa**, trong module `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT`. Module hướng tới làm chủ shell, đường dẫn, quoting, biến môi trường, stdin/stdout/stderr, pipeline và mã thoát; thực hành Bash, PowerShell và môi trường Windows để tự động hóa **an toàn, có thể kiểm chứng**. Bài này tập trung vào cách xác định **quy tắc so sánh được áp dụng**, thay vì dự đoán thứ tự chuỗi bằng cảm giác đọc ngôn ngữ tự nhiên.

> **Nguyên tắc cốt lõi:** Khi viết script cho máy đọc kết quả, phải chọn rõ hợp đồng so sánh: **theo byte**, **theo mã Unicode**, hay **theo ngôn ngữ/văn hóa cụ thể**. `LC_ALL=C` là lựa chọn hữu ích cho một số pipeline văn bản cần hành vi POSIX ổn định; nó **không** có nghĩa là “sắp tiếng Việt đúng”. Nếu cần so sánh ngôn ngữ tự nhiên, phải dùng locale/collator phù hợp, kiểm tra dữ liệu Unicode và chấp nhận rằng phiên bản thư viện có thể làm thay đổi kết quả.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **byte sequence**, **Unicode code point**, **grapheme**, **chữ hoa/thường** và **collation order**.
- Giải thích `LC_COLLATE` ảnh hưởng việc sắp xếp, so sánh chuỗi và range expression ở các công cụ tuân theo locale như thế nào.
- Giải thích `LC_CTYPE` ảnh hưởng phân loại ký tự, mã hóa đa byte và case conversion.
- Phân biệt `LANG`, `LC_ALL` và các biến `LC_*`; hiểu quy tắc ưu tiên.
- Quan sát locale hiện có bằng `locale`, `locale -a` và kiểm tra encoding theo khả năng hệ thống.
- Tạo phép thử **chỉ thay locale của process con**, không sửa cấu hình ngôn ngữ toàn máy.
- Dùng `LC_ALL=C sort` khi cần thứ tự byte có thể tái hiện theo hợp đồng ASCII/UTF-8.
- Nhận diện sự khác biệt giữa `sort` thông thường, `sort -n`, `sort -V`, `sort -f`, `sort -u` và `sort -s`.
- Hiểu vì sao biểu thức `[a-z]` và `[[:lower:]]` không hoàn toàn tương đương trong mọi locale.
- Xác định ảnh hưởng của locale đến `grep -i`, `awk`, `sed`, `tr`, Bash `[[ ... =~ ... ]]` và glob patterns.
- Nhận biết Unicode **normalization**: hai chuỗi hiển thị giống nhau không nhất thiết có cùng dãy code points/bytes.
- Phân biệt yêu cầu **tìm kiếm không phân biệt hoa/thường**, **không phân biệt dấu**, **so sánh Unicode chính xác** và **thứ tự từ điển theo văn hóa**.
- Thực hiện so sánh culture-aware và ordinal bằng PowerShell/.NET khi cần.
- Hiểu những khác biệt do Windows, WSL, macOS, GNU/Linux và phiên bản ICU/libc mang lại.
- Thiết kế pipeline CI/automation không phụ thuộc locale của máy đang chạy một cách ngẫu nhiên.
- Xử lý lỗi sắp xếp, group, deduplicate hoặc lọc tên file bằng phép thử có kiểm soát.
- Hoàn thành các bài thực hành có đáp án và checklist xác minh kết quả.

## 2. Locale không phải một “bảng chữ cái” duy nhất

Một locale có thể gồm nhiều nhóm quy tắc. Hai nhóm trực tiếp nhất với bài này là:

| Nhóm | Vai trò chính | Ví dụ câu hỏi |
| --- | --- | --- |
| `LC_COLLATE` | Thứ tự so sánh/sắp xếp chuỗi và các quy tắc liên quan collating sequence | `a` và `A` đứng trước/sau thế nào? `á` có gần `a` không? |
| `LC_CTYPE` | Phân loại ký tự, mã hóa ký tự và quy tắc chữ hoa/thường theo thư viện | `é` có thuộc `[:alpha:]` không? Case matching ra sao? |
| `LC_NUMERIC` | Dấu thập phân, nhóm chữ số theo môi trường | Input `1,5` có nghĩa số 1.5 hay text? |
| `LC_TIME` | Ngày/giờ/tháng theo locale | Tháng viết bằng ngôn ngữ nào? |
| `LC_MESSAGES` | Thông báo từ các tool có hỗ trợ dịch | Lỗi `sort`/`grep` được in bằng ngôn ngữ nào? |
| `LC_MONETARY` | Biểu diễn tiền tệ | Ký hiệu/định dạng tiền tệ |
| `LC_ALL` | Override chung các nhóm `LC_*` khi được thiết lập | Muốn chạy một command theo locale C |
| `LANG` | Giá trị fallback cho category chưa được đặt riêng | Mặc định process nên dùng locale gì? |

Các category khác cũng có thể tồn tại tùy POSIX/libc/OS. Không phải mọi chương trình đều tuân theo tất cả category, và một số runtime có hệ thống globalization riêng như .NET/ICU.

## 3. Unicode, encoding và collation là ba lớp khác nhau

~~~mermaid
flowchart LR
    A["Byte stream trong file"] --> B["Decode bằng character encoding"]
    B --> C["Unicode characters / code points"]
    C --> D["Normalization nếu có chủ đích"]
    D --> E{"Comparison strategy"}
    E --> F["Ordinal / binary"]
    E --> G["Culture-aware collation"]
    F --> H["Sort / Match / Group"]
    G --> H
~~~

Ví dụ người dùng nhìn thấy hai tên:

~~~text
café
café
~~~

Chúng có thể được biểu diễn theo hai cách:

- `café` với chữ `é` là một code point tiền tổ hợp (ví dụ U+00E9).
- `cafe` cộng dấu sắc kết hợp U+0301 ngay sau `e`.

Hai chuỗi có thể **nhìn giống nhau** nhưng dãy code points và UTF-8 bytes khác nhau. Một **so sánh byte** có thể coi chúng khác; một collation văn hóa có thể coi chúng có mức tương đương nhất định; một phép normalize rõ ràng có thể đưa chúng về cùng một dạng nếu phù hợp.

### Không đánh đồng

- **Encoding UTF-8** nói cách Unicode được mã hóa thành bytes; không định nghĩa thứ tự từ điển tiếng Việt.
- **Normalization NFC/NFD** nói cách biểu diễn Unicode canonical; không tự có nghĩa “bỏ dấu”.
- **Collation** nói cách so sánh thứ tự/equivalence theo quy tắc được chọn.
- **Case folding** nói cách xử lý chữ hoa/thường; không tự có nghĩa bỏ dấu hoặc xem mọi từ tương đương.

Đây là các lớp có thể kết hợp nhưng **không thay thế nhau**.

## 4. Thứ tự ưu tiên `LC_ALL`, `LC_*` và `LANG`

Với nhiều ứng dụng POSIX tuân theo locale environment, thứ tự quyết định category được mô hình hóa như:

1. Nếu `LC_ALL` được đặt thành giá trị không rỗng, nó **ghi đè tất cả category**.
2. Nếu không có `LC_ALL` hiệu lực, category cụ thể như `LC_COLLATE` hoặc `LC_CTYPE` được dùng khi có giá trị không rỗng.
3. Nếu category riêng không được đặt, `LANG` là fallback.
4. Nếu các giá trị phù hợp không được chỉ định, hệ thống có các giá trị mặc định thường liên quan locale `C`/`POSIX`.

Ví dụ:

~~~bash
LANG=en_US.UTF-8 LC_COLLATE=C sort
~~~

Ở đây `LC_COLLATE=C` yêu cầu sort dùng quy tắc collation C dù các category khác có thể kế thừa từ `LANG`.

Nhưng:

~~~bash
LC_ALL=vi_VN.UTF-8 LC_COLLATE=C sort
~~~

nếu locale `vi_VN.UTF-8` tồn tại và hợp lệ, **`LC_ALL` ưu tiên hơn `LC_COLLATE`** nên việc đặt `LC_COLLATE=C` không có hiệu lực mong muốn.

### Đặc biệt: `LANGUAGE`

Trong một số môi trường GNU gettext, `LANGUAGE` ảnh hưởng lựa chọn **ngôn ngữ thông báo**, có logic riêng; nó **không phải biến để đặt collation**. Đừng dùng `LANGUAGE=vi` rồi kỳ vọng `sort` sẽ sắp tên theo tiếng Việt.

## 5. Quan sát locale thực tế

Trên Linux/macOS/Unix-like, bắt đầu bằng:

~~~bash
locale
~~~

Kết quả thường liệt kê các category và giá trị đang được chọn, ví dụ:

~~~text
LANG=en_US.UTF-8
LC_CTYPE="en_US.UTF-8"
LC_COLLATE="en_US.UTF-8"
LC_NUMERIC="en_US.UTF-8"
LC_ALL=
~~~

Đây chỉ là **minh họa**, không phải output phải có trên máy bạn.

### Liệt kê locale được cài

~~~bash
locale -a
~~~

Bạn có thể thấy tên như:

~~~text
C
POSIX
C.utf8
en_US.utf8
vi_VN.utf8
~~~

**Không phải host nào cũng có những locale này.** Tên có thể khác chữ hoa/thường, dấu gạch dưới hoặc cách viết `UTF-8`/`utf8`; container tối giản có thể chỉ có `C`/`POSIX`.

### Quan sát riêng các biến môi trường

~~~bash
printf 'LANG=%s\n' "${LANG-<unset>}"
printf 'LC_ALL=%s\n' "${LC_ALL-<unset>}"
printf 'LC_COLLATE=%s\n' "${LC_COLLATE-<unset>}"
printf 'LC_CTYPE=%s\n' "${LC_CTYPE-<unset>}"
~~~

Lưu ý `locale` trình bày locale **có hiệu lực** theo cách utility đó, còn `printf` trên chỉ in **giá trị các biến trong shell**. Hai góc nhìn khác nhau có ích khi muốn biết `LC_ALL` đang override gì.

## 6. Mã hóa ký tự đang sử dụng

Với hệ có utility `locale` phù hợp:

~~~bash
locale charmap
~~~

Lệnh này có thể in tên character encoding hiệu lực, ví dụ `UTF-8` hoặc `ANSI_X3.4-1968`.

### Vì sao quan trọng?

Một process dùng locale `C` có thể xử lý nhiều thao tác theo đơn vị bytes/ASCII, trong khi process dùng locale UTF-8 phù hợp có thể hiểu nhiều byte tạo thành một ký tự.

Ví dụ trong Bash, biểu thức length của một chuỗi có chữ có dấu có thể chịu ảnh hưởng bởi `LC_CTYPE`:

~~~bash
value='é'
printf 'length in current shell=%s\n' "${#value}"
~~~

Đổi locale của một **process con** không tự thay `LC_CTYPE` của shell hiện tại đang thực hiện phép mở rộng `${#value}`. Để so sánh, chạy cùng phép thử bên trong hai Bash processes được khởi động với môi trường khác nhau.

**Không dùng `LC_ALL=C` cho mọi trường hợp Unicode** nếu bạn cần phân loại/ký tự học tự nhiên. Hãy chọn locale UTF-8 có sẵn, hoặc sử dụng Unicode-aware API với dữ liệu đúng encoding.

## 7. Đặt locale tạm thời cho một command

Cách rõ ràng nhất để tạo phép thử giới hạn phạm vi:

~~~bash
printf '%s\n' 'a' 'A' 'b' 'B' | LC_ALL=C sort
~~~

`LC_ALL=C` đứng trước **lệnh `sort`** và chỉ tác động environment cho lần gọi command đó trong cách dùng thông thường của shell. Nó không ghi tệp cấu hình User/Machine, không sửa locale toàn máy.

So sánh với việc export biến ra môi trường shell:

~~~bash
export LC_ALL=C
sort
~~~

Cách này có thể ảnh hưởng **nhiều lệnh kế tiếp** trong cùng shell và child processes. Trong terminal tương tác, không nên thay đổi lâu dài khi chỉ cần một phép thử.

### Đừng đặt biến ở nhầm vế của pipe

Không đạt mục tiêu đổi locale cho sort:

~~~bash
LC_ALL=C printf '%s\n' 'a' 'A' | sort
~~~

Assignment ở đây áp dụng cho `printf`, còn `sort` có thể dùng locale khác.

Đúng:

~~~bash
printf '%s\n' 'a' 'A' | LC_ALL=C sort
~~~

**Quy tắc:** Xác định **process nào** thực hiện so sánh. Đặt locale ở process đó hoặc toàn bộ pipeline một cách có chủ đích.

## 8. Locale `C` và `POSIX`: cách bắt đầu có thể tái hiện

`C` và `POSIX` là những locale cơ bản được POSIX xác định. Trong các công cụ như `sort` trên hệ Unix-like, đặt `LC_ALL=C` thường đem lại thứ tự so sánh byte theo quy tắc locale C, hữu ích cho file text ASCII hoặc UTF-8 khi yêu cầu **thứ tự byte**.

Ví dụ:

~~~bash
printf '%s\n' 'b' 'A' 'a' 'B' | LC_ALL=C sort
~~~

Trên hệ dùng ASCII/UTF-8 bytes quen thuộc, kết quả dự kiến thường là:

~~~text
A
B
a
b
~~~

### Vì sao đây không phải thứ tự từ điển tiếng Việt?

Locale C không cố xếp `A` và `a` gần nhau theo cảm nhận ngôn ngữ tự nhiên. Thứ tự dựa trên biểu diễn byte, và UTF-8 mã hóa nhiều chữ có dấu bằng byte sequences nhiều phần.

**Dùng `LC_ALL=C` khi hợp đồng muốn byte order**, ví dụ tạo một manifest reproducible theo tên file ASCII/UTF-8. Đừng dùng nó như tiêu chuẩn sắp tiếng Việt cho UI.

### `C.UTF-8` không được đồng nhất với `C`

Một số hệ có locale `C.UTF-8` hoặc `C.utf8`. Nó thường hỗ trợ UTF-8 trong `LC_CTYPE`, còn collation cụ thể phụ thuộc implementation. Không giả định `C.UTF-8` được POSIX bảo đảm có ở mọi host hay **giống hệt `LC_ALL=C`** trong mọi phép xử lý ký tự.

## 9. Locale tiếng Việt, tiếng Anh và thứ tự văn hóa

Một locale như `vi_VN.UTF-8` khi được hỗ trợ có thể áp dụng quy tắc sắp xếp phù hợp với tiếng Việt; `en_US.UTF-8` có thể áp dụng quy tắc tiếng Anh. Tuy nhiên thứ tự thực tế còn phụ thuộc:

- Bộ dữ liệu collation của libc/ICU.
- Phiên bản OS/runtime.
- Cách xử lý case, dấu, ký tự ghép và punctuation.
- Dạng Unicode normalization của dữ liệu.
- Tool có thực sự gọi hàm so sánh theo locale không.
- Giá trị `LC_ALL`/`LC_COLLATE` tại thời điểm chạy.

### Thử trên locale có sẵn

~~~bash
printf '%s\n' 'Anh' 'anh' 'Ánh' 'ánh' 'an' |
  LC_ALL=vi_VN.UTF-8 sort
~~~

Lệnh minh họa này **chỉ chạy được nếu locale đó đã được cài**. Nếu thấy warning locale không tồn tại hoặc tool fallback, đó không phải dữ liệu chứng minh “tiếng Việt sắp như C”.

### Bài học quan trọng

Đừng viết unit test khẳng định một thứ tự chi tiết giữa tất cả chuỗi Unicode dưới `vi_VN.UTF-8` mà không **pin nền tảng và thư viện collation**. Với bài toán nghiệp vụ cần thứ tự xác định trên mọi máy, định nghĩa chiến lược comparator cùng phiên bản dữ liệu Unicode.

## 10. So sánh cùng input với nhiều locale

Một phép thử có giá trị nên:

1. Dùng đúng một input.
2. Chỉ thay locale của **lệnh sort**.
3. Ghi nhận locale có được hỗ trợ không.
4. Quan sát kết quả.
5. Tránh tự sửa cấu hình locale của hệ thống để “làm test qua”.

Ví dụ:

~~~bash
printf '%s\n' 'z' 'Z' 'a' 'A' 'á' 'à' |
    LC_ALL=C sort
~~~

Trên máy **đã có** locale UTF-8 mong muốn:

~~~bash
printf '%s\n' 'z' 'Z' 'a' 'A' 'á' 'à' |
    LC_ALL=en_US.UTF-8 sort
~~~

Không cam kết hai kết quả sẽ khác trên mọi tập dữ liệu hoặc mọi implementation; mục tiêu là xác định **thứ tự do environment tạo ra**, không đoán trước output.

### Bảng quan sát gợi ý

| Thuộc tính | Điều phải ghi nhận |
| --- | --- |
| Input | Đúng byte/Unicode strings nào |
| Process | `sort`/`grep` của implementation nào |
| Locale | `LC_ALL`, `LC_COLLATE`, `LC_CTYPE` |
| Encoding | UTF-8 hay thứ khác |
| Version | Tool, libc/ICU/OS khi cần reproducibility |
| Output | Thứ tự/equivalence thực tế |
| Exit status | Chạy thành công hay lỗi locale/permission |

## 11. `sort` dùng collation hay sort byte?

Lệnh `sort` trên Unix-like thường dùng category `LC_COLLATE` khi so sánh các dòng text. Nếu muốn việc so sánh dựa trên byte theo locale C:

~~~bash
printf '%s\n' 'B' 'a' 'A' 'b' | LC_ALL=C sort
~~~

Nếu muốn thử theo locale khác có sẵn, thay `LC_ALL` cho process `sort`.

### Bảng phân biệt

| Nhu cầu | Hướng xử lý |
| --- | --- |
| Thứ tự bytes xác định trên file UTF-8 | `LC_ALL=C sort` với đầu vào/encoding được kiểm soát |
| Thứ tự từ điển ngôn ngữ tự nhiên | Locale/collator tương ứng, pin version khi cần |
| Sắp theo numeric value | `sort -n` hoặc parser số có kiểu |
| Sắp theo version | `sort -V` trên implementation hỗ trợ |
| Sắp theo trường CSV thực | CSV parser, không cắt cột tùy tiện bằng whitespace |
| Giữ thứ tự của các dòng có key bằng nhau | `sort -s` khi implementation hỗ trợ, kết hợp comparator đã xác định |

**Không phải cứ có `sort` là byte order.** `sort` mặc định không có bảo đảm giống nhau giữa các locale được cài trên những máy khác nhau.

## 12. Thứ tự và điều kiện tương đương khi so sánh chuỗi

Một comparator có thể cho biết:

- Chuỗi A đứng trước B.
- Chuỗi A đứng sau B.
- Chuỗi A và B được xem là tương đương **ở mức so sánh đang dùng**.

Trong một số collation, hai chuỗi khác bytes có thể có giá trị so sánh tương đương ở một mức quy tắc; một công cụ có thể dùng **tie-breaker** để tạo ra thứ tự cuối cùng.

### Vì sao `sort -u` có thể gây bất ngờ?

`sort -u` loại những bản ghi được coi là trùng theo **các quy tắc của implementation, key options và collation**. Vì vậy nó không nên được dùng như “bộ khử trùng lặp Unicode có định nghĩa chính xác của doanh nghiệp” nếu bạn chưa quyết định rõ:

- So sánh bytes hay strings sau normalization?
- Có phân biệt chữ hoa/thường không?
- Có phân biệt dấu không?
- Có so theo toàn dòng hay chỉ một key?
- Nếu nhiều bản ghi tương đương, giữ bản nào?

~~~bash
printf '%s\n' 'a' 'A' 'á' 'a' |
    LC_ALL=C sort -u
~~~

Trong `C`, `a` và `A` thường khác nhau; hai dòng `a` giống bytes thì được loại trùng theo khóa full-line mặc định.

### Không suy rằng `uniq` dùng mọi quy tắc giống `sort -u`

`uniq` chủ yếu xử lý **các dòng giống nhau/liền kề** theo cơ chế của nó; nhiều hệ triển khai có quy tắc so sánh và option khác `sort`. Nếu cần dedup có đặc tả nghiêm ngặt, hãy xác định comparator và key, rồi kiểm thử trên implementation sử dụng, không coi `sort -u` và `sort | uniq` tương đương tuyệt đối ở mọi trường hợp.

## 13. `sort -s` ổn định không có nghĩa độc lập locale

Ví dụ:

~~~bash
printf '%s\n' 'teamA 2' 'teamB 2' 'teamC 1' |
    LC_ALL=C sort -s -k2,2
~~~

`-s` (stable) theo những implementation phổ biến giúp giữ tương đối thứ tự đầu vào **khi các khóa so sánh bằng nhau**, thay vì dùng toàn dòng làm bước phân xử cuối.

Nhưng:

- Nếu bạn **đổi locale**, quan hệ giữa các khóa có thể đổi.
- Nếu dữ liệu đầu vào được đọc từ một nguồn có thứ tự bất định, stable sort **giữ bất định đó** cho những bản ghi đồng khóa.
- Nếu `-k` chọn sai trường (do spaces/quotes/CSV), stable sort không sửa ý nghĩa dữ liệu.
- Nếu cần byte-identical output từ nhiều nguồn, phải có tie-breaker deterministic và input schema rõ ràng.

### Một ví dụ với collation key

~~~bash
printf '%s\n' 'A 1' 'a 2' |
    LC_ALL=C sort -s -k1,1
~~~

Kết quả theo C khác hành vi có thể gặp trong locale văn hóa có quan hệ case-insensitive ở mức so sánh tương ứng. Không hard-code kỳ vọng Unicode khi chưa pin implementation.

## 14. `sort -f` và collation case-insensitive

Một số phiên `sort` hỗ trợ `-f` hoặc `--ignore-case` để yêu cầu **fold chữ hoa và chữ thường** khi so sánh:

~~~bash
printf '%s\n' 'alpha' 'ALPHA' 'Beta' 'beta' |
    LC_ALL=C sort -f
~~~

Nếu yêu cầu này dùng với locale UTF-8, tập chữ được case-fold và quy tắc so sánh có thể khác.

### Không nhầm ignore-case với ignore-accent

- `A` và `a` là khác **case**.
- `a` và `á` là khác **dấu/diacritic**.
- `á` tiền tổ hợp và `a` + combining mark là khác **Unicode representation**.

Bật case-insensitive không tự bỏ dấu, và bỏ dấu không đồng nghĩa normalize Unicode.

### Cần xét cả tie-breaking

Dưới một comparator case-insensitive, hai strings khác bytes có thể so sánh tương đương. `sort` có thể còn sử dụng tie-breaker theo implementation; nếu thứ tự giữa những dòng này quan trọng, hãy định nghĩa quy tắc phụ hoặc chọn stable sort và kiểm soát input order.

## 15. `sort -d`, `sort -b` và ký tự được xem xét

Một số option sắp xếp ảnh hưởng đến **những ký tự nào được dùng cho comparison**, không chỉ locale:

~~~bash
printf '%s\n' 'a-1' 'a 2' 'a_3' |
    LC_ALL=C sort -d
~~~

`-d` là kiểu dictionary order trên các implementation hỗ trợ, thường chỉ xét một số lớp ký tự như letters/digits/blanks theo quy tắc locale.

~~~bash
printf '%s\n' ' a' 'a' '  a' |
    LC_ALL=C sort -b
~~~

`-b` yêu cầu bỏ qua leading blanks khi lấy key/so sánh theo semantics của sort được dùng.

### Vì sao locale và option phải được đọc cùng nhau?

Hai command:

~~~bash
sort
sort -d
~~~

có thể sắp khác nhau **dù locale giống nhau** vì các ký tự tham gia comparison khác. Tương tự, option `-f` thay cách case được đánh giá.

Nếu một report cần thứ tự có thể kiểm chứng, ghi rõ **locale + options + key + input encoding**, không chỉ ghi “đã sort”.

## 16. `LC_CTYPE` và lớp ký tự trong regex

`LC_CTYPE` liên quan tới:

- Ký tự được xem là chữ cái, chữ thường/chữ hoa, chữ số hoặc khoảng trắng.
- Cách biểu diễn nhiều byte của ký tự theo locale.
- Một số hành vi case conversion/case-insensitive matching.

Với POSIX regex, lớp ký tự `[[:alpha:]]` hoặc `[[:lower:]]` được xác định theo quy tắc locale hiện tại của engine.

### Ví dụ đọc-only

~~~bash
printf '%s\n' 'abc' 'ABC' 'ábc' '123' |
    LC_ALL=C grep -E '^[[:alpha:]]+$'
~~~

Trong locale `C` trên môi trường ASCII/UTF-8 thông dụng, `[:alpha:]` thường nhận diện chữ cái ASCII, không nhất thiết xem `á` là một alpha character.

Với locale UTF-8 thích hợp có hỗ trợ phân loại Unicode:

~~~bash
printf '%s\n' 'abc' 'ABC' 'ábc' '123' |
    LC_ALL=vi_VN.UTF-8 grep -E '^[[:alpha:]]+$'
~~~

Lệnh thứ hai chỉ là phép thử **khi locale đã cài**. Không giả định tất cả `grep` implementations có cùng Unicode classification hoặc cùng kết quả trong mọi version.

## 17. `[a-z]` không phải synonym portable cho “mọi chữ thường”

Một regex:

~~~bash
grep -E '^[a-z]+$'
~~~

trông như “chỉ các chữ a..z”. Nhưng ý nghĩa của **range expression** `[a-z]` có thể chịu ảnh hưởng bởi collation/regex engine/locale trong một số môi trường. Nó không phải một đặc tả chung cho “all lowercase Unicode letters”.

### Ba nhu cầu khác nhau

| Nhu cầu | Cách mô tả chính xác |
| --- | --- |
| Chỉ các ký tự ASCII từ `a` tới `z` | Định nghĩa kiểm tra ASCII hoặc dùng `LC_ALL=C` ở tool tương thích |
| Tất cả chữ thường theo locale | `[[:lower:]]` với locale đã chọn và implementation xác định |
| Tất cả chữ thường Unicode theo chuẩn cụ thể | Unicode-aware regex/library, pin Unicode version |

Ví dụ kiểm tra ASCII trên công cụ POSIX được kiểm soát:

~~~bash
printf '%s\n' 'abc' 'ábc' 'ABC' |
    LC_ALL=C grep -E '^[a-z]+$'
~~~

Nếu dữ liệu có Unicode, `LC_ALL=C` chỉ giúp xác định ý nghĩa **ASCII/byte** của phép thử, không có nghĩa chương trình có thể xử lý mọi loại chữ cái Unicode trong tên người.

## 18. POSIX character classes dễ hiểu hơn nhưng vẫn cần locale

Một số lớp ký tự:

| Lớp POSIX | Ý tưởng |
| --- | --- |
| `[[:alpha:]]` | Alphabetic characters theo classification |
| `[[:lower:]]` | Lowercase letters |
| `[[:upper:]]` | Uppercase letters |
| `[[:digit:]]` | Digit characters theo implementation |
| `[[:alnum:]]` | Alphanumeric |
| `[[:space:]]` | Whitespace |
| `[[:blank:]]` | Horizontal blanks theo rules |
| `[[:punct:]]` | Punctuation |
| `[[:print:]]` | Printable |
| `[[:cntrl:]]` | Control characters |

Ví dụ:

~~~bash
printf '%s\n' 'hello' 'HELLO' 'xin chào' '123' |
    LC_ALL=C grep -E '^[[:lower:]]+$'
~~~

Trong C locale thông thường, `hello` khớp, còn chuỗi có space và byte UTF-8 ngoài ASCII không khớp đầy đủ.

### Chú ý dấu ngoặc kép

Cú pháp `[[:lower:]]` có **hai lớp ngoặc vuông** vì nó là một POSIX character class bên trong bracket expression.

~~~text
Đúng:   [[:lower:]]
Sai:    [:lower:]
~~~

`[:lower:]` ở ngoài có thể chỉ là các ký tự `:`, `l`, `o`, ... tùy regex; không được hiểu như class chuẩn.

## 19. `grep -i` và tác động của locale lên case-insensitive matching

~~~bash
printf '%s\n' 'alpha' 'ALPHA' 'AlPhA' |
    LC_ALL=C grep -i '^alpha$'
~~~

Trong môi trường ASCII thông thường, `-i` cho phép match các biến thể chữ hoa/thường.

Nhưng với các ngôn ngữ ngoài ASCII, ví dụ những ký tự có case mapping phức tạp, hành vi `grep -i` phụ thuộc:

- `LC_CTYPE`/locale effect.
- Regex engine và thư viện case conversion.
- Encoding dữ liệu vào.
- Phiên bản Unicode data.
- Những special cases ngôn ngữ (ví dụ tiếng Thổ Nhĩ Kỳ).

### Không suy rằng ignore-case là ignore-accent

~~~bash
printf '%s\n' 'cafe' 'café' 'CAFE' |
    LC_ALL=C grep -i '^cafe$'
~~~

Khi yêu cầu chỉ nhận ASCII `cafe` không phân biệt case, đây là phép thử phù hợp. Nhưng `café` thường **không** tự khớp với `cafe` vì có dấu sắc.

Nếu mục tiêu tìm kiếm không phân biệt dấu, phải định nghĩa một **accent-insensitive comparison/search** rõ bằng thư viện phù hợp, thay vì chỉ thêm `-i`.

## 20. Regex anchors và Unicode không giải quyết mọi vấn đề identifier

Một rule như:

~~~bash
grep -E '^[[:alpha:]][[:alnum:]_]*$'
~~~

có thể hữu ích để lọc tên biến/tên định danh **theo locale/tool cụ thể**. Nhưng nó không đảm bảo chuỗi hợp lệ làm:

- Linux pathname.
- Windows filename.
- Bash variable name.
- PowerShell parameter.
- URL slug.
- Tên username trong ứng dụng.
- Unicode identifier theo chuẩn ngôn ngữ lập trình cụ thể.

**Validation phải theo dữ liệu đích.** Một tên có Unicode letter hợp lệ theo `LC_CTYPE` không mặc nhiên hợp lệ trong một shell variable; POSIX shell variable names có quy tắc syntax riêng.

### Khi cần ASCII-only slug

Dùng một tập ký tự được định nghĩa rõ, với `LC_ALL=C` cho công cụ POSIX đang kiểm tra:

~~~bash
printf '%s\n' 'user_01' 'người_dùng' 'TEAM_02' |
    LC_ALL=C grep -E '^[A-Za-z_][A-Za-z_0-9]*$'
~~~

Đây là một **ASCII identifier policy** minh họa, không phải kiểm tra bảo mật đầy đủ cho mọi resource.

## 21. Bash `[[ ... =~ ... ]]` và locale

Bash có cú pháp regex matching riêng:

~~~bash
name='alpha_01'

if [[ $name =~ ^[[:alpha:]_][[:alnum:]_]*$ ]]; then
    printf 'matches\n'
fi
~~~

Bash và regex engine sử dụng quy tắc locale/character classification theo implementation. Vì vậy kết quả của biểu thức có POSIX classes có thể thay theo `LC_CTYPE`.

### Quan sát trong process Bash riêng

~~~bash
LC_ALL=C bash -c '
  value="alpha_01"
  if [[ $value =~ ^[[:alpha:]_][[:alnum:]_]*$ ]]; then
    printf "match\n"
  else
    printf "no match\n"
  fi
'
~~~

Quy tắc shell quoting cũng quan trọng: quoting toàn bộ biểu thức regex ở phía phải của `=~` có thể làm thay đổi ý nghĩa special regex characters trong Bash phiên bản hiện đại. Không tự copy cú pháp của `grep -E` vào Bash `[[ ... =~ ... ]]` rồi mặc định handling giống hệt về quote và capture groups.

### `BASH_REMATCH`

Khi dùng regex groups trong Bash:

~~~bash
value='user_42'
if [[ $value =~ ^([A-Za-z_]+)_([0-9]+)$ ]]; then
    printf 'prefix=%s number=%s\n' "${BASH_REMATCH[1]}" "${BASH_REMATCH[2]}"
fi
~~~

`BASH_REMATCH` chứa kết quả match groups theo cơ chế Bash. Với data không đáng tin, đừng lấy việc regex match thành công làm bằng chứng path an toàn hoặc command an toàn.

## 22. Bash glob pattern và `LC_COLLATE`

Bash sử dụng **pathname expansion (glob)** cho patterns như:

~~~bash
printf '%s\n' [a-z]*
~~~

Trong các phiên bản và cấu hình Bash nhất định, **range expression** như `[a-z]` có thể chịu ảnh hưởng của collation. Ngoài ra, thứ tự tên file được mở rộng còn chịu ảnh hưởng của locale/implementation; **đừng mặc định thứ tự file trả về của glob là thứ tự byte ổn định trên mọi host**.

### Một tình huống khó

Một CI job dự kiến xử lý chỉ các file bắt đầu bằng ASCII lowercase:

~~~bash
for path in [a-z]*; do
    printf '%s\n' "$path"
done
~~~

Ở locale khác, tập filename được match có thể khác do range semantics. Ngoài ra nếu **không có filename nào match**, Bash mặc định có thể giữ nguyên literal pattern; loop sẽ nhận text `[a-z]*` chứ không phải đường dẫn có thật.

### Thiết kế rõ hơn

Nếu đây là một policy ASCII-only trong môi trường Bash cụ thể:

~~~bash
LC_ALL=C bash -c '
  shopt -s nullglob
  for path in [a-z]*; do
    printf "%s\n" "$path"
  done
'
~~~

`nullglob` giúp không có match thì vòng lặp không duyệt pattern literal. Ví dụ này vẫn cần xét **working directory, symlinks, loại file và thứ tự glob** tùy mục đích nghiệp vụ.

### Một giới hạn khác: locale của child không thay glob ở parent

Không đạt mục tiêu nếu pathname glob được mở rộng bởi shell hiện tại:

~~~bash
LC_ALL=C printf '%s\n' [a-z]*
~~~

Bash **có thể mở rộng `[a-z]*` trước khi `printf` được chạy**. Assignment `LC_ALL=C` đặt cho `printf` không thay giai đoạn glob của shell đang parse câu lệnh. Để kiểm soát expansion bằng locale, dùng **một Bash process riêng** được khởi chạy trong locale mong muốn, hoặc thiết lập locale hợp lệ cho đúng shell và khôi phục sau.

## 23. `globasciiranges`: tùy chọn Bash có phiên bản

Trên một số phiên bản Bash hiện đại, `globasciiranges` làm cho range patterns trong pathname glob/pattern matching dùng cách diễn giải ASCII truyền thống cho các endpoint phù hợp, thay vì locale collation cho range.

Kiểm tra trước:

~~~bash
shopt globasciiranges
~~~

Khi được hỗ trợ:

~~~bash
shopt -s globasciiranges
~~~

### Không suy rộng quá mức

- Đây là **Bash shell option**, không phải environment variable `LC_COLLATE`.
- Không bắt `grep`, `sort` hay các thư viện khác cũng dùng ASCII ranges.
- Tùy chọn có thể không tồn tại trên Bash cũ; ví dụ macOS system Bash đời cũ khác Bash mới cài riêng.
- Vẫn cần xét `nocaseglob`/`nocasematch`, `LC_CTYPE`, kết quả glob không match và working directory.
- Nếu tool yêu cầu tập filename tuyệt đối chính xác, vẫn nên kiểm tra từng string bằng predicate rõ hoặc API filesystem thích hợp.

Đừng sửa global user startup profile chỉ để bật tùy chọn này cho một phép thử.

## 24. Bash `case` và `nocasematch`

Bash có cú pháp pattern matching:

~~~bash
value='File.TXT'

case $value in
  *.txt) printf 'lowercase extension\n' ;;
  *.TXT) printf 'uppercase extension\n' ;;
  *)     printf 'other\n' ;;
esac
~~~

Pattern matching của shell khác regex của `grep` và khác string comparison của `sort`, dù tất cả có thể chịu ảnh hưởng locale theo cách riêng.

### Bật case-insensitive có chủ đích

Trong Bash có option `nocasematch` cho `case` và một số conditional string-pattern matching:

~~~bash
shopt -s nocasematch

value='File.TXT'
case $value in
  *.txt) printf 'match\n' ;;
esac

shopt -u nocasematch
~~~

Nếu script có nhiều logic phụ thuộc case, hãy **giới hạn phạm vi bật/tắt**, tránh gây thay đổi cho những phép match khác.

### Ignore-case không bằng normalization

Không mặc định `*.txt` trong nocasematch xử lý mọi Unicode case transformation hoặc bỏ dấu như một bộ search engine ngôn ngữ tự nhiên. Với filename quốc tế, quy tắc cần được thiết kế và kiểm thử theo OS/filesystem.

## 25. `tr`, `awk` và `sed` không có hành vi Unicode thống nhất

Các công cụ dòng lệnh thường dùng để biến đổi văn bản:

~~~bash
printf '%s\n' 'abc ABC' | LC_ALL=C tr '[:lower:]' '[:upper:]'
~~~

~~~bash
printf '%s\n' 'Alpha' 'beta' |
    LC_ALL=C awk '/^[[:upper:]]/ { print }'
~~~

~~~bash
printf '%s\n' 'Alpha' 'beta' |
    LC_ALL=C sed -n '/^[[:upper:]]/p'
~~~

Trong các ví dụ ASCII, chúng minh họa character classification và case conversion theo locale C.

### Vì sao không coi chúng là thư viện Unicode duy nhất?

- `tr` trên những implementation khác nhau có hỗ trợ multibyte/Unicode conversion khác nhau.
- `awk` tồn tại nhiều implementation (mawk, gawk, BSD awk, ...), các chức năng regex/case conversion có chi tiết riêng.
- `sed` có regex engine, encoding/locale và option khác theo platform.
- `grep` và Bash `[[ =~ ]]` không nhất thiết xử lý mọi Unicode special case giống nhau.
- Một thay đổi `LC_CTYPE` có thể làm số bytes/ký tự tham gia matching khác.

**Khi yêu cầu Unicode casefolding và normalization chính xác**, dùng thư viện có version/data Unicode rõ, ví dụ API trong một ngôn ngữ có Unicode support; không tự thiết kế một phép `tr` duy nhất cho mọi ngôn ngữ.

## 26. Collation không phải normalization Unicode

Hai strings có thể biểu diễn cùng **grapheme** nhưng khác bytes:

~~~text
NFC:   café         (é tiền tổ hợp)
NFD:   cafe◌́       (e + dấu sắc kết hợp)
~~~

Trên một filesystem, các chuỗi có thể tồn tại bằng dãy byte khác nhau; trên hệ khác có cơ chế normalization hoặc case sensitivity riêng. Collator của một runtime có thể có các quy tắc về canonical equivalence, nhưng không nên mặc định các tool/versions xử lý giống nhau.

### Một phép thử chỉ quan sát

Tạo hai chuỗi trực tiếp trong ứng dụng có Unicode support, in **mã ký tự** hoặc hex bytes của từng chuỗi, rồi so với sự giống nhau khi render font.

Trên một số shell, bạn có thể dùng `od` để quan sát byte stream:

~~~bash
printf 'café\n' | od -An -tx1
~~~

Kết quả sẽ tùy encoding của chính lệnh/text và terminal/script file. Đừng suy rằng `od` tự phân tích Unicode; nó chỉ hiển thị **bytes**.

### Khi nào normalize?

- Trước khi so chính xác hai định danh nếu hệ thống định nghĩa canonical equivalence.
- Khi kiểm tra đầu vào Unicode theo một chuẩn đã chọn.
- Khi lưu trữ/search dữ liệu mà hợp đồng yêu cầu một normalization form.

Không mặc định phải normalize mọi tên file trước khi mở path: **chuỗi file path và identity thực tế của filesystem** cần được xử lý qua API/path policy tương ứng, không tự ý đổi ký tự rồi truy cập sai file.

## 27. Không phân biệt dấu là một yêu cầu riêng

Người dùng có thể muốn tìm `cafe` và nhận cả `café`. Đó là **accent-insensitive matching** theo một số quy tắc ngôn ngữ, khác ignore-case.

Phân biệt bốn contract:

| Contract | Ví dụ muốn tương đương |
| --- | --- |
| Exact byte equality | Chỉ cùng dãy bytes |
| Unicode canonical equality | Hai cách biểu diễn NFC/NFD tương đương sau chuẩn hóa |
| Case-insensitive equality | `ABC` và `abc` theo mapping được chọn |
| Accent-insensitive search | `cafe` và `café` theo quy tắc diacritic phù hợp |

### Vì sao không xóa mọi combining marks tùy tiện?

Với nhiều ngôn ngữ, dấu có thể là một phần phân biệt từ/nghĩa. Xóa dấu mọi chuỗi:

- Có thể tạo collision giữa các tên.
- Có thể thay đổi nghĩa từ.
- Có thể phá nguyên văn filename/identifier.
- Không xử lý tất cả chữ tiền tổ hợp/non-Latin một cách đúng nếu chỉ xóa một vài code points.
- Có thể gây lỗi phân quyền hoặc tra cứu dữ liệu khi dùng key đã chuyển đổi thay key gốc.

**Thiết kế tốt:** giữ nguyên dữ liệu nguồn; tạo search key phụ được định nghĩa rõ nếu thực sự cần tìm không phân biệt dấu.

## 28. Casefold và các trường hợp ngôn ngữ đặc biệt

Không phải mọi chữ hoa–chữ thường đều theo quy tắc “mỗi ký tự đổi sang đúng một ký tự” kiểu ASCII.

Những ví dụ thường được thảo luận:

- Chữ `I`, `i` và các dạng có/không có dấu chấm trong tiếng Thổ Nhĩ Kỳ.
- Chữ `ß` của tiếng Đức và quan hệ với một số cách biểu diễn uppercase/casefold.
- Chữ sigma trong tiếng Hy Lạp.
- Những chữ có combining marks và case mapping phụ thuộc context.

### Hệ quả cho automation

Đừng dùng:

~~~text
lowercase(value1) == lowercase(value2)
~~~

như một định nghĩa hoàn chỉnh cho **mọi** phép so sánh case-insensitive Unicode. Cách lowercase/casefold phụ thuộc API và Unicode version; có thể có mapping một-nhiều hoặc quy tắc văn hóa riêng.

### Chọn chiến lược theo mục tiêu

- Với **opaque identifiers**, cân nhắc ordinal/exact comparison trên representation được quy định.
- Với **username/email/domain**, áp dụng chuẩn riêng của domain; không tự chế mapping.
- Với **tìm kiếm người dùng**, culture-aware search và accent/case options có thể phù hợp.
- Với **sort để hiển thị**, dùng collator theo ngôn ngữ được chọn.
- Với **hash/dedup**, định nghĩa rõ canonical key và collision policy trước khi dùng.

## 29. So sánh số là bài toán khác so sánh chuỗi

Một danh sách:

~~~text
2
10
100
3
~~~

Khi sort theo chuỗi:

~~~bash
printf '%s\n' 2 10 100 3 | LC_ALL=C sort
~~~

bạn có thể nhận thứ tự lexical:

~~~text
10
100
2
3
~~~

Nếu muốn giá trị numeric:

~~~bash
printf '%s\n' 2 10 100 3 | LC_ALL=C sort -n
~~~

kết quả theo giá trị số thông thường:

~~~text
2
3
10
100
~~~

### `LC_NUMERIC` liên quan thế nào?

Trên các implementation `sort` có nhận biết locale number syntax, `LC_NUMERIC` có thể ảnh hưởng decimal separator/grouping behavior khi parse numeric keys. Nhưng một số option và implementation có quy tắc riêng.

Nếu input là một format nghiệp vụ cố định, ví dụ decimal dùng dấu chấm theo JSON, hãy **parse bằng numeric parser có schema** hoặc kiểm soát locale chính xác, thay vì để `sort -n` phụ thuộc vào locale người dùng.

### Không coi `sort -n` là parser mọi loại số

Các dạng khoa học, số âm, NaN, dấu phân cách hàng nghìn hoặc số rất lớn có thể cần cách xử lý khác. GNU sort có các option khác như `-g` (general numeric) nhưng chi tiết/portability khác nhau. Trong ứng dụng có kiểu dữ liệu, nên chuyển thành số rồi so sánh theo kiểu thích hợp.

## 30. `sort -V` cho version khác collation thông thường

Ở GNU coreutils, `sort -V`/`--version-sort` sắp xếp các chuỗi theo một **quy tắc version-like**:

~~~bash
printf '%s\n' 'v1' 'v10' 'v2' |
    LC_ALL=C sort -V
~~~

Trên implementation hỗ trợ, kết quả thường gần kỳ vọng:

~~~text
v1
v2
v10
~~~

### Tại sao không dùng `sort -V` cho mọi version?

- Không phải mọi hệ Unix-like đều có đúng GNU `sort -V`.
- Version string có pre-release, metadata, epoch và quy tắc tùy ecosystem.
- SemVer không giống version sort của mọi tool.
- Locale có thể vẫn ảnh hưởng những khía cạnh so sánh nhất định của utility.
- Một tag `1.0.0-rc.1` cần semantic comparator nếu quyết định release order quan trọng.

**Khi logic deploy/phụ thuộc package cần thứ tự phiên bản**, chọn parser/comparator theo chuẩn package/version, không dùng collation ngôn ngữ tự nhiên.

## 31. Nhóm, đếm và khử trùng lặp phải dùng cùng khái niệm “bằng nhau”

Giả sử dữ liệu:

~~~text
Mai
mai
Mãi
Mãi
Mãi
~~~

Dòng cuối có thể khác normalization so với dòng đứng trước dù nhìn rất gần giống.

Nếu viết:

~~~bash
printf '%s\n' 'Mai' 'mai' 'Mãi' 'Mãi' |
    LC_ALL=C sort | uniq -c
~~~

bạn đang đếm theo **một cơ chế string/line equality cụ thể**. Không tự suy số nhóm “theo tiếng Việt bỏ dấu không phân biệt case”.

### Bốn quyết định trước khi dedup

1. **Định dạng chuẩn:** có phải UTF-8 hợp lệ không?
2. **Normalization:** NFC, NFD hay không normalize?
3. **Equality:** bytes, code points, invariant casefold hay culture-aware?
4. **Representation giữ lại:** nếu hai tên đồng nhất theo key, giữ bản nào và thứ tự nào?

Nếu hai ứng dụng dùng hai comparator khác nhau, một bên có thể coi hai key là “trùng” còn bên kia coi là “khác”, dẫn tới lỗi import database hoặc lookup. Đây là vấn đề **hợp đồng dữ liệu**, không phải chỉ thứ tự đẹp trên màn hình.

## 32. Locale không sửa được input encoding sai

Một file bị đọc sai UTF-8 (mojibake) có thể xuất hiện như:

~~~text
Nguyá»…n
~~~

Thay `LC_COLLATE` từ C sang vi_VN không biến bytes bị decode sai thành text chính xác. Cần kiểm tra:

1. Bytes thực tế trên đĩa hoặc stream.
2. Encoding producer sử dụng.
3. Encoding consumer chọn để decode.
4. Có BOM không và chương trình xử lý BOM thế nào.
5. Có bước chuyển encoding qua terminal/native bridge không.
6. Sau khi decode đúng, mới xét collation và matching.

### Ví dụ quan sát bytes

~~~bash
printf '%s\n' 'Việt' | od -An -tx1
~~~

`od` chỉ hiển thị bytes của dữ liệu đầu vào; nếu nguồn đã bị mojibake trước đó, bạn sẽ thấy bytes của **chuỗi sai**. Hãy phân biệt lỗi **decode** với lỗi **collation**.

### Locale là một input của runtime, không phải bộ sửa lỗi dữ liệu

Một program có thể dùng UTF-8 decoder độc lập locale; một tool POSIX có thể dựa vào `LC_CTYPE`. Không có một lệnh `export LANG=vi_VN.UTF-8` bảo đảm tất cả chương trình sẽ sửa text hỏng hay so khớp chính xác tiếng Việt.

## 33. PowerShell `Sort-Object` cũng có lựa chọn collation

Trong PowerShell:

~~~powershell
$names = @('anh', 'Anh', 'ánh', 'Ánh', 'an')

$names | Sort-Object
~~~

PowerShell có thể dùng các quy tắc so sánh chuỗi liên quan đến **culture/.NET** thay vì byte ordering của POSIX locale C.

Điều này khác với:

~~~bash
printf '%s\n' 'anh' 'Anh' 'ánh' 'Ánh' 'an' |
    LC_ALL=C sort
~~~

Không có bảo đảm hai lệnh trả cùng thứ tự, vì chúng chạy qua **hai comparator và đôi khi hai runtime khác nhau**.

### `sort` là alias trong PowerShell

Trên những phiên PowerShell thông thường:

~~~powershell
Get-Alias sort
~~~

`sort` là alias của `Sort-Object`; nó **không nhất thiết là executable `sort.exe`** và không phải GNU `sort`.

Để nhận biết công cụ:

~~~powershell
Get-Command sort -All
Get-Command Sort-Object
~~~

Trên Windows, nếu muốn gọi ứng dụng native `sort.exe`, phải chỉ rõ command lookup của executable đích; đừng mặc định alias và executable có cùng options/locale semantics.

## 34. PowerShell `Get-Culture` và `Get-UICulture`

PowerShell cung cấp:

~~~powershell
Get-Culture
Get-UICulture
~~~

Trong .NET:

~~~powershell
[System.Globalization.CultureInfo]::CurrentCulture
[System.Globalization.CultureInfo]::CurrentUICulture
~~~

- **CurrentCulture** thường liên quan tới format/parse số, ngày giờ và một số phép so sánh theo culture.
- **CurrentUICulture** thường liên quan tới resource localization/ngôn ngữ giao diện, thông báo.
- Hai giá trị có thể khác nhau trong cùng một process.

### Đây không phải cùng bộ biến POSIX

`LANG`/`LC_COLLATE` có vai trò quen thuộc trong POSIX libc utilities. PowerShell/.NET có hệ globalization riêng; cách các biến môi trường và OS locale ảnh hưởng .NET tùy nền tảng, runtime và phiên.

Trên Windows, việc đặt:

~~~powershell
$env:LC_COLLATE = 'C'
~~~

**không có nghĩa** `Sort-Object` chắc chắn dùng POSIX byte collation như `LC_ALL=C sort` trên Linux. Hãy chọn comparator/culture theo giao diện của PowerShell/.NET.

## 35. `Sort-Object -Culture` và `-CaseSensitive`

Trong những phiên PowerShell hỗ trợ các tham số tương ứng, bạn có thể chỉ định culture khi sort:

~~~powershell
$names = @('anh', 'Anh', 'ánh', 'Ánh', 'an')

$names | Sort-Object -Culture 'vi-VN'
$names | Sort-Object -Culture 'en-US'
~~~

Các language tags `vi-VN` và `en-US` cần được runtime globalization hỗ trợ. **Không hard-code một thứ tự Unicode cụ thể** mà không kiểm tra version/data của runtime.

### Case-sensitive là một lựa chọn khác

~~~powershell
$names | Sort-Object -Culture 'vi-VN' -CaseSensitive
~~~

Yêu cầu phân biệt case khi sắp xếp theo các khả năng của cmdlet. Nhưng `-CaseSensitive` không có nghĩa `Ordinal` hoặc ASCII byte ordering.

### Kiểm tra phiên PowerShell hiện có

~~~powershell
$cmd = Get-Command Sort-Object
$cmd.Parameters.Keys | Sort-Object
~~~

Nếu một parameter không tồn tại trong môi trường cũ, đừng dùng nó trong script portable mà chưa có nhánh tương thích. Việc chọn culture rõ ràng vẫn không tự pin **phiên bản dữ liệu collation** trên các OS/.NET versions.

## 36. `Sort-Object -Stable` và `-Unique`

Ví dụ:

~~~powershell
$records = @(
    [pscustomobject]@{ Name = 'A'; Group = 2 }
    [pscustomobject]@{ Name = 'B'; Group = 2 }
    [pscustomobject]@{ Name = 'C'; Group = 1 }
)

$records | Sort-Object -Property Group -Stable
~~~

`-Stable` giữ thứ tự tương đối của những records có sort key tương đương theo comparator dùng trong phiên, giúp kết quả thuận tiện hơn khi input order có ý nghĩa.

### Nhưng stable không sửa locale mismatch

Nếu comparator xếp `a` và `á` theo thứ tự khác trên hai runtime, `-Stable` không buộc chúng đồng hạng. Và nếu input order không xác định (ví dụ danh sách object đến từ nhiều process đồng thời), kết quả vẫn có thể khác.

### `-Unique` dùng comparator của cmdlet

~~~powershell
@('Alpha', 'alpha', 'ALPHA') | Sort-Object -Unique
~~~

Khi không chỉ định `-CaseSensitive`, PowerShell thường có comparison mặc định không phân biệt case trong những tình huống liên quan. Do vậy bạn **không nên mặc định nhận ba giá trị khác nhau**.

Nếu muốn dedup theo một định nghĩa exact/ordinal, hãy dùng một comparer hoặc data structure có hợp đồng rõ, thay vì dựa vào kết quả nhìn thấy của `Sort-Object -Unique` theo culture ngẫu nhiên.

## 37. String comparison trong PowerShell: ordinal và culture-aware

.NET cung cấp những cách so sánh rõ ràng:

| Comparator | Mục đích |
| --- | --- |
| `StringComparison.Ordinal` | So sánh theo giá trị mã UTF-16 code units; không dùng thứ tự ngôn ngữ |
| `StringComparison.OrdinalIgnoreCase` | So sánh ordinal không phân biệt case theo quy tắc .NET/Unicode |
| `StringComparison.CurrentCulture` | So sánh theo culture hiện hành |
| `StringComparison.CurrentCultureIgnoreCase` | Theo culture hiện hành, không phân biệt case |
| `StringComparison.InvariantCulture` | So sánh văn hóa invariant của .NET |
| `StringComparison.InvariantCultureIgnoreCase` | Invariant culture, không phân biệt case |

Ví dụ:

~~~powershell
$a = 'File'
$b = 'file'

[string]::Equals($a, $b, [StringComparison]::Ordinal)
[string]::Equals($a, $b, [StringComparison]::OrdinalIgnoreCase)
~~~

Với ASCII `File` và `file`, phép thứ nhất thường trả `False`; phép thứ hai `True`.

### Phân biệt ordinal với UTF-8 byte ordering

.NET strings sử dụng **UTF-16**. So sánh ordinal theo UTF-16 code units **không đồng nghĩa hoàn toàn** với so sánh UTF-8 bytes đối với mọi chuỗi Unicode, nhất là những ký tự ngoài Basic Multilingual Plane.

Vì vậy:

- `[StringComparer]::Ordinal` là lựa chọn culture-independent cho nhiều khóa trong .NET.
- `LC_ALL=C sort` là lựa chọn byte-oriented ở POSIX tools.
- Hai thứ không được coi như một comparator đồng nhất cho mọi Unicode string nếu chưa chuyển qua cùng representation/algorithm.

## 38. Sắp xếp ordinal rõ ràng bằng .NET trong PowerShell

Nếu muốn một thứ tự không phụ thuộc current culture khi xử lý .NET strings:

~~~powershell
[string[]]$values = @('b', 'A', 'a', 'B')

[Array]::Sort($values, [StringComparer]::Ordinal)

$values
~~~

Kết quả với những chữ ASCII minh họa thường là:

~~~text
A
B
a
b
~~~

### OrdinalIgnoreCase

~~~powershell
[string[]]$values = @('B', 'a', 'A', 'b')

[Array]::Sort($values, [StringComparer]::OrdinalIgnoreCase)

$values
~~~

Hai giá trị chỉ khác case có thể được comparator xem tương đương. Nếu bạn cần thứ tự giữa chúng **cũng phải ổn định**, hãy thiết kế **tie-breaker ordinal case-sensitive** hoặc giữ thứ tự input có kiểm soát.

### Không mutate dữ liệu nguồn vô tình

`[Array]::Sort` sắp xếp **mảng tại chỗ**. Nếu mảng gốc được dùng ở nơi khác, hãy sao chép trước khi sort:

~~~powershell
[string[]]$copy = @($values)
[Array]::Sort($copy, [StringComparer]::Ordinal)
~~~

Chọn cách mutate hay trả collection mới có chủ đích. Với objects phức tạp, có thể dùng custom comparer hoặc tạo sort keys thay vì ép toàn bộ object thành string.

## 39. So sánh theo culture tường minh với .NET `CompareInfo`

Khi nhu cầu là sắp xếp/so khớp theo ngôn ngữ, có thể chọn một culture:

~~~powershell
$culture = [System.Globalization.CultureInfo]::GetCultureInfo('vi-VN')
$compareInfo = $culture.CompareInfo

$result = $compareInfo.Compare('anh', 'ánh')
$result
~~~

Kết quả là một số:

- Nhỏ hơn 0: giá trị đầu được xếp trước theo comparator.
- Lớn hơn 0: giá trị đầu được xếp sau.
- Bằng 0: được xem là tương đương theo comparison đang chọn.

**Không suy từ dấu của result ra mọi chi tiết thứ tự tiếng Việt trên tất cả máy**. ICU/NLS và phiên bản dữ liệu globalization có thể làm khác kết quả của các trường hợp phức tạp.

### Chọn options khi tìm kiếm

Một ví dụ về **bỏ qua case và dấu không đứng riêng (nonspacing marks)** theo comparator văn hóa:

~~~powershell
$culture = [Globalization.CultureInfo]::GetCultureInfo('fr-FR')
$info = $culture.CompareInfo
$options = [Globalization.CompareOptions]::IgnoreCase -bor
           [Globalization.CompareOptions]::IgnoreNonSpace

$info.Compare('cafe', 'café', $options)
~~~

Nếu trả 0 trong môi trường đang xét, hai chuỗi được xem tương đương **theo đúng bộ options đó**. Nhưng ignore-nonspacing-marks không đồng nhất với “xóa hết mọi dấu/biến thể ngôn ngữ”, và còn tùy dữ liệu ICU/NLS. Với nghiệp vụ tiếng Việt, phải xác định yêu cầu rõ (ví dụ có giữ phân biệt `a/ă/â` hay không) và kiểm thử đúng bộ từ.

## 40. Normalization Unicode trong .NET/PowerShell

Trong .NET:

~~~powershell
$precomposed = [string]([char]0x00E9)
$decomposed = 'e' + [string]([char]0x0301)

$precomposed.Length
$decomposed.Length

$precomposed.Normalize([Text.NormalizationForm]::FormC)
$decomposed.Normalize([Text.NormalizationForm]::FormC)
~~~

Ví dụ cho thấy:

- `é` tiền tổ hợp có thể có 1 UTF-16 code unit.
- `e` + combining acute mark có 2 UTF-16 code units.
- Normalize FormC có thể đưa chúng về cùng một canonical representation.

Kiểm tra:

~~~powershell
$a = $precomposed.Normalize([Text.NormalizationForm]::FormC)
$b = $decomposed.Normalize([Text.NormalizationForm]::FormC)

[string]::Equals($a, $b, [StringComparison]::Ordinal)
~~~

Nếu dữ liệu Unicode hợp lệ như ví dụ, phép so sánh sau NFC thường trả `True`.

### Lưu ý

- `String.Length` đếm **UTF-16 code units**, không đếm grapheme clusters.
- Normalization có thể đổi representation của string, không tự đổi tên file thực tế trên đĩa.
- NFKC/NFKD còn có compatibility mappings, không được dùng thay NFC khi chưa có yêu cầu.
- Đối với identifier security, normalization không đủ: vẫn có các ký tự nhìn giống nhau nhưng khác code point (*confusables*).
- Không tự normalize một khóa đã được hệ thống khác phát hành nếu điều đó thay identity/collision semantics.

## 41. PowerShell operators `-eq`, `-ceq`, `-match` và culture

PowerShell có những operator tiện lợi:

~~~powershell
'Alpha' -eq 'alpha'
'Alpha' -ceq 'alpha'

'Alpha' -match '^alpha$'
'Alpha' -cmatch '^alpha$'
~~~

Trong các tình huống thông thường:

- `-eq` và `-match` thường **không phân biệt case** theo hợp đồng PowerShell.
- `-ceq` và `-cmatch` yêu cầu **case-sensitive**.
- Operator `-like` và `-clike` xử lý wildcard patterns, không phải regex.
- `-match`/`-cmatch` là regex matching, với quy tắc cụ thể của PowerShell/.NET.

### Đừng suy rằng case-sensitive = byte-equal

`-ceq` hoặc `-cmatch` không phải tuyên bố so sánh **UTF-8 byte sequences**, và các trường hợp Unicode/culture có thể phụ thuộc runtime/phiên. Nếu hợp đồng là exact .NET string equality, dùng:

~~~powershell
[string]::Equals($a, $b, [StringComparison]::Ordinal)
~~~

Nếu hợp đồng là case-insensitive ordinal equality:

~~~powershell
[string]::Equals($a, $b, [StringComparison]::OrdinalIgnoreCase)
~~~

Để tránh mơ hồ ở dữ liệu quan trọng, ghi rõ StringComparison API thay vì chỉ nói “không phân biệt case”.

## 42. Windows CMD, code page và PowerShell không cùng quy tắc

Trong Command Prompt, bạn có thể quan sát active console code page:

~~~bat
chcp
~~~

Chuyển code page (khi được phép) ảnh hưởng việc một số chương trình trao đổi text qua console. Nhưng **code page không phải một lựa chọn collation đầy đủ**.

### Phân biệt ba lớp Windows

| Lớp | Có thể ảnh hưởng |
| --- | --- |
| Console code page / encoding | Biểu diễn bytes khi giao tiếp console |
| Windows NLS/culture settings | Formatting, sorting/compare trong API/ứng dụng liên quan |
| PowerShell/.NET globalization | `Sort-Object`, string comparer, regex, object conversion |

Đặt:

~~~bat
set LANG=C
~~~

trong CMD **không tự bắt mọi ứng dụng Windows dùng POSIX locale C**. Ứng dụng có thể hoàn toàn không xem biến `LANG`.

### PowerShell `sort` khác Windows `sort.exe`

~~~powershell
Get-Alias sort
Get-Command sort.exe -ErrorAction SilentlyContinue
~~~

Lệnh `sort` trong PowerShell thường là alias của `Sort-Object`. File `sort.exe` nếu có là một native executable khác, với cú pháp và cách xử lý collation riêng. Không copy `LC_ALL=C sort` từ Bash vào PowerShell và mặc định nhận byte sorting.

## 43. Linux, macOS, WSL và Git Bash: không cùng collation implementation

Những môi trường có thể cùng xuất hiện trên máy Windows của developer:

~~~text
Windows Terminal
 ├── PowerShell (Windows .NET/globalization)
 ├── CMD (Windows APIs/console)
 ├── WSL Bash (Linux libc/coreutils)
 └── Git Bash (MSYS2/Git-for-Windows tools)
~~~

### Những thứ có thể khác

- Locale được cài: `locale -a` trong WSL có thể khác máy Linux server.
- POSIX libc: glibc và các Unix/libc khác không nhất thiết có cùng collation data.
- Công cụ: GNU `sort`, BSD `sort`, Windows `sort.exe`, PowerShell `Sort-Object`.
- Unicode/ICU versions và OS NLS tables.
- Encoding terminal, pathnames, newline và shell command parsing.
- Biến environment được truyền qua Windows ↔ WSL; không bảo đảm từng process có locale đồng bộ.

### Một sai lầm thường gặp

Một script Bash chạy trong WSL:

~~~bash
LC_ALL=C sort names.txt
~~~

không đồng nghĩa với một script PowerShell:

~~~powershell
Get-Content names.txt | Sort-Object
~~~

Hai pipeline có thể khác về **encoding decoder, comparator, xử lý newline, Unicode normalization và representation**.

Nếu phải so byte-identical files giữa hai nền tảng, cần thiết kế ranh giới chuyển đổi và comparator thống nhất; không so screenshot các bảng.

## 44. CI và automation: locale phải là một phần của hợp đồng

Một pipeline có thể xuất manifest, build artifact list, tính hash, so snapshot hoặc chạy unit tests. Nếu thứ tự sắp xếp được quyết định bởi locale của runner, output có thể khác **dù code và dữ liệu không đổi**.

### Các nguồn khác nhau

~~~text
Developer laptop: en_US.UTF-8
Container image:  C / C.UTF-8
Build server:    vi_VN.UTF-8
WSL distro:      locale tùy image
PowerShell:      .NET CurrentCulture theo bối cảnh
~~~

Nếu test kiểm tra exact output mà không cố định comparator, lỗi “không ổn định” có thể là hệ quả của môi trường.

### Hợp đồng phù hợp cho file manifest có tên ASCII/UTF-8

Trong Bash/POSIX-like runner:

~~~bash
printf '%s\n' 'beta.txt' 'Alpha.txt' 'alpha.txt' |
    LC_ALL=C sort
~~~

Lệnh này yêu cầu byte-oriented sorting ở process `sort`. Nhưng để **file manifest** thật sự reproducible, còn phải kiểm soát:

- Nội dung input, kể cả tên file được chuẩn hóa/encode thế nào.
- Thứ tự input trước sort khi có các keys đồng hạng.
- Newline LF vs CRLF.
- BOM, encoding UTF-8 và ký tự điều khiển.
- Filename chứa newline, delimiter hoặc byte không mong đợi.
- Sort options/keys và implementation.
- Nơi ghi file, timeout/IO errors, exit status.

### Giữ dữ liệu nghiệp vụ khác thứ tự hiển thị

Nếu cần danh sách **để người dùng đọc bằng tiếng Việt**, có thể dùng collation văn hóa trên UI. Nếu cần **hash/diff/identity**, dùng một comparator được đặc tả độc lập với UI và ổn định qua bản phát hành.

Không nên dùng cùng một “sort cho tất cả mục đích” khi nghiệp vụ có cả machine keys và human names.

## 45. Kiểm soát locale cho một nhóm command

Nếu nhiều lệnh trong một script cần locale C, có thể đặt environment cho một **process/subshell có phạm vi rõ**.

Trong Bash:

~~~bash
(
    export LC_ALL=C

    printf '%s\n' 'b' 'A' 'a' | sort
    printf '%s\n' 'abc' 'ABC' | grep -E '^[a-z]+$'
)
~~~

Dấu ngoặc `(...)` tạo subshell theo cơ chế Bash, giúp giới hạn tác động của `export LC_ALL=C` trong phần đó, không thay locale của outer shell sau khi kết thúc.

### Cẩn thận khi script được source

Một script được gọi:

~~~bash
source ./helpers.sh
~~~

sẽ chạy trong environment của shell hiện tại. Nếu file helper tự `export LC_ALL=C` mà không có scope/cleanup phù hợp, nó có thể làm thay đổi các lệnh tương tác về sau.

**Cách an toàn:** đặt locale cho từng command hoặc nhóm lệnh trong subshell. Đừng sửa `~/.profile` hoặc `/etc/default/locale` để khắc phục một pipeline kiểm thử cục bộ khi chưa có quyết định quản trị.

### Không quên stderr và mã thoát

Nếu locale không được cài hoặc input sai encoding, một command có thể in warning hay lỗi vào stderr. Một script chạy nhiều công đoạn phải kiểm tra **exit code thật**. Khi grep không match, exit status 1 thường là trạng thái “không tìm thấy”, không phải lỗi thực thi giống status 2; phải phân biệt theo nhu cầu.

## 46. Khi dùng sort để tạo hash: dữ liệu byte quan trọng hơn giao diện

Một kịch bản build muốn tạo checksum của danh sách tên file. Bạn có thể tưởng:

~~~bash
find . -type f | sort
~~~

là đủ. Nhưng có một số rủi ro:

- `find` có thứ tự không được quy định đồng nhất trên mọi filesystem.
- Tên file có thể chứa **newline**, làm line-oriented representation mơ hồ.
- `sort` không cố định `LC_COLLATE` nếu environment thay đổi.
- Output có thể khác khi path bytes/Unicode normalization khác.
- Có thể có symlinks/reparse points hoặc permission differences.
- Mỗi công cụ trong pipeline có thể trả mã lỗi khác nhau.

### Trên GNU tools hỗ trợ NUL delimiter

~~~bash
find . -type f -print0 |
    LC_ALL=C sort -z
~~~

Đầu ra ở đây vẫn là **NUL-delimited byte data**, không phải văn bản để in trực tiếp ra terminal. `sort -z` là option của GNU sort và một số tool khác, không portable tuyệt đối tới mọi `sort`.

Đây là ví dụ thiết kế đại diện file paths, không đủ làm một artifact generator an toàn hoàn chỉnh: vẫn cần kiểm tra exit status từng command, chọn repository root, filter files và quyết định xử lý symlinks/normalization.

### Vì sao không lưu filename qua dòng text một cách mù quáng?

Trên POSIX, filename có thể chứa newline; chia theo newline sẽ nhầm một tên file thành nhiều bản ghi. Điều này khác lỗi locale nhưng **cũng làm sai kết quả sort/dedup**. Hãy xác định **record delimiter** trước khi định nghĩa comparator.

## 47. Lựa chọn so sánh theo loại dữ liệu

| Loại dữ liệu | Mục tiêu thường gặp | Comparator/validation đáng cân nhắc |
| --- | --- | --- |
| Hash key, opaque ID | Chính xác, không phụ thuộc ngôn ngữ | So bytes/ordinal với representation được định nghĩa |
| Tên người cho danh sách UI | Dễ đọc theo ngôn ngữ người dùng | Culture-aware collation, xác định locale |
| Search tên không phân biệt hoa/thường | Trải nghiệm tra cứu | Case-insensitive comparison có policy rõ |
| Search không phân biệt dấu | Tìm kiếm rộng hơn | Collator/search key riêng, kiểm soát collisions |
| Username | Danh tính và bảo mật | Chính sách định danh cụ thể, không dựa UI sort |
| Filename trên filesystem | Mở đúng resource | OS/filesystem API, không tự normalize path tùy tiện |
| SemVer/package release | Đúng thứ tự phiên bản | SemVer/package comparator phù hợp |
| Số trong CSV/JSON | So giá trị số | Parse number theo schema, không dùng lexical sort |
| Dòng log | Theo thời gian | Timestamp có kiểu/UTC và tie-breakers |
| Test snapshot | Output reproducible | Pin locale, encoding, comparator, newline, tool versions |

### Một câu hỏi cần trả lời trước khi viết sort

**“Khi hai chuỗi được coi là tương đương, ai quyết định giữ bản nào?”**

Ví dụ hai tên `Mai` và `mai` có thể cùng một sort/group key dưới case-insensitive policy, nhưng là hai bản ghi khác nhau theo identity. Nếu tự dùng `sort -u`/`Sort-Object -Unique` để “chuẩn hóa dữ liệu”, bạn có thể làm mất một bản ghi hợp lệ.

### Hiển thị và identity phải tách biệt

Một app có thể lưu `Id` dưới dạng opaque key exact, còn `DisplayName` được sort theo `vi-VN`. Khi đó user thấy thứ tự tự nhiên mà database vẫn giữ uniqueness theo policy định danh riêng.

## 48. Ca thực hành 1: snapshot thay đổi giữa laptop và CI

### Bối cảnh

Một test có output:

~~~text
Alpha
Beta
alpha
beta
~~~

Trên laptop, người dùng thấy những chữ hoa/thường gần nhau; CI cho thứ tự khác. Script hiện tại:

~~~bash
printf '%s\n' 'alpha' 'Alpha' 'beta' 'Beta' | sort
~~~

**Giả thuyết:** Locale của `sort` khác nhau.

### Bước 1 — Quan sát (không sửa máy)

~~~bash
locale
locale -a
~~~

Ghi nhận process đang dùng locale gì và locale nào tồn tại, không assume `en_US.UTF-8` hoặc `vi_VN.UTF-8` luôn sẵn.

### Bước 2 — Thử cùng input dưới C

~~~bash
printf '%s\n' 'alpha' 'Alpha' 'beta' 'Beta' |
    LC_ALL=C sort
~~~

Đầu ra trên môi trường ASCII thông thường:

~~~text
Alpha
Beta
alpha
beta
~~~

### Bước 3 — Thử dưới locale khác nếu được cài

~~~bash
printf '%s\n' 'alpha' 'Alpha' 'beta' 'Beta' |
    LC_ALL=en_US.UTF-8 sort
~~~

Không khẳng định kết quả tuyệt đối; phải xác nhận locale có sẵn và so thực tế.

### Bước 4 — Sửa đúng contract

Nếu snapshot được định nghĩa theo **thứ tự byte**, thêm locale cho **lệnh sort**:

~~~bash
printf '%s\n' 'alpha' 'Alpha' 'beta' 'Beta' |
    LC_ALL=C sort
~~~

Nếu snapshot được định nghĩa theo **thứ tự người đọc tiếng Việt**, test phải dựa vào bộ dữ liệu collation/version được pin tương ứng; chỉ đổi sang C vì muốn test xanh có thể làm sai sản phẩm.

### Bước 5 — Kiểm tra regression

- Input/encoding giống nhau.
- Không có newline bất ngờ trong record.
- Cùng sort options và key.
- Exit code của sort được kiểm tra trong CI.
- Output snapshot được xét theo hợp đồng, không chỉ “trông hợp lý”.

## 49. Ca thực hành 2: regex không giống nhau ở hai hệ

### Bối cảnh

Một script kiểm tra slug:

~~~bash
grep -E '^[a-z]+$'
~~~

Trên một host, phép lọc với text Unicode có hành vi khác host khác. Người viết cho rằng `[a-z]` luôn là “26 chữ ASCII”.

### Bước 1 — Xác nhận policy

Policy thực sự muốn:

1. ASCII `a`..`z`?
2. Chữ thường theo locale của user?
3. Chữ thường Unicode theo chuẩn riêng?
4. Một identifier hợp lệ của ứng dụng?

Nếu là **ASCII-only slug**, hãy biến yêu cầu đó thành hợp đồng:

~~~bash
printf '%s\n' 'alpha' 'áo' 'Beta' |
    LC_ALL=C grep -E '^[a-z]+$'
~~~

### Bước 2 — Không nhầm với POSIX classes

~~~bash
printf '%s\n' 'alpha' 'áo' 'Beta' |
    LC_ALL=C grep -E '^[[:lower:]]+$'
~~~

Trong C locale, với ASCII examples hai cách có thể cho kết quả tương tự. Nhưng `[:lower:]` là class do locale quy định; nếu bạn đổi sang locale Unicode, **tập ký tự được nhận diện có thể rộng hơn**.

### Bước 3 — Nếu cần Unicode

Dùng Unicode-aware regex/parser với version rõ hoặc thư viện có API character categories. Không mặc định `grep -P`, `grep -E`, `awk` và Bash `[[ =~ ]]` luôn hiểu Unicode giống nhau.

### Bước 4 — Không dùng regex để xác minh file path an toàn

Một chuỗi có thể là slug hợp lệ nhưng path không hợp lệ hoặc nguy hiểm trong bối cảnh filesystem. Filename validation cần kết hợp path API/permission/protocol, không chỉ một character range.

## 50. Chẩn đoán có hệ thống trước khi kết luận “locale làm sai”

Một lỗi Unicode/string sorting nên được phân loại theo thứ tự:

~~~mermaid
flowchart TD
    A["So khớp hoặc thứ tự không như mong đợi"] --> B{"Bytes/encoding đúng?"}
    B -->|Không| C["Sửa producer, decoder, encoding contract"]
    B -->|Có| D{"Unicode normalization giống nhau?"}
    D -->|Không| E["Chọn NFC/NFD policy, giữ nguyên identity"]
    D -->|Có| F{"Comparator được định nghĩa rõ?"}
    F -->|Không| G["Chọn byte/ordinal/culture-aware"]
    F -->|Có| H{"Locale + implementation được kiểm soát?"}
    H -->|Không| I["Pin locale/runtime/tool/data versions"]
    H -->|Có| J["Kiểm tra case, accent, numeric, key, ties"]
    C --> K["Tái hiện cùng input và parse/verify"]
    E --> K
    G --> K
    I --> K
    J --> K
~~~

### Bản ghi chẩn đoán ngắn

Khi báo lỗi liên quan sắp xếp hoặc matching, lưu:

- **Input thực:** một tập giá trị nhỏ có thể công khai, không chứa PII/secret.
- **Encoding:** UTF-8 hoặc format khác; có BOM không.
- **Runtime:** Bash/PowerShell/sort/grep implementation.
- **Locale:** `LANG`, `LC_ALL`, `LC_COLLATE`, `LC_CTYPE` khi có ý nghĩa.
- **Comparator và options:** `sort -f`, `-u`, PowerShell `-Culture`, ordinal hay culture-aware.
- **Normalization:** NFC/NFD/không normalize.
- **Expected rule:** byte-order, lexical culture, case/accent-insensitive, numeric, SemVer.
- **Observed output + exit status:** khác ở đâu, command có thất bại không.
- **Phạm vi tác động:** UI sort hay machine key/dedup, tránh sửa sai lớp.

Không in toàn bộ environment hoặc dữ liệu tên người thật vào log công khai chỉ vì cần debug locale.

## 51. Bảng lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Bước kiểm tra |
| --- | --- | --- |
| `sort` cho thứ tự khác CI | `LC_COLLATE`/`LC_ALL` khác | `locale`, `LC_ALL=C sort` cùng input |
| Đã đặt `LC_COLLATE=C` mà không đổi | `LC_ALL` override | Kiểm tra `LC_ALL` trước |
| `LC_ALL=vi_VN.UTF-8` báo warning | Locale chưa cài/không hợp lệ | `locale -a`, không suy output từ fallback |
| `LANGUAGE=vi` không làm sort tiếng Việt | `LANGUAGE` chủ yếu ảnh hưởng message translation | Dùng đúng collator/`LC_COLLATE` |
| `LC_ALL=C printf ... | sort` không đổi sort | Locale đặt cho sai process | Đặt `LC_ALL=C` trước `sort` |
| Shell glob vẫn thay theo locale cũ | Glob expand trước external command chạy | Chạy Bash child dưới locale đã chọn |
| `[a-z]` match tập bất ngờ | Range/collation/regex engine | Test trong `LC_ALL=C`, xác định ASCII policy |
| `[[:lower:]]` match ký tự có dấu ở host này | `LC_CTYPE`/Unicode classification | So category, library/version |
| `grep -i` không bỏ dấu | Ignore-case khác ignore-accent | Dùng search policy riêng |
| `sort -f` vẫn có tie-order khác | Comparator equivalence và tie-breaker | Định nghĩa sort key phụ hoặc stability |
| `sort -u` loại/giữ bản ghi khác mong muốn | Equality/key/collation chưa rõ | Chọn comparator và dedup policy |
| `sort -s` không làm output reproducible | Input order hoặc comparator không cố định | Pin input + locale + sort keys |
| `sort -n` sắp nhầm số có dấu phẩy | `LC_NUMERIC` hoặc parse không theo schema | Parse numbers, xác định format |
| `sort -V` không khớp SemVer | Version comparator khác semantic version | Dùng parser SemVer |
| `uniq` vẫn để các dòng giống nhau | Các dòng không liền nhau hoặc khác bytes | Kiểm tra sort và hex/normalization |
| Hai tên giống trên màn hình nhưng byte khác | NFC/NFD hoặc hidden characters | So code points/hex, normalize khi được phép |
| Text thành ký tự mojibake | Sai encoding producer/consumer | Kiểm tra bytes/decoder, không sửa collator trước |
| PowerShell `sort` khác Bash `sort` | Alias `Sort-Object` dùng .NET culture | `Get-Alias sort`, comparator rõ |
| PowerShell `Sort-Object -Culture` khác OS khác | ICU/NLS/runtime version | Pin platform/collation data nếu exact output |
| `-CaseSensitive` vẫn không giống ordinal | Culture order và case sensitivity khác nhau | Dùng `StringComparer.Ordinal` khi phù hợp |
| `-Unique` mất bản ghi `Alpha/alpha` | Default comparer có thể không phân biệt case | Dùng equality policy xác định |
| PowerShell `-eq` không phù hợp ID | Operator không nói rõ byte identity | `[string]::Equals(...,Ordinal)` |
| String.Length khác số ký tự nhìn thấy | UTF-16 code units và grapheme clusters | Dùng Unicode text-element API khi cần |
| `chcp 65001` vẫn không chữa sort | Code page không quyết định mọi collation | Phân biệt encoding và comparer |
| Windows GUI khác WSL | Runtime/filesystem/globalization khác | So executable, env, input bytes |
| Manifest hash thay đổi | Locale, newline, BOM hoặc file order | Kiểm soát toàn bộ byte pipeline |
| File name chứa newline làm mất bản ghi | Chia dòng không đủ đại diện filename | NUL delimiter hoặc path API phù hợp |
| Sort Unicode không portable | Collation tables thay theo version | Pin Unicode/ICU data hoặc dùng ordinal contract |
| Log bị lộ tên nhạy cảm | Debug quá rộng | Dùng sample ẩn danh và log tối thiểu |

## 52. Bài tập thực hành có đáp án

Các ví dụ Bash dùng môi trường POSIX-like và công cụ phù hợp; các locale UTF-8 như `vi_VN.UTF-8` chỉ dùng sau khi xác nhận có sẵn bằng `locale -a`. Ví dụ PowerShell dành cho phiên hỗ trợ các API được nêu. Không thay locale hệ thống để làm bài tập.

### Bài 1 — Encoding, normalization và collation

**Câu hỏi:** UTF-8, Unicode NFC và locale collation có phải cùng một cơ chế không?

**Đáp án:** Không. UTF-8 mã hóa characters thành bytes; NFC quy định canonical representation; collation định nghĩa thứ tự và tính tương đương khi so sánh. Ba lớp không thay thế nhau.
### Bài 2 — Vai trò của `LC_COLLATE`

**Câu hỏi:** Category nào liên quan thứ tự của POSIX `sort`?

**Đáp án:** `LC_COLLATE`, nhưng `LC_ALL` hiệu lực sẽ override category này. Options và implementation cũng ảnh hưởng kết quả.

### Bài 3 — Vai trò của `LC_CTYPE`

**Câu hỏi:** Category nào ảnh hưởng lớp ký tự trong POSIX regex?

**Đáp án:** `LC_CTYPE`, liên quan character classification, multibyte và case mapping trong những runtime tuân theo locale.

### Bài 4 — Thứ tự ưu tiên

**Tình huống:** `LANG=en_US.UTF-8`, `LC_COLLATE=C`, `LC_ALL=vi_VN.UTF-8`. Category collation nào có hiệu lực?

**Đáp án:** `vi_VN.UTF-8` nếu được hỗ trợ, vì `LC_ALL` ưu tiên hơn `LC_COLLATE` và `LANG`.

### Bài 5 — Quan sát locale

**Yêu cầu:** Xem locale có hiệu lực và danh sách cài đặt.

**Đáp án:**

~~~bash
locale
locale -a
~~~

Không mặc định `vi_VN.UTF-8` có trên mọi host.

### Bài 6 — Scoped locale cho sort

**Yêu cầu:** Sắp ASCII theo C locale mà không sửa parent environment.

**Đáp án:**

~~~bash
printf '%s\n' 'b' 'A' 'a' | LC_ALL=C sort
~~~

`LC_ALL=C` được đặt đúng cho command `sort`.

### Bài 7 — Sai vế của pipeline

**Câu hỏi:** Vì sao `LC_ALL=C printf ... | sort` không đảm bảo sort dùng C?

**Đáp án:** Assignment áp dụng cho `printf`, không cho `sort`. Đặt biến ngay trước lệnh thực hiện collation.

### Bài 8 — Dự đoán C byte order

~~~bash
printf '%s\n' 'a' 'B' 'A' 'b' | LC_ALL=C sort
~~~

**Đáp án:** Với ASCII/UTF-8 thông thường, thứ tự là `A`, `B`, `a`, `b`.

### Bài 9 — `C.UTF-8` so với `C`

**Câu hỏi:** Hai locale này có luôn giống nhau không?

**Đáp án:** Không có bảo đảm portable. `C.UTF-8` không phải locale bắt buộc của mọi POSIX system, và character classification/collation implementation có thể khác.

### Bài 10 — Sắp theo số

~~~bash
printf '%s\n' 2 10 3 | LC_ALL=C sort -n
~~~

**Đáp án:** Kết quả `2`, `3`, `10`. Nếu số dùng dấu thập phân theo culture, cần xác định `LC_NUMERIC` và input schema.
### Bài 11 — Sắp theo version

**Yêu cầu:** Trên GNU `sort` hỗ trợ `-V`, sắp `v1`, `v10`, `v2` theo version-like.

**Đáp án:**

~~~bash
printf '%s\n' v1 v10 v2 | LC_ALL=C sort -V
~~~

Kết quả thông thường là `v1`, `v2`, `v10`; không thay comparator SemVer.

### Bài 12 — Stable sort

**Câu hỏi:** `sort -s` có bảo đảm output giống nhau giữa hai máy có locale khác không?

**Đáp án:** Không. Stable giữ thứ tự tương đối của records có sort keys tương đương; comparator và input order vẫn cần xác định.

### Bài 13 — Dedupe theo comparator

**Câu hỏi:** Có nên dùng `sort -u` để xác định username trùng mà chưa định nghĩa case/normalization không?

**Đáp án:** Không. Identity equality, collision policy và key representation phải do ứng dụng định nghĩa; `sort -u` làm theo semantics của tool.

### Bài 14 — ASCII regex

**Yêu cầu:** Lọc các dòng chỉ gồm chữ a-z ASCII với POSIX-like grep.

**Đáp án:**

~~~bash
printf '%s\n' 'abc' 'ábc' 'ABC' |
    LC_ALL=C grep -E '^[a-z]+$'
~~~

Với test này, chỉ `abc` khớp.

### Bài 15 — POSIX character class

**Yêu cầu:** Thay range literal bằng lower-class.

**Đáp án:**

~~~bash
grep -E '^[[:lower:]]+$'
~~~

Lớp `[:lower:]` có thể nhận dạng những ký tự khác nhau tùy `LC_CTYPE`/implementation.

### Bài 16 — Character class cần hai lớp ngoặc

**Câu hỏi:** Vì sao `[[:lower:]]` khác `[:lower:]`?

**Đáp án:** POSIX character class phải được đặt bên trong bracket expression. Dạng `[[:lower:]]` mới là cú pháp đúng cho class.

### Bài 17 — `grep -i` và dấu

**Câu hỏi:** `grep -i '^cafe$'` có mặc định match `café` không?

**Đáp án:** Không. `-i` là case-insensitive matching, không đồng nghĩa bỏ dấu. Cần search policy riêng khi muốn accent-insensitive.

### Bài 18 — Bash regex

**Yêu cầu:** Kiểm tra identifier minh họa dùng POSIX classes.

**Đáp án:**

~~~bash
name='alpha_01'
if [[ $name =~ ^[[:alpha:]_][[:alnum:]_]*$ ]]; then
    printf 'match\n'
fi
~~~

Không coi regex này là validator chung cho mọi identifier/filesystem.

### Bài 19 — Glob và locale của shell

**Tình huống:** `LC_ALL=C printf '%s\n' [a-z]*` vẫn expand theo locale shell hiện tại.

**Đáp án:** Glob được shell expand **trước khi `printf` chạy**. Đặt locale khi khởi chạy một Bash con:

~~~bash
LC_ALL=C bash -c 'shopt -s nullglob; printf "%s\n" [a-z]*'
~~~

### Bài 20 — `globasciiranges`

**Câu hỏi:** `shopt -s globasciiranges` có khiến `grep`/`sort` tự theo ASCII collation không?

**Đáp án:** Không. Đây là một Bash option trong những phiên hỗ trợ, không phải setting chung cho external utilities.
### Bài 21 — `nocasematch`

**Câu hỏi:** Bật `shopt -s nocasematch` có khiến mọi Bash pattern bỏ dấu tiếng Việt không?

**Đáp án:** Không. Nó tác động case matching trong những context Bash phù hợp, không biến thành accent-insensitive search.

### Bài 22 — `tr` và Unicode

**Câu hỏi:** Có thể coi `tr '[:lower:]' '[:upper:]'` là phép uppercase Unicode đầy đủ đa nền tảng không?

**Đáp án:** Không. Khả năng multibyte/case conversion phụ thuộc implementation và locale. Với Unicode case mapping phức tạp nên dùng thư viện có version rõ.

### Bài 23 — NFC/NFD

**Tình huống:** Hai chuỗi `é` và `e` + U+0301 hiển thị tương tự nhưng khác UTF-8 bytes.

**Đáp án:** Có thể là Unicode canonical equivalents với representation khác nhau. Chọn normalization policy rõ trước exact comparison nếu hợp đồng đòi canonical equality; không tự đổi filesystem path.

### Bài 24 — Casefold đặc biệt

**Câu hỏi:** `tolower` từng ký tự có bao phủ mọi Unicode case-insensitive equality không?

**Đáp án:** Không. Một số ngôn ngữ có context/multiple-character mappings và Unicode data thay theo version; chọn comparer/casefold API phù hợp.

### Bài 25 — `LC_NUMERIC`

**Tình huống:** Chuỗi `1,5` bị parse/sort như text hoặc một số khác ở máy khác.

**Đáp án:** Cần xác định decimal separator và schema số; đây không chỉ là lỗi collation. Parse theo numeric format rõ, không đoán từ `sort -n`.

### Bài 26 — `uniq` sau sort

**Yêu cầu:** Đếm các dòng ASCII lặp không liền nhau.

**Đáp án:**

~~~bash
printf '%s\n' 'b' 'a' 'b' |
    LC_ALL=C sort |
    uniq -c
~~~

Đây là minh họa cho input ASCII; với Unicode identity/case phải định nghĩa equality riêng.

### Bài 27 — Mojibake

**Tình huống:** Text hiện `Nguyá»…n` thay vì chữ tiếng Việt mong đợi.

**Đáp án:** Kiểm tra bytes và quy trình decode/encode. Thay `LC_COLLATE` không phục hồi dữ liệu đã bị decode sai.

### Bài 28 — `sort` trong PowerShell

**Yêu cầu:** Xác định `sort` được shell nhận diện là gì.

**Đáp án:**

~~~powershell
Get-Alias sort
Get-Command sort -All
~~~

Thông thường `sort` là alias của `Sort-Object`, không phải GNU `sort`.

### Bài 29 — Culture và UI culture

**Câu hỏi:** `Get-Culture` và `Get-UICulture` luôn như nhau không?

**Đáp án:** Không. Culture liên quan formatting/comparison, UI culture liên quan resources và localization messages. Hai giá trị có thể khác.

### Bài 30 — Sort theo tiếng Việt

**Yêu cầu:** Trong phiên PowerShell hỗ trợ, chọn culture tiếng Việt khi sắp chuỗi.

**Đáp án:**

~~~powershell
@('anh', 'Anh', 'ánh') | Sort-Object -Culture 'vi-VN'
~~~

Không hard-code thứ tự Unicode chi tiết khi chưa pin runtime/ICU/NLS data.
### Bài 31 — Case-sensitive có phải ordinal?

**Câu hỏi:** `Sort-Object -CaseSensitive` có đảm bảo thứ tự ordinal UTF-16 không?

**Đáp án:** Không. Case sensitivity và culture-aware collation là hai trục khác nhau. Khi hợp đồng yêu cầu ordinal, dùng `StringComparer.Ordinal`.

### Bài 32 — Ordinal equality

**Yêu cầu:** So hai strings không phụ thuộc CurrentCulture.

**Đáp án:**

~~~powershell
[string]::Equals('File', 'file', [StringComparison]::Ordinal)
~~~

Với input ASCII, kết quả là `False`.

### Bài 33 — OrdinalIgnoreCase

**Yêu cầu:** So hai strings không phân biệt case theo ordinal.

**Đáp án:**

~~~powershell
[string]::Equals('File', 'file', [StringComparison]::OrdinalIgnoreCase)
~~~

Với input này kết quả là `True`; nó không tự bỏ dấu.

### Bài 34 — Sort mảng ordinal

**Yêu cầu:** Dùng .NET sắp mảng string bằng ordinal.

**Đáp án:**

~~~powershell
[string[]]$values = @('b', 'A', 'a', 'B')
[Array]::Sort($values, [StringComparer]::Ordinal)
$values
~~~

`Array.Sort` sửa mảng tại chỗ; sao chép nếu cần giữ thứ tự trước đó.

### Bài 35 — Normalize trong PowerShell

**Yêu cầu:** So `é` tiền tổ hợp với `e` + combining acute sau NFC.

**Đáp án:**

~~~powershell
$a = [string]([char]0x00E9)
$b = 'e' + [string]([char]0x0301)

[string]::Equals(
    $a.Normalize([Text.NormalizationForm]::FormC),
    $b.Normalize([Text.NormalizationForm]::FormC),
    [StringComparison]::Ordinal
)
~~~

Với dữ liệu Unicode minh họa, kết quả là `True`.

### Bài 36 — Ordinal .NET so với UTF-8 bytes

**Câu hỏi:** .NET ordinal có giống so sánh UTF-8 bytes cho mọi Unicode strings không?

**Đáp án:** Không. .NET ordinal sắp theo UTF-16 code units; POSIX `LC_ALL=C sort` theo byte representation. Những chuỗi có supplementary Unicode characters có thể khác thứ tự.

### Bài 37 — Windows code page

**Câu hỏi:** `chcp 65001` có buộc `Sort-Object` xếp theo tiếng Việt không?

**Đáp án:** Không. Code page liên quan encoding của console, không phải lựa chọn culture-specific collator của .NET.

### Bài 38 — WSL so với PowerShell

**Tình huống:** `sort names.txt` trong WSL khác `Get-Content names.txt | Sort-Object` ở Windows.

**Đáp án:** Có thể do comparator, locale, runtime, decoder, newline hoặc representation. Cần kiểm tra cùng input bytes và tool versions trước khi kết luận.

### Bài 39 — Filename chứa newline

**Câu hỏi:** Vì sao `find . -type f | sort` không đại diện an toàn cho mọi POSIX filename?

**Đáp án:** Filename có thể chứa newline. GNU tools có `find -print0 | sort -z`; vẫn phải kiểm soát exit status, phạm vi files và output record contract.

### Bài 40 — UI so với identity

**Tình huống:** App cần hiển thị tên theo tiếng Việt nhưng hash các bản ghi theo khóa ổn định.

**Đáp án:** Dùng culture-aware collation ở nhánh UI và exact/ordinal comparator theo representation được định nghĩa ở nhánh identity. Search không phân biệt dấu là chính sách khác, cần search key riêng và bảo vệ collisions.

## 53. Checklist trước khi sắp xếp và so khớp dữ liệu

- [ ] Tôi phân biệt encoding, Unicode normalization và collation.
- [ ] Tôi biết producer sử dụng encoding nào và bytes đầu vào có hợp lệ không.
- [ ] Tôi xác định hợp đồng đang cần byte-order, ordinal hay thứ tự văn hóa.
- [ ] Tôi biết `LC_COLLATE` liên quan collation của nhiều POSIX utilities.
- [ ] Tôi biết `LC_CTYPE` liên quan character class, multibyte và case mapping.
- [ ] Tôi hiểu `LC_ALL` override các category riêng khi có hiệu lực.
- [ ] Tôi không dùng `LANGUAGE` như biến chỉ định collation.
- [ ] Tôi chạy `locale` và `locale -a` trước khi chọn locale đặc thù.
- [ ] Tôi không mặc định máy có `vi_VN.UTF-8` hoặc `C.UTF-8`.
- [ ] Tôi đặt biến locale ở **process thực hiện phép so sánh**, không chỉ source của pipe.
- [ ] Tôi không coi `LC_ALL=C sort` là cách sắp theo tiếng Việt.
- [ ] Tôi phân biệt `C` và `C.UTF-8` theo category/implementation.
- [ ] Tôi kiểm tra `sort` options, đặc biệt `-f`, `-d`, `-n`, `-V`, `-s`, `-u`.
- [ ] Tôi xác định sort key và tie-breaking policy.
- [ ] Tôi không coi stable sort là deterministic nếu input order không ổn định.
- [ ] Tôi định nghĩa identity/equality trước khi dùng `sort -u` hoặc `uniq`.
- [ ] Tôi parse số trước khi so numeric, không dùng lexical order.
- [ ] Tôi không dùng version-like sorting để thay SemVer comparator khi cần chính xác.
- [ ] Tôi phân biệt `[a-z]` với `[[:lower:]]` theo mục tiêu và locale.
- [ ] Tôi không coi `[a-z]` là portable all-Unicode lowercase.
- [ ] Tôi hiểu `grep -i` không tự bỏ dấu/diacritics.
- [ ] Tôi phân biệt ignore-case, ignore-accent và normalization.
- [ ] Tôi kiểm tra regex engine, runtime và Unicode data khi cần kết quả chính xác.
- [ ] Tôi biết Bash glob được shell expand trước lệnh ngoài.
- [ ] Tôi không dùng `LC_ALL=C printf ... [a-z]*` để kiểm soát glob của parent shell.
- [ ] Tôi xem phiên Bash trước khi dùng `globasciiranges` hoặc `nocasematch`.
- [ ] Tôi biết `tr`/`awk`/`sed` có implementation và Unicode support khác nhau.
- [ ] Tôi không tự coi một phép `tolower` là full Unicode casefold.
- [ ] Tôi hiểu NFC/NFD có thể làm hai chuỗi nhìn giống nhau nhưng bytes khác.
- [ ] Tôi không tự normalize filename trước khi mở path thật nếu OS chưa cho phép.
- [ ] Tôi cân nhắc các special cases như Turkish I, Greek sigma và German ß.
- [ ] Tôi giữ nguyên source data và tách search keys nếu cần accent-insensitive search.
- [ ] Tôi nhớ PowerShell `sort` thường là `Sort-Object`, không phải GNU sort.
- [ ] Tôi dùng `Get-Culture`/`Get-UICulture` để xem runtime culture trong PowerShell.
- [ ] Tôi kiểm tra `Sort-Object -Culture` và `-CaseSensitive` theo phiên PowerShell.
- [ ] Tôi không coi `-CaseSensitive` là ordinal comparator.
- [ ] Tôi dùng `StringComparer.Ordinal`/`OrdinalIgnoreCase` khi yêu cầu rõ.
- [ ] Tôi biết ordinal .NET UTF-16 khác raw UTF-8 byte order ở một số chuỗi.
- [ ] Tôi biết `String.Length` đếm UTF-16 code units, không phải grapheme clusters.
- [ ] Tôi phân biệt Windows console code page với globalization/collation.
- [ ] Tôi không mặc định `LANG=C` bắt mọi Windows program dùng POSIX locale.
- [ ] Tôi hiểu WSL Bash, Git Bash, macOS và PowerShell có toolchains khác nhau.
- [ ] Tôi pin comparator, runtime/Unicode version khi exact output phải ổn định.
- [ ] Tôi có test cho ASCII, hoa/thường, dấu, normalization và empty string.
- [ ] Tôi kiểm tra newline/BOM/record delimiter khi tạo manifest/hash.
- [ ] Tôi chỉ log sample dữ liệu an toàn, không dump PII/secret để debug locale.
- [ ] Tôi xác minh stdout/stderr và exit status, không chỉ xem kết quả trên màn hình.
- [ ] Tôi giữ source data nguyên vẹn và tách display sort khỏi identity comparison.
- [ ] Tôi có thể giải thích vì sao hai host khác locale cho kết quả khác nhau.
- [ ] Tôi sửa đúng lớp: encoding, normalization, comparator hoặc file record protocol.

## 54. Ghi nhớ
**Locale có thể làm cùng một lệnh cho kết quả khác nhau trên cùng dữ liệu.** Trong nhiều POSIX tools, `LC_COLLATE` liên quan thứ tự sắp xếp, còn `LC_CTYPE` liên quan character classes, multibyte và case mapping. `LC_ALL` khi có hiệu lực override các category riêng; `LANG` cung cấp fallback. Hãy kiểm tra `locale`/`locale -a` và đặt locale tạm cho **process thực hiện phép sort/match**. `LC_ALL=C sort` hữu ích khi muốn byte-order cho automation, nhưng **không phải quy tắc sắp từ điển tiếng Việt**.

**Range, class, ignore-case và Unicode normalization không phải cùng một thao tác.** Regex `[a-z]` không phải định nghĩa portable cho mọi Unicode lowercase letter; `[[:lower:]]` phụ thuộc classification/locale; `grep -i` hoặc `sort -f` xử lý case chứ không tự bỏ dấu. Hai chuỗi có thể nhìn giống nhau nhưng khác UTF-8 bytes do NFC/NFD, hoặc là hai ký tự hoàn toàn khác nhau. Khi cần tìm kiếm theo ngôn ngữ tự nhiên, chọn **collation/search policy** rõ, kiểm soát Unicode data và giữ nguyên thông tin nguồn.

**Sắp xếp hiển thị và so sánh identity cần hợp đồng riêng.** PowerShell `Sort-Object` dùng semantics của .NET/culture và không đồng nghĩa GNU `sort` trong WSL. `StringComparer.Ordinal` hữu ích cho exact .NET string comparisons; ordinal UTF-16 không phải raw UTF-8 byte ordering với mọi Unicode string. Collation data có thể thay đổi theo phiên bản ICU/NLS/libc/OS. Khi tạo CI snapshots, manifest, hash hoặc dedup, cần pin encoding, comparator, tool/runtime version, newline/record boundaries và xử lý ties, thay vì chỉ đặt một biến `LANG`.

**Chẩn đoán phải bắt đầu từ dữ liệu thật:** bytes đã decode đúng chưa? Hai chuỗi có cùng normalization không? Nhu cầu là sắp số, version, văn hóa hay byte order? Comparator nằm ở process nào và phiên bản nào? Nếu chưa rõ, hãy tạo một tập dữ liệu nhỏ gồm ASCII, chữ hoa/thường, chữ có dấu và combining marks rồi kiểm tra với **mỗi lần chỉ thay một yếu tố**. Khi hợp đồng so khớp được viết rõ, các script Bash, PowerShell, Windows, WSL, macOS và CI sẽ dễ tái hiện và an toàn với dữ liệu hơn.







