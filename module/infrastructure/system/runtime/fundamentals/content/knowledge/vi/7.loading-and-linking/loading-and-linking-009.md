# Xung đột ký hiệu, thiếu thư viện và không tương thích phiên bản

## 1. Vì sao chương trình có thể build được nhưng không nạp hoặc chạy được?

Một chương trình thường được tạo từ nhiều đơn vị mã và thư viện. Trong lúc build, công cụ biên dịch và liên kết kiểm tra một phần các tham chiếu, chọn thư viện và tạo executable hoặc gói triển khai. Đến lúc khởi chạy, bộ nạp lại phải tìm các thư viện thực tế, ánh xạ chúng vào tiến trình và kết nối những ký hiệu cần thiết. Một thành phần có thể tồn tại trên máy build nhưng không có trên máy đích; hai thư viện có cùng tên có thể xuất ra những định nghĩa không tương thích; hoặc phiên bản thư viện mới có thể không còn cung cấp giao diện mà ứng dụng cũ cần.

Những tình huống này tạo ra ba nhóm vấn đề thường gặp:

- **Xung đột hoặc thiếu ký hiệu (symbol conflict / unresolved symbol):** tham chiếu không được giải quyết đúng, không tìm thấy định nghĩa hoặc có nhiều định nghĩa cạnh tranh.
- **Thiếu thư viện (missing library/dependency):** loader không tìm được thư viện bắt buộc, hoặc một phụ thuộc bắc cầu của thư viện đó bị thiếu.
- **Không tương thích phiên bản (version incompatibility):** thư viện có tồn tại nhưng không đáp ứng hợp đồng API/ABI hoặc hành vi mà chương trình yêu cầu.

Bài học thuộc chương **Nạp mã và liên kết** của **RUNTIME_FUNDAMENTALS** — tìm hiểu runtime độc lập với ngôn ngữ lập trình. Runtime ở đây là runtime của **chương trình và phần mềm nói chung**, không giới hạn ở một ngôn ngữ cụ thể. Các khái niệm được áp dụng cho executable native, thư viện dùng chung, module, plugin, máy ảo và các môi trường thực thi khác.

**Điểm cốt lõi:** «tìm thấy một thư viện cùng tên» không chứng minh thư viện đó đúng. Chương trình cần đúng thành phần, đúng ký hiệu, đúng kiến trúc, đúng ABI và đúng hành vi tương thích.

## 2. Vị trí các lỗi trong vòng đời build, link, load và execute

| Giai đoạn | Công việc | Lỗi thường gặp |
| --- | --- | --- |
| **Biên dịch** | Phân tích đơn vị mã và tạo object/bytecode | Thiếu khai báo, kiểu không hợp lệ, không tạo được object |
| **Liên kết khi build** | Kết hợp object, giải quyết symbol tĩnh, ghi metadata phụ thuộc | Undefined reference, duplicate definition, thư viện không phù hợp |
| **Nạp lúc khởi động** | Tìm executable, ánh xạ thư viện và giải quyết tham chiếu cần thiết | Missing shared library, sai kiến trúc, symbol không có ở thư viện thực tế |
| **Nạp module theo nhu cầu** | Tìm và kết nối plugin/thư viện khi một chức năng được gọi | Thiếu plugin, sai phiên bản hoặc thiếu symbol chỉ lộ ra khi dùng |
| **Thực thi** | Gọi mã đã được liên kết và sử dụng các giao diện | Hành vi sai do ABI/semantic incompatibility, lỗi bộ nhớ hoặc quy tắc gọi không khớp |

```mermaid
flowchart TD
    SRC["Mã nguồn / object / module"] --> BUILD["Biên dịch và liên kết"]
    BUILD --> B{"Build/link thành công?"}
    B -->|"Không"| E1["Lỗi compile hoặc link"]
    B -->|"Có"| ART["Tạo tác được phát hành"]
    ART --> LOAD["Loader tìm và nạp phụ thuộc"]
    LOAD --> L{"Đủ thư viện và symbol?"}
    L -->|"Không"| E2["Lỗi nạp / liên kết động"]
    L -->|"Có"| ABI["Kiểm tra khả năng tương thích"]
    ABI --> A{"ABI/API/hành vi phù hợp?"}
    A -->|"Không"| E3["Lỗi tương thích"]
    A -->|"Có"| RUN["Thực thi chương trình"]
    RUN --> DYN["Có thể nạp thêm module khi cần"]
```

Sơ đồ chỉ ra các điểm có thể phát sinh lỗi, không khẳng định mọi hệ thống đều kiểm tra toàn bộ tương thích trước khi chạy. Một số vấn đề chỉ xuất hiện khi hàm được gọi, dữ liệu được trao đổi hoặc một plugin được nạp.

## 3. Symbol là gì và tại sao có thể xung đột?

**Symbol (ký hiệu)** là tên hoặc định danh mà công cụ liên kết dùng để đại diện cho một hàm, biến, dữ liệu hoặc điểm vào có thể được tham chiếu từ đơn vị mã khác. Ví dụ, một module gọi hàm `calculate_total`; linker cần tìm định nghĩa tương ứng và kết nối lời gọi đó với địa chỉ/định danh thích hợp.

