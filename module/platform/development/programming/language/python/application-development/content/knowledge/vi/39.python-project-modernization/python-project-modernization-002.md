# Chọn phiên bản đích còn được hỗ trợ dựa trên yêu cầu vận hành và khả năng tương thích của thư viện

> **Trọng tâm bài học:** chọn nhánh Python bằng ma trận vòng đời, tương thích và yêu cầu vận hành của đúng tổ hợp môi trường. **Nguyên tắc cốt lõi:** lọc mọi điều kiện bắt buộc trước khi so sánh ưu tiên; một ô chưa biết không được coi là đạt và kết luận chọn đích không phải phê duyệt nâng cấp.

## Mục tiêu học tập

- Phân biệt nhánh đích, bản vá phát hành và phạm vi hỗ trợ sản phẩm trong một hồ sơ quyết định.
- Tính mốc cần còn hỗ trợ từ ngày kết thúc vận hành và khoảng dự phòng, rồi đối chiếu riêng yêu cầu bugfix.
- Phân loại bằng chứng về metadata, artifact, phụ thuộc gián tiếp và hồ sơ chấp nhận theo ba trạng thái Đ, K, ?.
- Lập ma trận loại hoặc giữ từng ứng viên theo nền tảng, kiến trúc và vai trò ứng dụng đã cho.
- Viết quyết định chọn đích có lý do, giới hạn và điều kiện mở lại mà không suy diễn thành kết quả triển khai thật.

Hiện đại hóa dự án Python bắt đầu bằng một quyết định có căn cứ: ứng dụng sẽ lấy nhánh Python nào làm đích, trên những nền tảng nào, trong khoảng thời gian nào? Chọn nhánh mới nhất có thể kéo theo thư viện chưa theo kịp; chọn nhánh đang quen dùng có thể khiến đội phải chuyển lần nữa trước khi sản phẩm kết thúc chu kỳ vận hành.

Bài này hướng dẫn lập và đọc **ma trận vòng đời, tương thích và yêu cầu vận hành** để chọn phiên bản đích cho ứng dụng có CLI, API, cơ sở dữ liệu, tác vụ nền và máy chủ ASGI hoặc WSGI. Kết quả là một quyết định thiết kế có giới hạn rõ ràng, không phải một thao tác nâng cấp.

**Phạm vi thực hành:** toàn bộ hồ sơ ứng dụng, thư viện và hạ tầng bên dưới là dữ liệu tĩnh giả lập do đội sở hữu trong tình huống học tập. Tên gói giả không đại diện cho sản phẩm thật. Bài không yêu cầu cài đặt, nâng cấp, chạy ứng dụng, thử kết nối hay thăm dò hệ thống nào. Chỉ đọc dữ kiện được cung cấp và suy luận trên giấy. Riêng thông tin vòng đời CPython được đối chiếu với tài liệu chính thức **tại ngày 17-12-2026**. Khi dùng bài ở thời điểm khác, bảng vòng đời này phải được coi là ảnh chụp có ngày, không phải trạng thái hiện hành vĩnh viễn.

## 1. Xác định đúng đối tượng cần chọn

### 1.1. Nhánh đích, bản vá và phạm vi hỗ trợ là ba quyết định khác nhau

Trong cách viết `3.14.x`, `3.14` là nhánh đích, còn `x` đại diện cho mức bản vá sẽ được chốt trong hồ sơ phát hành riêng. Không dùng ký hiệu này làm số phiên bản cụ thể của một artifact đã phát hành.

Có ba câu hỏi cần tách biệt:

| Câu hỏi | Ví dụ trong một hồ sơ quyết định | Ý nghĩa |
|---|---|---|
| Ứng dụng vận hành trên nhánh nào? | CPython 3.14 | Đích thiết kế và vận hành của đợt hiện đại hóa |
| Một bản phát hành dùng runtime nào chính xác? | Ghi bản vá, loại bản dựng và định danh artifact trong hồ sơ phát hành | Giúp nhận diện đúng vật liệu đã được phê duyệt; bài này không chọn bản vá |
| Sản phẩm hứa hỗ trợ những môi trường nào? | CLI nội bộ trên một nền tảng; dịch vụ trên hai kiến trúc đã liệt kê | Ranh giới cam kết với người sử dụng và đội vận hành |

Một thư viện phát hành rộng rãi có thể cần hỗ trợ nhiều nhánh Python. Một dịch vụ do một đội vận hành có thể chỉ có một nhánh đích. Vì vậy, không tự lấy dải hỗ trợ của thư viện làm chính sách triển khai của ứng dụng, cũng không biến runtime đang dùng ở máy phát triển thành cam kết hỗ trợ sản phẩm.

### 1.2. Đơn vị quyết định là một tổ hợp môi trường

Đích đủ rõ không chỉ là “Python mới”. Có thể biểu diễn nó bằng bộ dữ kiện:

```text
Triển khai: CPython
Nhánh: 3.14
Loại bản dựng: bản dựng chuẩn có GIL theo phạm vi tình huống
Hệ điều hành/nền: nền Linux nội bộ Nền-A
Kiến trúc: x86_64 và aarch64
Vai trò: CLI, API ASGI, worker nền
Khoảng vận hành: 01-01-2027 đến 31-12-2028
```

Đây là mô tả tĩnh, không phải cấu hình triển khai. Nếu đổi hệ điều hành, kiến trúc, implementation hoặc loại bản dựng, phải xem đó là thay đổi phạm vi. Kết luận cho một tổ hợp không tự chứng minh kết luận cho tổ hợp khác.

Cũng cần phân biệt máy chủ ASGI và WSGI theo kiến trúc ứng dụng: chỉ đánh giá thành phần mà sản phẩm thật sự dùng. Không cộng thêm một máy chủ WSGI vào ca ASGI chỉ để bảng có vẻ đầy đủ. Với một ứng dụng WSGI, thay đúng dòng máy chủ và bằng chứng liên quan, còn phương pháp chọn đích vẫn giữ nguyên.