### 3.1. Tham chiếu chưa được giải quyết

Một **undefined symbol / unresolved reference** xảy ra khi một đơn vị mã tham chiếu đến symbol nhưng quá trình liên kết không tìm thấy định nghĩa phù hợp trong những object hoặc thư viện được cung cấp.

Nguyên nhân có thể gồm:

- Quên đưa object hoặc thư viện chứa định nghĩa vào lệnh link.
- Thư viện được cung cấp không export symbol cần thiết.
- Symbol bị đổi tên, đổi namespace hoặc bị ẩn bởi chính sách visibility.
- Đang chọn nhầm phiên bản thư viện hoặc nhầm kiến trúc.
- Định nghĩa chỉ có trong một module tùy chọn nhưng module đó chưa được nạp.
- Tên symbol được biến đổi theo quy ước biên dịch (name mangling) không khớp giữa các thành phần.

Ví dụ khái niệm:

```text
module-report:
    gọi build_report(data)

thư viện được liên kết:
    export build_summary(data)
```

Tên hàm được tham chiếu và tên hàm được export khác nhau. Nếu không có ánh xạ tương ứng, linker không thể tự suy đoán rằng `build_summary` chính là `build_report`.

### 3.2. Nhiều định nghĩa cạnh tranh

**Duplicate symbol / multiple definition** xảy ra khi nhiều đơn vị mã cùng cung cấp một symbol mà quy tắc liên kết không cho phép có nhiều định nghĩa như vậy.

```text
module-a.o: định nghĩa parse_config
module-b.o: định nghĩa parse_config
application.o: gọi parse_config

Linker: có nhiều định nghĩa cạnh tranh cho parse_config
```

Lỗi có thể xuất hiện vì cùng một object được đưa vào nhiều lần, hai thư viện tĩnh cùng chứa một phần mã, hoặc một hàm/biến toàn cục vô tình được định nghĩa trong nhiều module.

Một số hệ thống có quy tắc riêng cho symbol yếu (*weak symbol*), symbol mạnh (*strong symbol*), symbol interposition hoặc ưu tiên thứ tự thư viện. Không nên mặc định rằng mọi định nghĩa trùng đều gây cùng một lỗi: kết quả phụ thuộc định dạng, linker và chính sách nền tảng. Tuy nhiên, dựa vào thứ tự tình cờ để chọn một định nghĩa thường làm build khó dự đoán và dễ tạo lỗi khi thay đổi môi trường.

### 3.3. Trùng tên không luôn đồng nghĩa trùng symbol

Hai hàm có cùng tên hiển thị có thể khác namespace, module, phiên bản symbol hoặc quy ước gọi. Ngược lại, hai thư viện khác tên file có thể export cùng một symbol toàn cục. Cần xem **định danh mà linker thực sự sử dụng**, không chỉ nhìn tên hàm trong mã nguồn hoặc tên thư viện.

## 4. Thiếu thư viện: không chỉ là thiếu một file

Một executable liên kết động thường ghi thông tin về những thư viện mà nó cần. Khi khởi động, loader/dynamic linker phải tìm các thư viện này theo quy tắc của nền tảng.

### 4.1. Các dạng thiếu hụt

| Dạng thiếu | Ví dụ | Tác động |
| --- | --- | --- |
| **Thiếu thư viện trực tiếp** | Executable yêu cầu `lib-format`, máy đích không có | Loader không thể nạp executable |
| **Thiếu phụ thuộc bắc cầu** | Ứng dụng tìm được `lib-format`, nhưng thư viện này cần `lib-codec` không có | Nạp thư viện thất bại dù phụ thuộc trực tiếp tồn tại |
| **Sai vị trí** | Thư viện có trên máy nhưng nằm ngoài đường dẫn tìm kiếm | Loader báo không tìm thấy |
| **Sai kiến trúc/định dạng** | Có file cùng tên nhưng binary được build cho CPU hoặc định dạng khác | Loader từ chối nạp |
| **Thiếu phiên bản symbol** | Có thư viện cùng tên nhưng không export phiên bản symbol yêu cầu | Nạp/liên kết động thất bại |
| **Thiếu module tùy chọn** | Plugin chỉ được tìm khi mở một tính năng | Chương trình chạy được, chức năng cụ thể thất bại |

### 4.2. Phụ thuộc bắc cầu

Giả sử ứng dụng dùng thư viện A; A lại dùng B; B cần C. Dù ứng dụng tìm thấy A và B, thiếu C vẫn có thể làm chuỗi nạp thất bại.

```mermaid
flowchart TD
    APP["Ứng dụng"] --> A["Thư viện A"]
    A --> B["Thư viện B"]
    B --> C["Thư viện C"]
    C --> MISS["Không tìm thấy C"]
    MISS --> FAIL["Không thể hoàn tất nạp chuỗi phụ thuộc"]
```

Vì vậy, kiểm kê phụ thuộc chỉ dựa trên thư viện mà ứng dụng gọi trực tiếp là chưa đủ. Cần biết **toàn bộ đồ thị phụ thuộc cần cho đường chạy đang xét**, bao gồm những phụ thuộc của shared library và plugin.

### 4.3. Thư viện có trên máy nhưng loader vẫn không tìm thấy

Loader có thể tìm theo các vị trí và quy tắc cụ thể: metadata của executable, đường dẫn tương đối/được cấu hình, thư mục ứng dụng, thư mục hệ thống, cache thư viện hoặc biến môi trường. Quy tắc khác nhau theo OS, định dạng binary và cấu hình bảo mật.

Một thư viện «đang tồn tại đâu đó trên đĩa» không có nghĩa loader sẽ tìm thấy nó. Mặt khác, thêm một thư mục không tin cậy vào đường tìm kiếm có thể khiến loader nạp nhầm thư viện độc hại.

## 5. Không tương thích phiên bản: thư viện tồn tại nhưng vẫn sai

Một ứng dụng có thể tìm thấy thư viện đúng tên, nhưng thư viện đó không cung cấp giao diện mà ứng dụng cần. «Phiên bản» ở đây không chỉ là con số version trên tên file; nó liên quan đến nhiều lớp hợp đồng.

### 5.1. Tương thích API

**API (Application Programming Interface)** là giao diện mà mã nguồn hoặc thành phần phần mềm sử dụng. Nó bao gồm các hàm, kiểu, tham số, quy tắc gọi và hành vi được công bố.

Nếu thư viện mới xóa một hàm, đổi tham số bắt buộc hoặc thay đổi kiểu dữ liệu trong API, mã nguồn ứng dụng có thể không còn biên dịch được khi build lại. Tuy nhiên, một executable đã build trước đó có thể vẫn tồn tại và chỉ gặp lỗi khi loader hoặc runtime tìm symbol tương ứng.

### 5.2. Tương thích ABI

**ABI (Application Binary Interface)** là hợp đồng ở mức nhị phân giữa các thành phần đã biên dịch. Nó có thể bao gồm:

- Tên và phiên bản symbol được export.
- Quy ước truyền tham số, trả kết quả và sử dụng thanh ghi/stack.
- Kích thước, alignment và layout của cấu trúc dữ liệu.
- Cách quản lý đối tượng, ngoại lệ và ranh giới gọi hàm.
- Định dạng binary và những quy ước phụ thuộc nền tảng.

Một thay đổi API có thể làm mã nguồn cũ không build được. Một thay đổi ABI có thể khiến executable cũ không liên kết/nạp được hoặc hoạt động sai khi gọi vào thư viện mới.

### 5.3. Tương thích hành vi (semantic compatibility)

Ngay cả khi symbol và ABI không đổi, thư viện mới vẫn có thể thay đổi **ý nghĩa hoặc hành vi** của hàm. Ví dụ:

- Trước đây hàm trả về giá trị mặc định khi không tìm thấy dữ liệu; bản mới ném lỗi.
- Trước đây hàm giữ quyền sở hữu bộ đệm; bản mới chuyển quyền sở hữu cho bên gọi.
- Trước đây thao tác được bảo đảm an toàn khi gọi đồng thời; bản mới yêu cầu đồng bộ từ ứng dụng.
- Trước đây một trường cấu hình không có nghĩa đặc biệt; bản mới diễn giải trường đó theo cách khác.

Đây là dạng không tương thích khó phát hiện hơn vì chương trình có thể nạp và chạy, nhưng kết quả nghiệp vụ thay đổi.

### Bảng phân biệt ba loại hợp đồng

| Loại tương thích | Điều gì phải khớp? | Lỗi thường thấy |
| --- | --- | --- |
| **API** | Giao diện mà mã nguồn sử dụng | Không build được hoặc phải sửa mã nguồn |
| **ABI** | Giao diện nhị phân giữa các thành phần | Undefined/versioned symbol, lỗi gọi hàm, hỏng dữ liệu |
| **Semantic** | Hành vi và ý nghĩa của giao diện | Chạy được nhưng kết quả hoặc hiệu ứng phụ sai |

## 6. Quy ước phiên bản và symbol versioning

Một số nền tảng dùng tên thư viện có phiên bản, metadata tương thích hoặc **symbol versioning** để xác định chương trình yêu cầu phiên bản giao diện nào. Điều này giúp phân biệt:

- File thư viện có tên/định danh nào.
- Phiên bản ABI mà thư viện cung cấp.
- Symbol cụ thể nào được export và phiên bản symbol tương ứng.
- Những phiên bản mà executable đã được liên kết để yêu cầu.

Ví dụ khái niệm:

```text
Application requires:
    library: lib-data
    symbol: parse_record
    symbol-version: DATA_2

Machine provides:
    library: lib-data
    symbol: parse_record
    symbol-version: DATA_1
```

Tên file và tên hàm có thể trùng nhưng phiên bản symbol không đáp ứng. Loader có thể từ chối liên kết thay vì cho ứng dụng chạy với một định nghĩa không tương thích.