## 2. Đổi yêu cầu vận hành thành điều kiện có thể đối chiếu

“Ổn định”, “dễ bảo trì” và “còn hỗ trợ lâu” chưa đủ để loại hoặc chọn ứng viên. Mỗi yêu cầu nên có phạm vi, mốc thời gian, nguồn dữ kiện và người chịu trách nhiệm quyết định.

| Nhóm yêu cầu | Câu hỏi cần trả lời trong hồ sơ | Khi thiếu dữ kiện |
|---|---|---|
| Vòng đời | Cần được upstream hỗ trợ đến tháng nào? Có cần giai đoạn bugfix thông thường không? | Chưa được kết luận đạt |
| Nền vận hành | Những OS, kiến trúc và loại runtime nào thuộc phạm vi? | Không suy rộng từ môi trường gần giống |
| Phụ thuộc | Những phiên bản thư viện nào thuộc phương án, kể cả phụ thuộc gián tiếp và extra đang dùng? | Ghi rõ ô chưa biết |
| Đóng gói | Có artifact phù hợp trong danh mục đã phê duyệt không? Có cho phép phương án tự biên dịch không? | Không tự thay đổi chính sách cung ứng |
| Tích hợp | Driver, framework, máy chủ, worker và công cụ quan sát có trong hồ sơ tương thích không? | Chưa được coi một tầng là đại diện toàn hệ thống |
| Phát hành | Công cụ khóa phụ thuộc, đóng gói, phân tích và kiểm thử có nằm trong phạm vi hỗ trợ không? | Phương án runtime chưa đủ điều kiện xét chọn |
| Nguồn lực | Đợt này có cho đổi API thư viện hay thay thành phần không? | Tách thành một phương án mới thay vì lén mở rộng phạm vi |

### 2.1. Điều kiện bắt buộc khác với tiêu chí ưu tiên

**Điều kiện bắt buộc** có quyền loại phương án. Ví dụ: cần artifact cho cả hai kiến trúc, nhưng một driver chỉ có artifact đã phê duyệt cho một kiến trúc. “Điểm hiệu năng tiềm năng cao” không bù được thiếu sót này.

**Tiêu chí ưu tiên** chỉ dùng để so sánh các ứng viên đã qua điều kiện bắt buộc. Chẳng hạn: thời gian hỗ trợ còn lại dài hơn, ít thay đổi phụ thuộc hơn, đội quen hơn với cách vận hành, hoặc ít ràng buộc riêng hơn.

**Điều kiện chưa biết** là phần thiếu bằng chứng. Nó không đồng nghĩa với thất bại kỹ thuật, nhưng cũng không phải đạt. Trong quyết định phát hành, chưa biết có thể khiến ứng viên chưa đủ điều kiện được chọn.

Nên dùng ba trạng thái nhất quán:

- **Đạt:** dữ kiện trong phạm vi đáp ứng điều kiện đã đặt ra.
- **Không đạt:** có dữ kiện cụ thể trái với điều kiện.
- **Chưa biết:** bằng chứng thiếu, cũ hoặc không bao phủ đúng tổ hợp.

Không chuyển “chưa biết” thành “đạt” chỉ vì chưa có báo lỗi.

### 2.2. Tính chân trời hỗ trợ trước khi nhìn vào tên phiên bản

Trong một chính sách đơn giản:

```text
Mốc cần còn hỗ trợ = ngày kết thúc vận hành dự kiến + khoảng dự phòng
```

Khoảng dự phòng dành cho sự chậm trễ và việc chuẩn bị quyết định tiếp theo. Nó không kéo dài vòng đời của CPython hoặc nhà cung cấp.

Nếu một đội cần vận hành đến 31-12-2028 và yêu cầu dự phòng sáu tháng, mốc đối chiếu là **30-06-2029**. Một nhánh kết thúc hỗ trợ vào tháng 10-2028 không đạt, dù còn được hỗ trợ ở ngày lập kế hoạch. Khi nguồn chỉ công bố tháng, giữ độ chính xác theo tháng; không tự bịa một ngày cuối cùng. Nếu mốc yêu cầu rơi sát tháng kết thúc hỗ trợ, coi đó là điểm cần làm rõ thay vì tận dụng cách làm tròn.

## 3. Đọc vòng đời CPython mà không đồng nhất các loại hỗ trợ