**Semantic versioning** (MAJOR.MINOR.PATCH) là một quy ước phát hành phổ biến, trong đó số MAJOR thường biểu thị thay đổi không tương thích theo chính sách của dự án. Tuy nhiên, không phải mọi thư viện đều tuân theo quy ước này, và số version tự nó không chứng minh ABI ổn định. Cần dựa vào chính sách tương thích, metadata và kiểm thử của nhà cung cấp.

## 7. Vì sao lỗi có thể chỉ xuất hiện khi chạy một chức năng?

Không phải mọi thư viện hay symbol đều được nạp và giải quyết cùng lúc. Một số hệ thống sử dụng:

- **Lazy binding:** chỉ phân giải một số lời gọi động khi chúng được gọi lần đầu.
- **Dynamic loading:** chương trình chủ động nạp plugin/module theo nhu cầu.
- **Optional dependency:** phụ thuộc chỉ cần cho một tính năng.
- **Reflection hoặc plugin discovery:** module được tìm theo metadata hoặc cấu hình khi runtime đã bắt đầu.

Ví dụ: ứng dụng khởi động với thư viện xử lý dữ liệu chính; chức năng «Xuất báo cáo PDF» mới nạp module PDF. Nếu module PDF thiếu symbol hoặc ABI không tương thích, ứng dụng vẫn có thể mở giao diện bình thường nhưng lỗi khi người dùng chọn chức năng.

### Minh họa thời điểm lỗi

```text
t0  Loader nạp executable và thư viện cốt lõi
t1  Ứng dụng khởi tạo và sẵn sàng
t2  Người dùng yêu cầu xuất báo cáo
t3  Runtime tìm và nạp plugin PDF
t4  Plugin thiếu symbol cần thiết
t5  Chức năng xuất báo cáo thất bại
```

Không nên kết luận «ứng dụng khởi động thành công thì tất cả phụ thuộc đều đúng». Cần kiểm thử các tính năng nạp muộn và các nhánh ít dùng.

## 8. Nguyên nhân thường gặp của xung đột symbol

| Nguyên nhân | Biểu hiện | Hướng kiểm tra |
| --- | --- | --- |
| Đưa cùng object vào nhiều lần | Multiple definition | Kiểm tra danh sách object và lệnh link |
| Hai thư viện định nghĩa symbol toàn cục trùng nhau | Linker báo duplicate hoặc chọn nhầm theo quy tắc nền tảng | Kiểm tra symbol table và thứ tự liên kết |
| Khác quy ước đặt tên | Undefined symbol dù hàm có trong mã nguồn | Kiểm tra name mangling, namespace, export |
| Symbol bị ẩn hoặc không export | Thư viện có mã nhưng loader không tìm được symbol | Kiểm tra visibility/export list |
| Link sai phiên bản thư viện | Symbol yêu cầu không có | Kiểm tra version, ABI và đường dẫn thư viện thực tế |
| Trộn kiến trúc hoặc ABI | Symbol/relocation không hợp lệ hoặc loader từ chối | Kiểm tra metadata binary và toolchain target |
| Plugin dùng nhầm bản thư viện khác | Chạy được trong môi trường này nhưng lỗi trong môi trường khác | Kiểm tra dependency graph và thứ tự tìm kiếm |

### Strong và weak symbol

Một số định dạng và linker cho phép symbol được đánh dấu **weak**. Nếu có một định nghĩa mạnh tương ứng, linker có thể ưu tiên định nghĩa mạnh; nếu không, quy tắc cụ thể của nền tảng quyết định cách xử lý symbol yếu.

Weak symbol hữu ích cho cơ chế thay thế hoặc mặc định trong một số thiết kế, nhưng có thể làm lỗi khó nhận ra nếu nhóm phát triển dựa vào một định nghĩa yếu mà không kiểm soát symbol thực tế được chọn. Không nên dùng weak symbol để che giấu việc thiếu phụ thuộc thiết yếu.

## 9. Nguyên nhân thường gặp của thiếu thư viện

### 9.1. Máy build và máy chạy khác nhau

Máy build có thể đã cài một bộ thư viện đầy đủ; máy triển khai tối giản chỉ có OS cơ bản. Nếu executable vô tình liên kết động với thư viện có sẵn trên máy build, gói phát hành có thể thiếu phụ thuộc đó.

**Cách phòng ngừa:** build hoặc kiểm thử trong môi trường gần với máy đích; tạo manifest phụ thuộc; kiểm tra tạo tác trong image/máy sạch.

### 9.2. Thiếu phụ thuộc bắc cầu

Nhóm phát triển chỉ liệt kê thư viện trực tiếp nhưng bỏ sót thư viện mà chúng cần. Đến khi nạp trên máy đích, loader báo thiếu một thành phần không được khai báo rõ.

**Cách phòng ngừa:** kiểm kê toàn bộ dependency graph và kiểm thử nạp đầy đủ các module cần thiết.

### 9.3. Đường dẫn tìm kiếm không ổn định

Ứng dụng chạy được trong thư mục build vì loader tìm thấy thư viện qua đường dẫn môi trường cục bộ. Khi triển khai, thư mục làm việc hoặc biến môi trường thay đổi khiến thư viện không được tìm thấy.

**Cách phòng ngừa:** cấu hình đường dẫn nạp có chủ đích, ưu tiên vị trí đáng tin cậy, tránh dựa vào môi trường shell cá nhân.

### 9.4. Tên file tồn tại nhưng không đúng binary

Một file cùng tên có thể dành cho kiến trúc khác, định dạng khác hoặc ABI khác. Loader tìm thấy file nhưng vẫn từ chối nạp.

**Cách phòng ngừa:** kiểm tra metadata kiến trúc/định dạng và nguồn gốc thư viện, không chỉ kiểm tra sự tồn tại của tên file.

## 10. Nguyên nhân thường gặp của không tương thích phiên bản

### 10.1. Phiên bản runtime quá cũ

Executable được build với API/symbol chỉ có trong thư viện mới; môi trường triển khai vẫn cung cấp phiên bản cũ. Loader không tìm được symbol hoặc runtime từ chối định dạng.

### 10.2. Cập nhật thư viện phá vỡ ABI

Thư viện mới thay đổi giao ước nhị phân nhưng vẫn được đặt vào vị trí mà executable cũ tìm kiếm. Chương trình có thể không nạp được hoặc lỗi khi gọi.

### 10.3. Thay đổi hành vi mà không đổi symbol

Hàm vẫn có tên và chữ ký tương tự nhưng thay đổi quy tắc xử lý. Đây là lý do kiểm tra symbol đơn thuần không thể xác nhận tương thích hoàn toàn.

### 10.4. Trộn các phiên bản của nhiều thành phần

Một plugin được build với thư viện A phiên bản mới, trong khi ứng dụng chủ lại nạp bản cũ. Hai thành phần có thể cùng yêu cầu symbol trùng tên nhưng giả định khác nhau về ABI hoặc trạng thái toàn cục.

### 10.5. Nhiều bản runtime cùng tồn tại

Máy đích có thể có nhiều phiên bản thư viện. Nếu đường dẫn tìm kiếm không rõ ràng, ứng dụng có thể nạp bản khác với bản đã được kiểm thử. Đây là nguyên nhân phổ biến khiến «máy A chạy, máy B lỗi» dù cả hai đều có thư viện cùng tên.

## 11. Quy trình chẩn đoán có hệ thống

Khi gặp lỗi liên kết hoặc nạp mã, hãy thu thập bằng chứng theo thứ tự:

1. **Xác định giai đoạn:** lỗi xảy ra ở build/link, lúc khởi động, khi nạp module hay sau khi gọi một hàm?
2. **Xác định tạo tác thực tế:** executable/module nào đang được chạy? Hash, phiên bản, kiến trúc và nguồn phát hành là gì?
3. **Xác định thư viện thực tế:** loader đã tìm ở đâu và nạp file nào? Đường dẫn có đúng với kỳ vọng không?
4. **Kiểm tra symbol:** symbol nào được yêu cầu, symbol nào được export, có xung đột hoặc khác phiên bản không?
5. **Kiểm tra tương thích:** ABI, kiến trúc, OS, runtime và chính sách phiên bản có khớp không?
6. **Kiểm tra phụ thuộc bắc cầu:** các thư viện mà module phụ thuộc có tồn tại và tương thích không?
7. **Tái hiện trong môi trường sạch:** dùng đúng gói và cấu hình triển khai để tránh phụ thuộc ẩn từ máy phát triển.
8. **Kiểm thử đường chạy liên quan:** chạy chức năng nạp plugin hoặc gọi symbol nghi vấn, không chỉ mở ứng dụng.

### Bằng chứng nên ghi nhận

| Bằng chứng | Mục đích |
| --- | --- |
| Thông báo lỗi đầy đủ và giai đoạn xuất hiện | Xác định loader/linker đang phàn nàn điều gì |
| Đường dẫn thư viện thực tế | Phát hiện nạp nhầm hoặc thiếu đường dẫn |
| Metadata binary và kiến trúc | Phát hiện sai định dạng/CPU |
| Danh sách symbol cần và symbol cung cấp | Xác định unresolved, duplicate hoặc version mismatch |
| Manifest/đồ thị phụ thuộc | Tìm phụ thuộc bắc cầu bị thiếu |
| Phiên bản runtime/thư viện | Kiểm tra tương thích phiên bản |
| Log nạp plugin và thời điểm gọi | Phát hiện lỗi nạp muộn |
| Hash và nguồn phát hành | Xác nhận đúng tạo tác, tránh so sánh nhầm bản |

## 12. Công cụ quan sát: dùng đúng loại, đúng nền tảng

Tùy hệ điều hành và định dạng executable, có các nhóm công cụ giúp xem thông tin:

| Nhóm công cụ | Câu hỏi trả lời | Ví dụ loại công cụ |
| --- | --- | --- |
| **Xem định dạng và kiến trúc binary** | Tệp dành cho OS/CPU nào? | Binary header inspector |
| **Xem symbol** | Symbol nào được import/export? | Symbol table viewer |
| **Xem phụ thuộc thư viện** | Executable yêu cầu shared library nào? | Dependency inspector |
| **Theo dõi loader** | Loader tìm/nạp file ở đâu? | Loader diagnostics hoặc system tracing |
| **Theo dõi system calls/file access** | Chương trình đã thử mở file nào và kết quả ra sao? | System call/file tracing |
| **Kiểm tra package/runtime** | Gói nào cung cấp thư viện và phiên bản nào? | Package manager, manifest scanner |

Tên lệnh cụ thể khác nhau giữa Linux, Windows, macOS và các nền tảng khác. Không nên áp dụng một công cụ ELF cho executable PE hoặc Mach-O mà không kiểm tra định dạng. Khi chia sẻ log, cần loại bỏ đường dẫn cá nhân và thông tin nhạy cảm nếu chúng không cần cho chẩn đoán.

## 13. Khắc phục xung đột symbol

| Trường hợp | Cách khắc phục có thể phù hợp |
| --- | --- |
| Object được đưa vào hai lần | Sửa cấu hình build/link để mỗi định nghĩa chỉ được đưa vào theo đúng thiết kế |
| Hai thư viện có symbol toàn cục trùng | Đổi phạm vi/visibility, namespace hoặc thiết kế export; tránh phụ thuộc vào thứ tự link tình cờ |
| Thiếu định nghĩa | Bổ sung đúng module/thư viện hoặc sửa tham chiếu theo API thực tế |
| Name mangling không khớp | Đồng nhất quy ước biên dịch/giao diện nhị phân và cách export |
| Symbol không được export | Điều chỉnh export list/visibility nếu đó là giao diện được hỗ trợ |
| Symbol version không khớp | Dùng phiên bản thư viện đáp ứng hợp đồng hoặc build lại theo giao diện được hỗ trợ |

Không nên «sửa» bằng cách thêm một định nghĩa giả có cùng tên để linker hết báo lỗi. Nếu định nghĩa không thực hiện đúng hợp đồng, chương trình có thể build thành công nhưng gây hỏng dữ liệu hoặc lỗi khó truy vết khi chạy.

## 14. Khắc phục thiếu thư viện và không tương thích phiên bản

### 14.1. Bổ sung đúng thư viện

Nếu thư viện thực sự là phụ thuộc bắt buộc, triển khai đúng phiên bản, kiến trúc và nguồn đáng tin cậy. Có thể cài bằng cơ chế quản lý gói của nền tảng hoặc đóng gói cùng ứng dụng theo chính sách phát hành.

Không tải một file cùng tên từ nguồn không xác minh và chép vào thư mục hệ thống. Cần kiểm tra chữ ký/hash, nguồn cung cấp, phụ thuộc bắc cầu và giấy phép nếu có.

### 14.2. Cố định phiên bản (version pinning)

Khóa phiên bản thư viện hoặc runtime trong manifest/lockfile/image giúp môi trường build và triển khai sử dụng cùng bộ thành phần đã kiểm thử. Tuy nhiên, pinning không có nghĩa là giữ mã cũ mãi mãi: cần quy trình chủ động nâng phiên bản, xử lý bản vá bảo mật và kiểm thử lại.

### 14.3. Side-by-side deployment

Nếu nhiều ứng dụng cần những phiên bản thư viện khác nhau, có thể triển khai nhiều bản song song trong các vị trí tách biệt và cấu hình mỗi ứng dụng nạp đúng bản. Cách này giảm xung đột giữa ứng dụng nhưng tăng dung lượng, số phiên bản cần vá và độ phức tạp vận hành.

### 14.4. Rebuild hoặc nâng cấp ứng dụng

Nếu thư viện mới không giữ ABI/API cũ, nhóm phát triển có thể cần cập nhật mã nguồn, điều chỉnh giao diện rồi build lại. Không nên ép executable cũ dùng thư viện mới bằng cách đổi tên file hoặc tạo symbolic link nếu hợp đồng nhị phân không tương thích.

### 14.5. Rollback có kiểm soát

Khi bản cập nhật gây lỗi, có thể quay về bộ tạo tác và thư viện đã biết là tương thích. Rollback cần xét cả dữ liệu đã được thay đổi, schema và trạng thái tiến trình; chỉ đổi file thư viện có thể không đủ nếu tiến trình đang giữ mapping của bản cũ hoặc dữ liệu đã được nâng cấp theo phiên bản mới.

## 15. Phòng ngừa bằng quản lý phụ thuộc

### Manifest và lockfile

Một manifest phụ thuộc mô tả thư viện/module mà tạo tác cần; lockfile hoặc metadata triển khai có thể cố định phiên bản và nguồn cung cấp. Tùy hệ thống, thông tin này có thể được nhúng trong binary, đặt trong gói hoặc quản lý bởi nền tảng.

### Kiểm thử môi trường sạch