Theo [khóa trạng thái trong Python Developer’s Guide](https://devguide.python.org/versions/#status-key), nhánh **bugfix** tiếp nhận sửa lỗi thông thường và bảo mật; nhánh **security** chỉ còn sửa lỗi bảo mật theo nhu cầu, thông thường ở dạng mã nguồn; **end-of-life** nghĩa là upstream đã kết thúc hỗ trợ. Lịch có thể được điều chỉnh. “Còn hỗ trợ” vì thế chưa nói đủ khả năng tiếp nhận sửa lỗi của nhánh.

Bảng sau chỉ dùng các nhánh thuộc tập ứng viên của tình huống, không phải danh mục mọi phiên bản Python:

| Nhánh CPython | Trạng thái tại 17-12-2026 | Mốc kết thúc hỗ trợ được công bố | Căn cứ chính thức |
|---|---|---|---|
| 3.12 | Security | Khoảng 10-2028 | [PEP 693, lifespan](https://peps.python.org/pep-0693/) |
| 3.13 | Security | Khoảng 10-2029 | [PEP 719, lifespan](https://peps.python.org/pep-0719/) |
| 3.14 | Bugfix | Khoảng 10-2030 | [PEP 745, lifespan](https://peps.python.org/pep-0745/) |
| 3.15 | Bugfix | Khoảng 10-2031 | [PEP 790, lifespan](https://peps.python.org/pep-0790/) |

Trạng thái tại ngày chụp bảng được đối chiếu thêm ở [bảng Supported versions của CPython](https://devguide.python.org/versions/#supported-versions). Các mốc tương lai là lịch dự kiến, không phải bảo đảm rằng mọi thư viện hay nền tảng sẽ hỗ trợ đến cùng ngày.

Hai chi tiết ảnh hưởng trực tiếp đến ví dụ:

- [PEP 745](https://peps.python.org/pep-0745/#bugfix-releases) dự kiến bản bugfix định kỳ cuối của 3.14 vào tháng 10-2027, sau đó chuyển sang giai đoạn security.
- [PEP 790](https://peps.python.org/pep-0790/#bugfix-releases) dự kiến bản bugfix định kỳ cuối của 3.15 vào tháng 10-2028, sau đó chuyển sang giai đoạn security.

Điều này cho phép so sánh với một yêu cầu “cần bugfix đến giữa năm 2027”, thay vì nhìn mỗi ngày EOL.

### 3.1. Các vòng đời độc lập phải được xem cùng nhau

Một phương án ứng dụng có thể phụ thuộc đồng thời vào:

1. Vòng đời upstream CPython.
2. Chính sách runtime của nhà cung cấp nền vận hành.
3. Dải Python và vòng đời phiên bản framework, driver, worker.
4. Vòng đời hệ điều hành, thư viện native và artifact được cung ứng.
5. Thời hạn đội nội bộ chấp nhận duy trì tổ hợp đó.

Dùng mô hình “mắt xích kết thúc sớm nhất” để phát hiện giới hạn của **một tổ hợp thành phần cố định**. Tuy nhiên, không lấy ngày EOL của CPython làm ngày EOL giả định cho thư viện không có công bố. Cũng không coi cam kết tiếp tục cung ứng artifact của nhà cung cấp là bằng chứng rằng upstream CPython vẫn còn hỗ trợ.

Nếu chính sách cho phép đổi phiên bản thư viện trong tương lai, đó là một phần kế hoạch bảo trì phải được ghi riêng. Không mặc định “đến lúc ấy chắc sẽ có bản phù hợp”. Trong bài tập tĩnh, dữ kiện nào chưa được cung cấp vẫn là chưa biết.

## 4. Xây ma trận tương thích theo từng tầng bằng chứng

### 4.1. Metadata là cổng đầu tiên, không phải toàn bộ kết luận

Trường `Requires-Python` trong metadata khai báo dải Python của một bản phân phối; công cụ quản lý gói có thể dùng nó khi chọn phiên bản gói. Vì vậy, cần đọc metadata của **đúng phiên bản** đang xét. [Đặc tả Core metadata của PyPA](https://packaging.python.org/en/latest/specifications/core-metadata/#requires-python)

Ví dụ dữ liệu giả của một connector:

```text
Bản phân phối giả: LedgerCore 4.8
Requires-Python: >=3.12,<3.15
```

Dải này bao gồm nhánh 3.14 và loại nhánh 3.15. Nó không tự xác nhận một chức năng nghiệp vụ, hiệu năng hay một nền tảng cụ thể của ứng dụng. Ngược lại, thiếu giới hạn trên trong metadata cũng không phải bằng chứng cho mọi phiên bản tương lai.

Trong `pyproject.toml`, `requires-python` dùng để biểu đạt yêu cầu Python của dự án. Danh sách classifier về phiên bản Python phục vụ việc tìm kiếm và duyệt dự án, không thay thế điều kiện này. [Hướng dẫn `pyproject.toml` của PyPA](https://packaging.python.org/en/latest/guides/writing-pyproject-toml/#requires-python)

Trong bài này chỉ đọc các trường như dữ liệu. Không sửa metadata để ép một phiên bản vốn bị loại trở thành hợp lệ.

### 4.2. Khả năng có artifact khác với dải Python

Wheel có các tag biểu thị Python, ABI và nền tảng. ABI là giao diện nhị phân liên quan đến khả năng tương thích của mã biên dịch. Có wheel mang một phiên bản Python phù hợp chưa đủ nếu kiến trúc hoặc nền tảng không phù hợp. [Đặc tả platform compatibility tags của PyPA](https://packaging.python.org/en/latest/specifications/platform-compatibility-tags/)

Khi đọc một danh mục artifact đã được cung cấp, ghi riêng:

| Tầng xem xét | Dữ kiện cần có | Điều chưa thể suy ra từ riêng tầng đó |
|---|---|---|
| Khai báo của gói | Dải Python của bản phát hành đang xét | Chức năng nghiệp vụ đã đúng |
| Cam kết dự án thư viện | Tài liệu tương thích và phạm vi hỗ trợ của chính phiên bản đó | Có artifact trong kênh cung ứng nội bộ |
| Artifact | Python, ABI, OS, kiến trúc và loại bản dựng được bao phủ | Mọi tổ hợp phụ thuộc đã được chấp nhận |
| Tổ hợp phụ thuộc | Phiên bản trực tiếp, gián tiếp và extra khớp nhau | Mọi đường đi của sản phẩm đã được bao phủ |
| Hồ sơ chấp nhận của ứng dụng | Vai trò, tình huống và tổ hợp nằm trong báo cáo được cung cấp | Chất lượng của môi trường ngoài phạm vi báo cáo |

Nếu chính sách chỉ cho phép artifact đã phê duyệt, sự tồn tại của source distribution không tự giải quyết điều kiện cung ứng. Thiếu wheel cũng không chứng minh thư viện bất khả thi về kỹ thuật; nó có thể chỉ khiến phương án không đạt chính sách của đợt này. Giữ hai kết luận đó tách biệt.

### 4.3. Phụ thuộc gián tiếp và công cụ phát triển cũng có quyền chặn

Đồ thị tĩnh có thể đơn giản như sau:

```text
Ứng dụng Sổ Mây
├─ API → WebFrame Mây → máy chủ ASGI Cổng Mây
├─ CLI → CliView Mây
├─ Tác vụ nền → QueueTask Mây
└─ Truy cập dữ liệu → LedgerCore 4.8 → CodecDense 2.3

Chuỗi phát hành: BuildPack Mây, LockSpec Mây, bộ công cụ chất lượng Mây
```

Tất cả tên trên đều là tên giả trong bài. Chỉ nhìn dòng LedgerCore mà bỏ qua CodecDense có thể tạo kết luận sai. Tương tự, runtime được thư viện nghiệp vụ hỗ trợ nhưng không nằm trong hồ sơ tương thích của công cụ đóng gói cũng chưa tạo thành một phương án phát hành hoàn chỉnh.

Nhóm phụ thuộc nên được phân loại theo vai trò thay vì gom vào một ô “thư viện: đạt”. Extra không sử dụng không nên vô tình trở thành điều kiện chặn; extra thực sự nằm trong sản phẩm thì không được bỏ sót. Với ứng dụng nhiều vai trò, kết quả của CLI không đại diện cho API hoặc worker nền.

## 5. Quy trình ra quyết định bằng dữ liệu tĩnh

Sơ đồ dưới đây mô tả cách xét từng ứng viên trên hồ sơ, không phải luồng chạy ứng dụng:

```mermaid
flowchart TD
    A["Chốt thời hạn vận hành và dự phòng"] --> B["Xác định tổ hợp nền tảng và vai trò"]
    B --> C{"Vòng đời và giai đoạn bảo trì đạt?"}
    C -->|"Không đạt"| X["Loại ứng viên trong phương án hiện tại"]
    C -->|"Đạt"| D{"Phụ thuộc, artifact và hồ sơ chấp nhận?"}
    D -->|"Có ô K"| X
    D -->|"Còn ô ?"| Y["Ghi phần thiếu bằng chứng; chưa chọn"]
    D -->|"Mọi ô Đ"| E["So sánh ưu tiên giữa các ứng viên hợp lệ"]
    E --> F["Ghi ADR, giới hạn và điều kiện mở lại"]
```

Có thể tổ chức việc chọn đích thành sáu bước, chỉ dùng hồ sơ đã có trong phạm vi cho phép:

1. **Chốt câu hỏi và mốc thời gian.** Đang chọn runtime cho một dịch vụ, một CLI hay một thư viện? Thời hạn vận hành và dự phòng là bao lâu?
2. **Lập danh sách tổ hợp.** Ghi rõ implementation, nhánh, loại bản dựng, nền tảng và vai trò ứng dụng. Không gộp nhiều nền tảng vào một ô mơ hồ.
3. **Lọc theo vòng đời.** So sánh ngày cần được hỗ trợ và, nếu có, thời gian cần bugfix với nguồn chính thức có ngày đối chiếu.
4. **Lọc theo tương thích và cung ứng.** Đối chiếu phiên bản thư viện cố định, phụ thuộc gián tiếp, công cụ phát hành, artifact và bằng chứng chấp nhận trong hồ sơ.
5. **So sánh ứng viên còn lại.** Xét chi phí thay đổi, thời gian hỗ trợ dư và năng lực đội. Không dùng điểm ưu tiên để cứu một điều kiện bắt buộc không đạt.
6. **Ghi quyết định cùng giới hạn.** Nêu lý do chọn, lý do loại, ô chưa biết, điều kiện mở lại và phần việc ngoài phạm vi.

Có thể viết quy tắc chọn ở dạng logic, không cần mã thực thi:

```text
Một ứng viên đủ điều kiện xem xét khi:
  đạt vòng đời
  VÀ đạt chính sách giai đoạn bảo trì
  VÀ đạt nền tảng/cung ứng
  VÀ đạt toàn bộ nhóm phụ thuộc bắt buộc
  VÀ có đủ bằng chứng chấp nhận trong phạm vi bài toán.

Có ít nhất một ô Không đạt → không chọn trong phương án hiện tại.
Không có ô Không đạt nhưng còn ô Chưa biết → chưa đủ căn cứ chọn.
Mọi ô bắt buộc Đạt → mới so sánh các tiêu chí ưu tiên.
```

Đây là phương pháp ra quyết định của bài, không phải thuật toán cài đặt hoặc kiểm tra runtime.

## 6. Sản phẩm mẫu: chọn đích cho ứng dụng Sổ Mây

### 6.1. Đề bài và hồ sơ giả lập do đội sở hữu

Đội Sổ Mây chuẩn bị hiện đại hóa một ứng dụng nội bộ gồm CLI xuất báo cáo, API ASGI và worker tổng hợp dữ liệu. Ngày lập quyết định là **17-12-2026**. Tất cả hồ sơ SM bên dưới là tài liệu giả lập được cung cấp sẵn, không phải kết quả đã quan sát từ một hệ thống thật.

Yêu cầu bắt buộc trong hồ sơ **SM-OPS-01**:

- Tập ứng viên của đợt này là CPython 3.12, 3.13, 3.14 và 3.15, bản dựng chuẩn có GIL.
- Khoảng vận hành cần xét: 01-01-2027 đến 31-12-2028, cộng sáu tháng dự phòng. Nhánh upstream phải còn được hỗ trợ đến hết 30-06-2029.
- Nhánh đích phải còn giai đoạn bugfix thông thường ít nhất đến 30-06-2027. Sau mốc này, chính sách cho phép chuyển sang giai đoạn security nếu vẫn đáp ứng chân trời hỗ trợ.
- API và worker dùng Nền-A Linux trên cả `x86_64` lẫn `aarch64`; CLI dùng Nền-A `x86_64`. Không có Windows, macOS hoặc biến thể runtime khác trong phạm vi.
- Chỉ dùng artifact trong danh mục giả lập đã phê duyệt; đợt này không có phương án tự biên dịch.
- Giữ bộ phiên bản thư viện trong SM-DEP-02. Không thay driver hoặc đổi API thư viện để mở đường cho một ứng viên.

Hồ sơ **SM-PLAT-03** nêu Nền-A và kênh cung ứng có cam kết trong tình huống đến 31-12-2030 cho các tổ hợp đã liệt kê. Đây là dữ kiện giả của nhà cung cấp trong bài, không phải thông tin về một bản phân phối Linux ngoài đời.

### 6.2. Ma trận tương thích giả lập

Ký hiệu: **Đ** = đạt điều kiện của dòng theo hồ sơ; **K** = không đạt có căn cứ; **?** = chưa biết. Các ô Đ không tuyên bố đã chạy kiểm thử thật. Chúng là dữ kiện mô phỏng về hồ sơ đã được đội cung cấp để giải bài.

| Điều kiện trong bộ hồ sơ | 3.12 | 3.13 | 3.14 | 3.15 | Dữ kiện giả giải thích |
|---|---|---|---|---|---|
| WebFrame Mây 6.2 và máy chủ ASGI Cổng Mây 2.6 | Đ | Đ | Đ | Đ | SM-DEP-02 bao phủ cả bốn nhánh, hai kiến trúc dịch vụ |
| CliView Mây 3.0 | Đ | Đ | Đ | Đ | Bao phủ CLI Nền-A x86_64 |
| QueueTask Mây 5.1 | Đ | Đ | Đ | Đ | Bao phủ worker trên hai kiến trúc |
| LedgerCore 4.8, driver dữ liệu bắt buộc | Đ | Đ | Đ | K | SM-DEP-02 khai báo `>=3.12,<3.15`; tài liệu giả xác nhận không hỗ trợ 3.15 |
| CodecDense 2.3, phụ thuộc gián tiếp của driver | Đ | Đ | Đ | ? | Không có kết luận cho 3.15 trong hồ sơ |
| Artifact của toàn bộ phụ thuộc bắt buộc trên mọi tổ hợp cần dùng | Đ | Đ | Đ | K | SM-ART-04 thiếu artifact LedgerCore cho 3.15 ở cả hai kiến trúc |
| Nền-A và kênh cung ứng đến 31-12-2030 | Đ | Đ | Đ | Đ | Cam kết giả SM-PLAT-03; không thay thế vòng đời upstream |
| BuildPack Mây 3.6, LockSpec Mây 2.4, bộ chất lượng Mây 8.1 | Đ | Đ | Đ | Đ | SM-TOOLS-05 bao phủ bốn nhánh trên nền yêu cầu |
| Hồ sơ chấp nhận của ứng dụng theo vai trò | Đ | Đ | Đ | ? | SM-APP-06 bao phủ CLI, API và worker cho ba nhánh đầu; không có hồ sơ 3.15 |

Mỗi bản ghi SM-DEP-02, SM-ART-04, SM-TOOLS-05 và SM-APP-06 mang ngày 17-12-2026 trong tình huống. Mốc ngày chung giúp tránh trộn một bảng phụ thuộc cũ với danh mục artifact mới rồi coi chúng là cùng một tổ hợp.

### 6.3. Lọc vòng đời và diễn giải

Lấy mốc yêu cầu 30-06-2029 và đối chiếu bảng CPython ở mục 3:

| Ứng viên | Còn hỗ trợ đến 30-06-2029? | Còn bugfix đến 30-06-2027 theo lịch? | Kết luận vòng đời của ca này |
|---|---|---|---|
| 3.12 | Không, EOL dự kiến 10-2028 | Không, đã ở security | Loại |
| 3.13 | Có, EOL dự kiến 10-2029 | Không, đã ở security | Loại vì yêu cầu bugfix |
| 3.14 | Có, EOL dự kiến 10-2030 | Có, lịch bugfix đến khoảng 10-2027 | Qua bộ lọc |
| 3.15 | Có, EOL dự kiến 10-2031 | Có, lịch bugfix đến khoảng 10-2028 | Qua bộ lọc |

Đây là **suy luận từ lịch chính thức và chính sách giả lập**, không phải khuyến nghị mặc định rằng mọi ứng dụng đều phải dùng 3.14. Đặc biệt, 3.13 không bị loại vì đã EOL; nó bị loại vì chính sách của ca này yêu cầu một khoảng bugfix mà nhánh đó không còn đáp ứng.

### 6.4. Ghép với ma trận phụ thuộc để chọn đích

Sau bộ lọc vòng đời chỉ còn 3.14 và 3.15:

- **3.14:** các điều kiện tương thích, artifact, nền và hồ sơ chấp nhận đều Đ trong phạm vi giả lập. Thời gian bugfix và chân trời hỗ trợ cũng đạt. Đây là nhánh đích được chọn cho phương án hiện tại.
- **3.15:** có chân trời hỗ trợ dài hơn nhưng LedgerCore 4.8 không hỗ trợ; danh mục artifact bắt buộc cũng không đạt. Ngoài ra còn hai ô chưa biết. Vì không được đổi driver trong đợt này, 3.15 không đủ điều kiện được chọn.

Không cần chấm điểm để tạo một “người thắng” khác: trong bộ dữ kiện này, 3.14 là ứng viên duy nhất vượt mọi điều kiện bắt buộc. Bản vá cụ thể, định danh artifact của ứng dụng và phê duyệt phát hành vẫn chưa nằm trong kết quả của bài.

Nếu muốn xem xét thay driver hoặc thay thư viện gián tiếp để chọn 3.15, phải lập **phương án khác với phạm vi thay đổi được chấp thuận**. Không đổi một ô K thành Đ bằng cách giả định một phiên bản thư viện chưa có trong đề.

Ba điểm thiết kế của sản phẩm mẫu:

1. **Tách hai bộ lọc:** vòng đời loại 3.12 và 3.13 trước khi xét ưu tiên, còn ma trận phụ thuộc loại 3.15. Nhờ vậy, người đọc truy nguyên được điều kiện nào chặn từng nhánh thay vì chỉ thấy điểm tổng.
2. **Giữ từng tổ hợp bắt buộc:** bằng chứng phải bao phủ cả hai kiến trúc dịch vụ và ba vai trò. Không lấy thành công của CLI trên một kiến trúc để lấp ô của API hoặc worker trên kiến trúc khác.
3. **Tách chọn đích khỏi phát hành:** đầu ra hoàn chỉnh là SM-ADR-07 ở mục 7, kèm ma trận và lý do loại ở mục 6. Hồ sơ này không chọn bản vá hay chứng nhận rằng đã nâng cấp ứng dụng thật.

**Nhánh biên của ca mẫu:** nếu hồ sơ artifact của 3.14 thiếu bằng chứng cho `aarch64`, ô đó chuyển thành ?. Khi đó chưa đủ căn cứ chọn 3.14 cho toàn phạm vi, dù `x86_64` đạt; không tự cắt kiến trúc hoặc cho phép biên dịch để cứu phương án. Giữ quyết định ở trạng thái chưa đủ căn cứ và ghi đúng ô thiếu trong ADR.

## 7. Ghi quyết định sao cho người sau có thể hiểu và mở lại

Một bản quyết định ngắn nên lưu đủ lý do thay vì chỉ giữ dòng “Python 3.14”. Mẫu dưới đây là kết quả trên giấy cho tình huống, không phải yêu cầu triển khai:

```text
Quyết định: SM-ADR-07
Ngày dữ kiện: 17-12-2026
Trạng thái: Chọn đích thiết kế trong tình huống; chưa phê duyệt phát hành

Phạm vi:
  CPython 3.14, bản dựng chuẩn có GIL.
  API ASGI và worker: Nền-A x86_64, aarch64.
  CLI: Nền-A x86_64.
  Bộ phiên bản thư viện: SM-DEP-02, không thay driver trong đợt này.

Mốc yêu cầu:
  Vận hành đến 31-12-2028; dự phòng đến 30-06-2029.
  Cần bugfix thông thường đến 30-06-2027.

Lý do chọn:
  3.14 đáp ứng các mốc theo lịch CPython đã đối chiếu.
  Các ô bắt buộc của 3.14 trong hồ sơ tĩnh đều Đ.

Lý do chưa chọn phương án khác:
  3.12 thiếu chân trời hỗ trợ và không còn bugfix.
  3.13 không còn bugfix, dù còn security qua mốc dự phòng.
  3.15 bị chặn bởi LedgerCore 4.8 và artifact; còn ô chưa biết.

Giới hạn:
  Không chọn bản vá cụ thể; không chứng nhận môi trường thật.
  Không bao phủ OS, kiến trúc hoặc loại runtime ngoài phạm vi.
  Không mặc định mọi phụ thuộc có vòng đời bằng CPython.

Chủ trì giả lập:
  Đội nền tảng giữ bảng vòng đời và tổ hợp runtime.
  Đội ứng dụng giữ đồ thị phụ thuộc và hồ sơ theo vai trò.

Mở lại quyết định khi:
  Lịch hỗ trợ thay đổi, thời hạn vận hành kéo dài,
  phiên bản phụ thuộc hoặc phạm vi nền tảng thay đổi,
  hay phương án thay driver được chấp thuận.
  Mốc rà soát trên hồ sơ giả lập: 01-06-2027.
```

Mốc rà soát không phải lời hứa thực hiện một tác vụ tự động. Nó minh họa cách đặt trách nhiệm và thời hạn trong tài liệu thiết kế. Việc gắn tên người phụ trách và lịch thật thuộc quy trình dự án ngoài bài.

Với một sản phẩm có nhiều nhánh được hỗ trợ, nên lưu ma trận cam kết riêng cho từng nhánh. Không chỉ thêm classifier rồi coi như đã mở rộng cam kết. Với dịch vụ chỉ có một đích, vẫn cần tách nhánh thiết kế khỏi định danh runtime chính xác của mỗi lần phát hành.

## Bài thực hành

Chỉ thay các dữ kiện được nêu trong từng câu. Các biến thể độc lập với nhau và độc lập với quyết định chính. Không cộng dồn chúng, không cần thực thi bất kỳ lệnh nào.

### Đề bài

Với mỗi bài, nộp một kết luận ngắn gồm tập ứng viên đủ điều kiện hoặc trạng thái Đ/K/?, các ô làm căn cứ và lý do. Khi đề đổi mốc vận hành, ghi cả mốc sau dự phòng; không cần tạo mã hay chạy công cụ.

1. Trong một hồ sơ mới, metadata của gói không có giới hạn trên Python, nhưng không có tài liệu tương thích hay hồ sơ chấp nhận cho nhánh vừa xuất hiện. Nên điền Đ, K hay ? vào ô bằng chứng của nhánh đó?
2. Đội bỏ yêu cầu phải còn bugfix đến 30-06-2027, giữ mọi điều kiện khác. Những nhánh nào vượt toàn bộ điều kiện bắt buộc? Có thể khẳng định chỉ một nhánh là khả thi không?
3. Khôi phục đề gốc. Trong SM-ART-04, ô artifact 3.14 cho `aarch64` đổi từ Đ thành ?. Các dữ kiện còn lại giữ nguyên. Có đủ căn cứ chọn 3.14 cho toàn phạm vi không?
4. Khôi phục đề gốc. Toàn bộ điều kiện của 3.15 trong ma trận tương thích đổi thành Đ nhờ một bộ hồ sơ giả lập thay thế đã được chấp thuận; giới hạn giữ driver được bỏ rõ ràng. Chỉ riêng lịch CPython có buộc phải chọn 3.15 không?
5. Khôi phục đề gốc. Ngày kết thúc vận hành đổi thành 31-12-2030 và vẫn cần dự phòng sáu tháng. Cam kết Nền-A vẫn chỉ đến 31-12-2030. Có còn ứng viên đủ điều kiện trong toàn bộ phương án không?

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. **?.** Có thể ghi riêng rằng metadata chưa loại nhánh đó, nhưng tầng bằng chứng tương thích của ứng dụng vẫn thiếu. Không có bằng chứng không đủ để tuyên bố K về mặt kỹ thuật, và cũng không đủ để ghi Đ.
2. **3.13 và 3.14 cùng đủ điều kiện** theo dữ kiện đã sửa. 3.12 vẫn EOL trước 30-06-2029; 3.15 vẫn bị chặn bởi driver và artifact. Không thể khẳng định chỉ một nhánh khả thi. Muốn chọn giữa 3.13 và 3.14 phải xem tiêu chí ưu tiên, chẳng hạn khoảng hỗ trợ dư và chi phí thay đổi được cung cấp thêm. Không tự bịa một mức chi phí để hợp thức hóa lựa chọn.
3. **Chưa đủ.** 3.14 thiếu bằng chứng cho một tổ hợp bắt buộc. Dữ kiện `x86_64` không lấp được ô `aarch64`. Các nhánh khác vẫn bị loại bởi dữ kiện gốc. Kết quả đúng là chưa có đích được chứng minh đủ điều kiện cho toàn phạm vi, không phải tự thu hẹp phạm vi hoặc tự thêm phương án biên dịch.
4. **Không bắt buộc.** Lúc này cả 3.14 và 3.15 đều qua điều kiện bắt buộc. 3.15 có chân trời hỗ trợ upstream dài hơn theo bảng; đó là lợi thế để cân nhắc, không chứng minh mọi chi phí và rủi ro khác đều thấp hơn. Quyết định cần tiêu chí ưu tiên và bằng chứng tương ứng.
5. **Không còn ứng viên đủ điều kiện toàn phương án.** Mốc mới là 30-06-2031. 3.14 không đạt chân trời upstream; 3.15 có mốc upstream qua thời điểm này nhưng vẫn bị chặn bởi phụ thuộc gốc. Hơn nữa, cam kết Nền-A kết thúc trước mốc dự phòng mới. Không được kéo dài một cam kết chỉ bằng cách chọn nhánh Python mới hơn.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao chỉ ghi “CPython 3.14” vẫn chưa mô tả đủ một tổ hợp vận hành?
2. Một nhánh đang ở giai đoạn security khác nhánh end-of-life ở điểm nào? Yêu cầu “còn hỗ trợ” đã đủ để kết luận còn sửa lỗi thông thường chưa?
3. Metadata `Requires-Python` hợp lệ và artifact phù hợp trả lời hai câu hỏi khác nhau như thế nào?
4. Vì sao một phụ thuộc gián tiếp hoặc công cụ khóa phụ thuộc có thể chặn phương án dù framework chính đã hỗ trợ nhánh đích?
5. Có được dùng tổng điểm ưu tiên để bù một điều kiện bắt buộc không đạt không? Vì sao?
6. Vì sao ADR chọn đích cần ngày dữ kiện, giới hạn và điều kiện mở lại, dù chưa phải hồ sơ phát hành?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Còn thiếu loại bản dựng, nền tảng, kiến trúc, vai trò và khoảng vận hành. Các yếu tố này quyết định bằng chứng nào áp dụng được; cùng nhánh Python không bảo đảm hai tổ hợp có cùng kết quả.
2. Security vẫn nhận sửa lỗi bảo mật theo chính sách upstream, còn end-of-life đã hết hỗ trợ upstream. “Còn hỗ trợ” chưa xác nhận còn bugfix thông thường; phải đọc giai đoạn bảo trì và mốc chuyển giai đoạn riêng.
3. Metadata cho biết dải Python mà bản phân phối khai báo tương thích. Artifact phải khớp thêm Python, ABI, nền tảng và chính sách cung ứng; không tầng nào tự chứng minh nghiệp vụ của toàn ứng dụng đã được chấp nhận.
4. Chúng thuộc chuỗi phụ thuộc hoặc phát hành bắt buộc của tổ hợp. Framework chỉ bao phủ một tầng; thiếu tương thích ở tầng còn lại khiến phương án tổng thể không đạt hoặc chưa đủ bằng chứng.
5. Không. Điều kiện bắt buộc là cổng loại; chỉ so sánh điểm ưu tiên giữa các ứng viên đã vượt mọi cổng để không đánh đổi ngầm một ràng buộc vận hành.
6. Ngày dữ kiện xác định ảnh chụp dùng để suy luận, giới hạn chặn việc áp dụng sang môi trường khác, còn điều kiện mở lại cho biết khi nào kết luận cần xét lại. Chúng giúp người sau bảo trì quyết định mà không nhầm đó là chứng nhận đã triển khai.

</details>

## Lỗi thường gặp và cách sửa

| Lối tắt dễ sai | Vì sao sai trong bài toán chọn đích | Cách ghi đúng hơn |
|---|---|---|
| “Bản mới nhất luôn tốt nhất” | Có thể bị chặn bởi một phụ thuộc bắt buộc | Chọn trong tập tổ hợp đã qua điều kiện; trong ca gốc giữ 3.14, không chọn 3.15 khi LedgerCore vẫn K |
| “Security nghĩa là được sửa mọi lỗi” | Nhầm giai đoạn bảo trì | Ghi rõ loại hỗ trợ cần ở từng mốc; đối chiếu riêng bugfix đến 30-06-2027 và hỗ trợ đến 30-06-2029 |
| “Một thư viện hỗ trợ là cả ứng dụng hỗ trợ” | Bỏ quên tầng gián tiếp, công cụ và vai trò | Lập ma trận theo nhóm và tổ hợp; thêm đúng CodecDense 2.3 và bộ công cụ SM-TOOLS-05 vào hồ sơ |
| “Có wheel là nghiệp vụ đúng” | Lẫn khả năng cung ứng với hồ sơ chấp nhận | Tách ô artifact khỏi ô bằng chứng ứng dụng; một ô lấy từ SM-ART-04, ô kia từ SM-APP-06 |
| “CLI đạt thì API và worker cũng đạt” | Mỗi vai trò dùng những đường đi khác nhau | Giữ phạm vi từng báo cáo giả lập; ghi riêng CLI x86_64 và API/worker trên cả hai kiến trúc |
| “Chưa thấy lỗi nên điền Đ” | Biến thiếu dữ kiện thành kết luận tích cực | Điền ? và nêu phần thiếu; chẳng hạn chưa có hồ sơ chấp nhận ứng dụng cho 3.15 |
| “Điểm tổng cao bù được một ô K” | Vi phạm điều kiện bắt buộc | Lọc trước, so sánh ưu tiên sau; ô K của driver loại 3.15 dù thời gian hỗ trợ dư dài hơn |
| “Quyết định năm trước vẫn đủ” | Vòng đời và phạm vi có thể đã đổi | Lưu ngày dữ kiện và điều kiện mở lại; khi thời hạn vận hành kéo dài, tính lại mốc dự phòng rồi đối chiếu từng vòng đời |

## Checklist nghiệm thu hồ sơ chọn đích

- [ ] Ghi ngày dữ kiện và giữ bảng vòng đời 17-12-2026 như một ảnh chụp có ngày, không gọi đó là trạng thái vĩnh viễn.
- [ ] Liệt kê implementation, nhánh, loại bản dựng, nền tảng, kiến trúc và vai trò thuộc phạm vi quyết định.
- [ ] Tính đúng mốc vận hành cộng dự phòng; trong ca gốc kết quả là 30-06-2029.
- [ ] Đối chiếu riêng mốc cần bugfix 30-06-2027 và mốc kết thúc hỗ trợ upstream, không đánh đồng security với bugfix.
- [ ] Ghi đủ phiên bản phụ thuộc trực tiếp, gián tiếp, extra đang dùng và công cụ phát hành thuộc hồ sơ.
- [ ] Tách bằng chứng metadata, artifact và chấp nhận ứng dụng; mỗi ô có nguồn và đúng phạm vi kiến trúc/vai trò.
- [ ] Mọi điều kiện bắt buộc của ứng viên được chọn đều Đ; ô K hoặc ? còn lại được ghi cùng lý do loại hoặc tạm chưa chọn.
- [ ] Chỉ so sánh tiêu chí ưu tiên sau bộ lọc bắt buộc; không thêm thư viện hoặc phương án biên dịch ngoài quyền của ca gốc.
- [ ] Xử lý được nhánh biên thiếu artifact `aarch64` mà không suy rộng từ `x86_64` hoặc tự thu hẹp cam kết.
- [ ] ADR có lý do chọn, lý do loại, chủ trì giả lập, giới hạn và điều kiện mở lại; ghi rõ chưa chọn bản vá và chưa phê duyệt phát hành thật.

## Tổng kết

Kết quả tốt của việc chọn phiên bản đích gồm bốn phần: **nhánh và tổ hợp rõ ràng, chân trời hỗ trợ có ngày đối chiếu, ma trận tương thích có nguồn, lý do chọn và loại có thể truy nguyên**. Trong tình huống Sổ Mây, kết luận là CPython 3.14 cho phạm vi đã nêu. Kết luận này chỉ đúng với bộ ràng buộc và ảnh chụp dữ kiện của bài, không cho phép suy ra rằng một dự án thật đã sẵn sàng cài đặt, nâng cấp hoặc phát hành.

## Tài liệu tham khảo

Các nguồn sau được đối chiếu ngày **17-12-2026**; nên đối chiếu lại khi ngày ra quyết định thay đổi:

- [Python Developer’s Guide: Status of Python versions](https://devguide.python.org/versions/). Tra bảng trạng thái các nhánh và định nghĩa bugfix, security, end-of-life.
- [PEP 693: lịch Python 3.12](https://peps.python.org/pep-0693/), [PEP 719: lịch Python 3.13](https://peps.python.org/pep-0719/). Tra mục Lifespan và các giai đoạn phát hành để giải thích vì sao hai ứng viên này bị loại trong ca gốc.
- [PEP 745: lịch Python 3.14](https://peps.python.org/pep-0745/), [PEP 790: lịch Python 3.15](https://peps.python.org/pep-0790/). Tra lịch bugfix và chân trời hỗ trợ của hai ứng viên vượt bộ lọc vòng đời.
- [PyPA: Requires-Python trong Core metadata](https://packaging.python.org/en/latest/specifications/core-metadata/#requires-python). Tra ý nghĩa và định dạng khai báo dải Python của một bản phân phối.
- [PyPA: viết `pyproject.toml`](https://packaging.python.org/en/latest/guides/writing-pyproject-toml/). Phân biệt yêu cầu `requires-python` với classifier dùng để tìm kiếm và duyệt dự án.
- [PyPA: platform compatibility tags](https://packaging.python.org/en/latest/specifications/platform-compatibility-tags/). Tra ba thành phần Python, ABI và nền tảng của tag khi đọc hồ sơ artifact.