Chạy tạo tác trong một môi trường tối giản, chỉ có những thành phần đã công bố. Cách này giúp phát hiện thư viện vô tình có sẵn trên máy phát triển. Nên kiểm thử cả:

- Khởi động cơ bản.
- Đường xử lý chính.
- Plugin/module nạp theo nhu cầu.
- Trường hợp phụ thuộc thiếu hoặc sai phiên bản.
- Cập nhật và rollback thư viện.

### Kiểm kê thành phần và bản vá

Ghi nhận thư viện nào được link tĩnh, thư viện nào được link động và module nào được tải lúc runtime. Nếu chỉ quét shared library trên máy triển khai, các thư viện đã nhúng tĩnh trong executable có thể bị bỏ sót. Cần kết hợp metadata build, danh sách thành phần (SBOM nếu quy trình hỗ trợ) và quét tạo tác.

### Kiểm soát nguồn nạp

Đảm bảo thư mục chứa thư viện không bị người không tin cậy ghi; tránh đường dẫn tìm kiếm mơ hồ; kiểm tra chữ ký và nguồn gốc plugin. Việc nạp thư viện là hành động đưa mã vào tiến trình, vì vậy cần được xem là một ranh giới bảo mật.

## 16. Ví dụ xuyên suốt: ứng dụng chủ và plugin

Một ứng dụng quản lý dữ liệu có chức năng cơ bản và một plugin xuất báo cáo. Ứng dụng chủ và plugin được build ở hai thời điểm khác nhau.

### Trạng thái ban đầu

- Ứng dụng chủ yêu cầu symbol `create_exporter` từ giao diện plugin version 2.
- Plugin được cài là bản version 1, chỉ export giao diện cũ.
- Loader tìm được file plugin nhưng quá trình liên kết không thể giải quyết symbol version cần thiết.

Ứng dụng chủ vẫn có thể khởi động nếu plugin chỉ được nạp khi người dùng chọn «Xuất báo cáo». Lỗi chỉ xuất hiện khi chức năng được gọi.

### Các hướng xử lý

1. Triển khai plugin version 2 tương thích với ứng dụng chủ.
2. Nếu cần hỗ trợ plugin cũ, duy trì một lớp adapter tương thích và kiểm thử hành vi.
3. Nếu giao diện đã thay đổi phá vỡ tương thích, công bố rõ phiên bản tối thiểu và từ chối nạp plugin cũ với thông báo cụ thể.
4. Kiểm tra chữ ký/nguồn plugin và các phụ thuộc bắc cầu trước khi nạp.

### Luồng xử lý mong muốn

```mermaid
sequenceDiagram
    participant User as Người dùng
    participant Host as Ứng dụng chủ
    participant Loader as Bộ nạp module
    participant Plugin as Plugin xuất báo cáo
    User->>Host: Khởi động ứng dụng
    Host->>Host: Nạp thành phần cốt lõi
    Host-->>User: Sẵn sàng cho chức năng cơ bản
    User->>Host: Chọn Xuất báo cáo
    Host->>Loader: Nạp plugin theo nhu cầu
    Loader->>Plugin: Kiểm tra định dạng, phiên bản, symbol
    alt Plugin tương thích
        Plugin-->>Loader: Nạp thành công
        Loader-->>Host: Cung cấp giao diện plugin
        Host-->>User: Xuất báo cáo
    else Plugin không tương thích
        Loader-->>Host: Lỗi phiên bản/symbol cụ thể
        Host-->>User: Chức năng chưa khả dụng
    end
```

Ứng dụng không nên coi «file plugin tồn tại» là điều kiện đủ. Cần xác minh giao diện, symbol, phiên bản, kiến trúc và phụ thuộc của plugin.

## 17. Checklist chẩn đoán và nghiệm thu

- [ ] Xác định lỗi phát sinh ở compile, link, load, dynamic loading hay execution.
- [ ] Xác nhận đúng executable/module đang được chạy bằng phiên bản và hash.
- [ ] Kiểm tra kiến trúc CPU, định dạng binary, OS và ABI.
- [ ] Kiểm tra symbol được yêu cầu và symbol được export.
- [ ] Phát hiện định nghĩa trùng hoặc tham chiếu chưa được giải quyết.
- [ ] Liệt kê thư viện trực tiếp và phụ thuộc bắc cầu.
- [ ] Xác nhận loader tìm thấy đúng file ở vị trí tin cậy.
- [ ] Kiểm tra phiên bản ABI/symbol và hợp đồng API/semantic.
- [ ] Kiểm thử chức năng có lazy binding hoặc plugin nạp muộn.
- [ ] Thử trên môi trường sạch theo đúng cấu hình triển khai.
- [ ] Xác nhận quy trình cập nhật, rollback và vá bảo mật.
- [ ] Kiểm kê cả thư viện link tĩnh lẫn thư viện nạp động.

## 18. Những ngộ nhận phổ biến

| Ngộ nhận | Cách hiểu chính xác |
| --- | --- |
| «Thư viện cùng tên thì thay thế được cho nhau.» | Cần khớp kiến trúc, symbol, ABI và hành vi được yêu cầu. |
| «Loader tìm thấy thư viện nghĩa là liên kết chắc chắn thành công.» | Symbol hoặc phụ thuộc bắc cầu vẫn có thể thiếu; ABI có thể không tương thích. |
| «Undefined symbol luôn là do quên cài thư viện.» | Có thể do export, name mangling, visibility, sai phiên bản hoặc thiếu module. |
| «Duplicate symbol luôn được giải quyết bằng cách đổi thứ tự thư viện.» | Có thể che lỗi nhưng không bảo đảm chọn đúng định nghĩa; cần hiểu quy tắc symbol và thiết kế export. |
| «Ứng dụng khởi động được thì mọi plugin đều tương thích.» | Plugin có thể chỉ được nạp khi chức năng được gọi. |
| «Cùng API nghĩa là cùng ABI.» | API và ABI là hai lớp hợp đồng khác nhau. |
| «Cùng ABI nghĩa là hành vi chắc chắn giống nhau.» | Thư viện có thể thay đổi ngữ nghĩa dù symbol và layout vẫn khớp. |
| «Version cao hơn luôn tương thích với version thấp hơn.» | Hướng tương thích phụ thuộc chính sách và thay đổi cụ thể; số version không đủ chứng minh. |
| «Rollback chỉ cần thay lại file thư viện.» | Cần xét tiến trình đang nạp bản nào, dữ liệu/schema và các phụ thuộc liên quan. |

## 19. Tự kiểm tra

**Câu 1.** Hai object file cùng định nghĩa một symbol toàn cục. Linker báo multiple definition. Đây là thiếu symbol hay xung đột symbol?

**Câu 2.** Máy đích có thư viện đúng tên nhưng loader báo thiếu symbol version mà executable yêu cầu. Nguyên nhân cần kiểm tra là gì?

**Câu 3.** Ứng dụng khởi động bình thường nhưng plugin lỗi khi người dùng bật tính năng. Vì sao kiểm tra startup cơ bản không phát hiện?

**Câu 4.** Ứng dụng A dùng thư viện X, X lại cần thư viện Y. Máy đích có X nhưng không có Y. Đây là dạng thiếu phụ thuộc nào?

**Câu 5.** Một thư viện mới giữ nguyên tên hàm và ABI nhưng thay đổi cách xử lý lỗi. Ứng dụng có thể gặp vấn đề không? Vì sao?

**Câu 6.** Nhóm vận hành muốn cập nhật một shared library cho nhiều ứng dụng. Những điều kiện nào nên kiểm tra trước khi thay thế?

**Câu 7.** Một symbol chỉ được phân giải khi gọi hàm lần đầu. Cơ chế nào có thể giải thích thời điểm phát hiện lỗi?

### Gợi ý đáp án

1. **Xung đột symbol** do nhiều định nghĩa cạnh tranh.
2. Kiểm tra **phiên bản symbol/ABI**, thư viện thực tế được loader chọn và phiên bản giao diện mà executable yêu cầu.
3. Plugin có thể được **nạp động theo nhu cầu**, nên chưa được kiểm tra trong startup path.
4. **Thiếu phụ thuộc bắc cầu**: Y là phụ thuộc của X.
5. **Có.** Đây là không tương thích hành vi (semantic incompatibility), dù symbol và ABI vẫn khớp.
6. Kiểm tra hợp đồng ABI/API/hành vi, danh sách ứng dụng phụ thuộc, phụ thuộc bắc cầu, quy trình kiểm thử, kế hoạch restart/rollback và trạng thái tiến trình đang chạy.
7. **Lazy binding** có thể trì hoãn phân giải symbol đến lần gọi đầu.

## 20. Ghi nhớ

Khi một chương trình không thể liên kết hoặc nạp thành phần, hãy phân biệt ba câu hỏi:

1. **Có tìm thấy đúng thư viện không?** Nếu không, kiểm tra phụ thuộc trực tiếp, phụ thuộc bắc cầu và đường dẫn tìm kiếm.
2. **Có tìm thấy đúng symbol không?** Nếu không, kiểm tra định nghĩa, export, trùng lặp, name mangling và symbol version.
3. **Các thành phần có hiểu nhau đúng cách không?** Nếu không, kiểm tra kiến trúc, ABI, API và hành vi.

Một thư viện tồn tại trên máy chỉ là điều kiện ban đầu. Để chương trình hoạt động đúng, thư viện phải là bản phù hợp, được nạp từ nguồn tin cậy, cung cấp các symbol cần thiết và giữ hợp đồng tương thích với thành phần gọi nó.

Trong **runtime của chương trình và phần mềm nói chung**, xung đột symbol, thiếu thư viện và không tương thích phiên bản có thể bộc lộ ở nhiều thời điểm: build, nạp ban đầu, nạp plugin hoặc khi thực thi một đường mã cụ thể. Nắm được thời điểm và lớp hợp đồng bị vi phạm giúp chẩn đoán chính xác, triển khai an toàn và quản lý vòng đời phụ thuộc hiệu quả.
