# Thiết kế quy trình cài đặt, nâng cấp và gỡ bỏ

> **Trọng tâm bài học:** Thiết kế các bước cài đặt, nâng cấp và gỡ bỏ bằng trạng thái cùng bằng chứng đầu ra, thay vì chỉ dựa vào kết quả của công cụ quản lý gói. **Nguyên tắc cốt lõi:** Chỉ tác động đúng tài nguyên đã xác minh quyền quản lý, giữ dữ liệu người dùng tách khỏi runtime và dừng an toàn khi chưa chứng minh được tính nhất quán.

## Mục tiêu học tập

- Phân loại runtime, hồ sơ điều khiển và dữ liệu người dùng theo chủ thể quản lý và chính sách giữ lại.
- Xác định các bằng chứng để công bố một bản cài ở trạng thái `READY`.
- Đối chiếu hợp đồng tương thích runtime, CLI, cấu hình và schema trước khi chấp nhận nâng cấp.
- Lập quyết định phục hồi theo thời điểm cam kết và dữ liệu phát sinh sau nâng cấp.
- Thiết kế biên nhận gỡ bỏ chứng minh đúng phạm vi và các vùng dữ liệu được giữ.

Một ứng dụng Python chỉ thực sự được phân phối tốt khi người dùng có thể bắt đầu dùng nó, chuyển sang bản mới và ngừng dùng nó mà vẫn hiểu dữ liệu của mình đang ở đâu. Việc đưa mã chương trình vào môi trường Python chỉ giải quyết một phần của vòng đời đó.

Bài này thiết kế vòng đời cho **Bàn Giấy**, một CLI văn phòng giả định dùng để tổng hợp CSV và xuất báo cáo. Trọng tâm là môi trường ứng dụng, phụ thuộc, dữ liệu bền vững, hồ sơ thao tác và phương án khôi phục. Các nguyên tắc này cũng hữu ích khi ứng dụng Python phát triển thêm API hoặc tác vụ nền, nhưng bài không triển khai dịch vụ web hay máy chủ.

**Phạm vi thực hành:** toàn bộ ví dụ là sơ đồ, bảng trạng thái và hồ sơ kết quả dự kiến. Không cài gói, dựng bản phát hành, chạy CLI, thực hiện migration hay gỡ chương trình trên máy thật. Những khối JSON, INI và văn bản dưới đây là dữ liệu để đọc, không phải chỉ dẫn thực thi.

## Bối cảnh và phạm vi bản thiết kế

Sau khi học, người học cần giải thích được:

- Cài đặt tác động đến những tài nguyên nào và công cụ nào sở hữu chúng.
- Điều kiện để một bản cài được xem là sẵn sàng, thay vì chỉ có tên trong danh sách gói.
- Vì sao nâng cấp mã và nâng cấp dữ liệu phải có hai hợp đồng tương thích riêng.
- Cách dừng an toàn khi thao tác bị gián đoạn hoặc thiếu bằng chứng sở hữu.
- Khi gỡ ứng dụng, tài nguyên nào không còn hoạt động và dữ liệu nào vẫn được giữ.

Sản phẩm cuối của bài là một **đặc tả vòng đời có thể kiểm tra trên giấy**. Đây không phải đặc tả định dạng mới của Python Packaging và không thay thế hướng dẫn của công cụ quản lý gói.

## 1. Xác định đúng đơn vị cài đặt và chủ thể quản lý

### Ba tên có thể khác nhau

Với Bàn Giấy, ta quy ước:

| Khái niệm | Giá trị minh họa | Vai trò |
|---|---|---|
| Distribution package | `ban-giay` | Tên sản phẩm mà công cụ quản lý gói nhận diện |
| Import package | `ban_giay` | Không gian tên mã Python |
| Tên CLI | `bangia` | Tên người dùng nhìn thấy khi thao tác |

Không suy quyền gỡ bỏ từ một tên thư mục giống tên CLI. Một tên lệnh cũng có thể đang trỏ tới bản cài khác của cùng sản phẩm.

Với entry point kiểu `console_scripts`, công cụ cài đặt có hỗ trợ cơ chế này tạo wrapper gọi hàm của ứng dụng. Việc tạo wrapper không tự bảo đảm thư mục chứa nó đã nằm trong `PATH`. [Đặc tả entry points của PyPA](https://packaging.python.org/en/latest/specifications/entry-points/#use-for-scripts) mô tả ranh giới trách nhiệm này.

Ví dụ metadata **giả định đã có trong bản phát hành**, không phải yêu cầu tạo tệp:

```ini
[console_scripts]
bangia = ban_giay.cli:main
```

Bản thiết kế phải kiểm tra đồng thời tên distribution, phiên bản, môi trường đích và đích đến của wrapper. Chỉ thấy tên lệnh là chưa đủ để kết luận đang dùng đúng bản.

### Một chủ thể điều phối, một phạm vi rõ ràng

Bàn Giấy được thiết kế cho một người dùng trên máy văn phòng, với môi trường Python riêng cho ứng dụng. Không dùng môi trường dự án khác và không sửa Python do hệ điều hành quản lý. Nếu phát hiện môi trường được đánh dấu `EXTERNALLY-MANAGED`, quy trình dừng và hướng về môi trường tách biệt hoặc công cụ quản lý phù hợp, không coi việc vượt qua dấu bảo vệ là bước cài đặt mặc định. [Đặc tả môi trường được quản lý bên ngoài](https://packaging.python.org/en/latest/specifications/externally-managed-environments/) giải thích mục đích của dấu này.

Trong ví dụ có hai vai trò:

1. **Công cụ quản lý gói** theo dõi và quản lý các tệp đã cài của distribution.
2. **Bộ điều phối vòng đời của sản phẩm** quản lý ý định của người dùng, bản đang hoạt động, khả năng tương thích dữ liệu và hồ sơ phục hồi.

Vai trò thứ hai là thành phần của kiến trúc minh họa. Không được mặc định rằng pip, wheel hay một trường metadata bất kỳ tự cung cấp toàn bộ cơ chế này. Nếu sản phẩm chỉ cung cấp gói Python mà không có bộ điều phối, tài liệu cần công bố những bước quản trị tương đương và các giới hạn, thay vì hứa chuyển phiên bản nguyên khối.

## 2. Tách phần có thể thay thế khỏi dữ liệu cần bảo vệ

Thiết kế thư mục trước khi thiết kế nút “Gỡ bỏ”. Các nhãn sau là vùng tài nguyên logic, không phải đường dẫn để người học thao tác:

```text
RUNTIME    Mã, phụ thuộc và metadata của từng môi trường ứng dụng
CONTROL    Hồ sơ vòng đời và tham chiếu thế hệ đang hoạt động
CONFIG     Tùy chọn người dùng, ví dụ ngôn ngữ và mẫu mặc định
DATA       Danh mục mẫu và lịch sử xuất báo cáo
EXPORTS    Báo cáo người dùng đã lưu tại vị trí họ chọn
BACKUPS    Bản sao nhất quán phục vụ khôi phục
CACHE      Kết quả tính lại được, không phải bản duy nhất của dữ liệu
```

| Vùng | Chủ thể chịu trách nhiệm | Cài mới | Nâng cấp | Gỡ mặc định trong bài |
|---|---|---|---|---|
| `RUNTIME` | Công cụ quản lý ứng dụng/gói | Tạo bản riêng sau khi đủ điều kiện | Chuẩn bị bản mới tách biệt | Đưa bản cài thuộc phạm vi xác nhận về trạng thái không còn cài |
| `CONTROL` | Bộ điều phối | Ghi nhận ý định và kết quả | Ghi thế hệ, tiến độ, mốc cam kết | Giữ biên nhận tối thiểu ngoài runtime |
| `CONFIG` | Người dùng, ứng dụng diễn giải | Không ghi đè cấu hình có sẵn | Giữ tùy chỉnh; chuyển đổi có hợp đồng | Giữ nguyên |
| `DATA` | Người dùng | Khởi tạo sau khi đủ điều kiện sử dụng | Chuyển đổi trên bản sao có kiểm chứng | Giữ nguyên |
| `EXPORTS` | Người dùng | Không thay đổi | Không thay đổi | Giữ nguyên |
| `BACKUPS` | Người dùng theo chính sách lưu giữ | Không coi là rác cài đặt | Giữ mốc phục hồi liên quan | Giữ nguyên |
| `CACHE` | Ứng dụng, trong phạm vi riêng | Có thể chưa tồn tại | Không dùng làm nguồn dữ liệu chuẩn | Bài này cũng giữ, không có bước dọn tự động |

Một tệp do ứng dụng tạo ra chưa chắc là tệp có thể bỏ. Báo cáo xuất ra là tài sản người dùng dù ứng dụng tạo nội dung của nó. Một tệp tên `cache` chứa bản sao duy nhất của dữ liệu thực tế đã bị phân loại sai, không được xử lý theo nhãn.

Tài liệu Python 3.12 coi môi trường `venv` là thứ có thể tái tạo và không nên xem là di chuyển/sao chép được tùy ý. Vì vậy, không dùng việc đổi tên cả thư mục môi trường làm giả định nền cho quy trình nâng cấp. Mỗi vùng runtime trong mô hình được chuẩn bị tại vị trí ổn định của nó. [Tài liệu `venv` của Python 3.12](https://docs.python.org/3.12/library/venv.html) là căn cứ cho giới hạn này.

Các đường dẫn vật lý cần tuân theo nền tảng và phạm vi người dùng đã chọn. Đặc tả phải ghi đường dẫn đã giải quyết thực tế trong bản xem trước, xử lý khoảng trắng và tên Unicode, đồng thời không đi theo một liên kết ra khỏi vùng được xác nhận. Không đưa dữ liệu người dùng vào thư mục mã để tiện đóng gói.

## 3. Ghi đủ hồ sơ nhưng không nhầm hồ sơ với quyền sở hữu

### Metadata cài đặt tiêu chuẩn

Thư mục `.dist-info` chứa metadata của dự án đã cài. `METADATA` mô tả dự án; `INSTALLER`, nếu có, ghi tên công cụ cài; `RECORD`, nếu có, liệt kê tệp đã cài dưới dạng CSV với đường dẫn, hash và kích thước. Nếu thiếu `RECORD`, công cụ dựa vào `.dist-info` không được tự nâng cấp hoặc gỡ gói; công cụ có cơ sở dữ liệu sở hữu riêng là trường hợp khác. [Đặc tả ghi nhận dự án đã cài của PyPA](https://packaging.python.org/en/latest/specifications/recording-installed-packages/) quy định các điểm này.

Vì thế, thiết kế Bàn Giấy đặt một cổng kiểm tra: khi thiếu bằng chứng quản lý phù hợp, kết quả phải là “cần xác minh chủ thể quản lý”, không phải “đoán các tệp có tên gần giống”. Việc tự dựng lại danh sách tệp từ tên sản phẩm không tạo ra bằng chứng sở hữu đáng tin cậy.

### Hồ sơ riêng của sản phẩm

Bộ điều phối cần thêm thông tin ngoài metadata gói. Hồ sơ dưới đây **không phải** tệp `RECORD` của Python Packaging:

```json
{
  "record_format": 1,
  "application_id": "ban-giay",
  "installation_id": "bg-office-user-a",
  "scope": "current-user",
  "manager_id": "office-lifecycle-manager",
  "state": "READY",
  "revision": 7,
  "active_generation": "g-0142",
  "generations": {
    "g-0142": {
      "application_version": "1.4.2",
      "runtime_slot": "runtime-0142",
      "data_generation": "data-001",
      "data_schema": 1
    }
  },
  "retained_data": [],
  "last_operation": "op-install-001"
}
```

Trong mô hình này, **thế hệ** là cặp runtime và dữ liệu nhất quán được chọn để phục vụ người dùng. `revision` là số lần cập nhật hồ sơ điều khiển, không phải phiên bản ứng dụng. `data_schema` là phiên bản cấu trúc dữ liệu, cũng không phải phiên bản ứng dụng.

Một hồ sơ thao tác bổ sung cần có:

- Mã thao tác, loại yêu cầu, đích phiên bản và mã bản cài bị tác động.
- Trạng thái trước, giai đoạn hiện tại, kết quả kiểm tra và nguyên nhân dừng.
- Tham chiếu nguồn bản phát hành đã được chấp nhận, danh tính môi trường và bộ phụ thuộc đã chọn.
- Tham chiếu bản sao dữ liệu, kết quả đối chiếu và điểm cam kết nếu có.
- Các tài nguyên được giữ lại và việc nào cần người dùng quyết định tiếp.

Không ghi khóa truy cập, nội dung báo cáo hoặc toàn bộ cấu hình nhạy cảm vào nhật ký. Khi cần hỗ trợ, dùng mã thao tác và thông tin đã giảm thiểu. Hash giúp đối chiếu nội dung với giá trị tin cậy đã có; một hash đi kèm chính tệp từ nguồn chưa xác minh không tự chứng minh nguồn phát hành là đáng tin.

## 4. Đặt hợp đồng tương thích trước khi chọn bản mới

Bàn Giấy dùng các dữ kiện **giả định của bài** sau:

| Bản ứng dụng | Python được sản phẩm hỗ trợ | Schema đọc được | Schema ghi | Vai trò |
|---|---|---|---|---|
| `1.4.2` | Dòng Python 3.12 | `1` | `1` | Bản đang dùng |
| `1.5.0rc1` | Dòng Python 3.12 | `1`, `2` | `2` | Bản thử, không tự chọn cho người dùng thường |
| `1.5.0` | Dòng Python 3.12 | `1`, `2` | `2` | Đích nâng cấp đã được người dùng chấp nhận |

Giới hạn Python của ví dụ có thể được biểu đạt bằng `Requires-Python: >=3.12,<3.13`. Trường `Requires-Python` khai báo phiên bản Python tương thích để công cụ cài đặt cân nhắc; nó không nói gì về schema dữ liệu của Bàn Giấy. [Đặc tả core metadata](https://packaging.python.org/en/latest/specifications/core-metadata/#requires-python) mô tả trường này. Dòng Python 3.12 trong bảng là chính sách giả định của sản phẩm, không phải khuyến nghị rằng mọi ứng dụng chỉ nên hỗ trợ dòng đó.

Không so sánh phiên bản bằng thứ tự chữ cái: `1.10.0` mới hơn `1.9.0`, và `1.5.0rc1` đứng trước `1.5.0`. Dùng quy tắc phiên bản Python chuẩn khi thiết kế bộ chọn phiên bản. Quy tắc sắp thứ tự không tự cam kết rằng nâng cấp không làm thay đổi hành vi hoặc dữ liệu. [Đặc tả version specifiers của PyPA](https://packaging.python.org/en/latest/specifications/version-specifiers/) phân biệt các dạng phiên bản này.

Một kế hoạch nâng cấp phải xét riêng bốn hợp đồng:

1. **Runtime:** Python, hệ điều hành, kiến trúc và phụ thuộc có phù hợp không?
2. **CLI:** tên lệnh, tham số, mã thoát và định dạng đầu ra mà người dùng phụ thuộc có thay đổi không?
3. **Cấu hình:** tùy chọn cũ có còn nghĩa tương đương, có trường bị loại bỏ không?
4. **Dữ liệu:** bản mới đọc/ghi schema nào, bản cũ còn đọc được kết quả sau chuyển đổi không?

Ví dụ `1.4.2 → 1.5.0` có vẻ là thay đổi nhỏ về số phiên bản, nhưng schema ghi đã đổi. Chỉ dựa vào số phiên bản ứng dụng để cho phép quay lui sẽ dẫn đến quyết định sai.

## 5. Mô hình trạng thái và các bất biến

Ta mô hình hóa trạng thái bằng bộ năm thành phần:

```text
(state, active_generation, data_generation, data_schema, entry_point_status)
```

Các trạng thái do bài định nghĩa:

| Trạng thái | Ý nghĩa quan sát được |
|---|---|
| `ABSENT` | Chưa có bản cài do bộ điều phối này quản lý, chưa có dữ liệu được nhận diện |
| `INSTALLING` | Đang chuẩn bị bản cài; chưa được quảng bá là dùng được |
| `READY` | Có thế hệ đang hoạt động, các kiểm tra bắt buộc đã đạt |
| `UPGRADING` | Đang chuẩn bị bản mới; thao tác ghi nghiệp vụ tạm dừng |
| `RECOVERY_REQUIRED` | Thao tác dở dang hoặc hồ sơ không đủ nhất quán để tiếp tục bình thường |
| `UNINSTALLING` | Đã nhận yêu cầu gỡ đúng bản cài, chưa xác nhận hoàn tất |
| `REMOVED_KEEP_DATA` | Bản cài đã gỡ theo phạm vi xác nhận, dữ liệu được giữ |

Một máy không có runtime nhưng còn dữ liệu không phải là `ABSENT`. Khi cài lại cần nhận diện dữ liệu, kiểm tra schema và hỏi về việc sử dụng lại, thay vì khởi tạo đè.

```text
ABSENT              → INSTALLING    → READY
READY               → UPGRADING     → READY
READY               → UNINSTALLING  → REMOVED_KEEP_DATA
REMOVED_KEEP_DATA   → INSTALLING    → READY
Trạng thái đang đổi → RECOVERY_REQUIRED khi không xác định được kết quả an toàn
```

Sơ đồ trực quan của cùng mô hình, với nhánh phục hồi chỉ quay về `READY` sau khi đã xác minh cặp runtime/dữ liệu và đích CLI:

```mermaid
flowchart TD
    A["ABSENT"] --> B["INSTALLING"]
    B -->|Các kiểm tra đạt| C["READY"]
    C --> D["UPGRADING"]
    D -->|Cam kết cặp mới và xác nhận CLI| C
    C --> E["UNINSTALLING"]
    E -->|Xác nhận gỡ và giữ dữ liệu| F["REMOVED_KEEP_DATA"]
    F -->|Đồng ý dùng lại dữ liệu tương thích| B
    B -->|Kết quả chưa rõ| G["RECOVERY_REQUIRED"]
    D -->|Kết quả chưa rõ| G
    E -->|Kết quả chưa rõ| G
    G -->|Xác minh phục hồi bản hoạt động đạt| C
```

Sơ đồ là đường đi thành công và nhánh dừng chính, không cho phép bỏ qua các cổng kiểm tra. Một lỗi đã xác định rõ trước điểm cam kết có thể trả về trạng thái ổn định cũ; một lỗi chưa rõ phạm vi phải để lại dấu cần phục hồi.

Các bất biến của sản phẩm:

- Mỗi bản cài có tối đa một thế hệ được chọn phục vụ ghi dữ liệu.
- Không báo `READY` nếu runtime, schema và đích lệnh đang mâu thuẫn.
- Vòng đời ứng dụng không làm thay đổi `EXPORTS`.
- Gỡ mặc định không thay đổi nội dung `CONFIG`, `DATA` và `BACKUPS`.
- Một yêu cầu lặp không tạo thêm migration hoặc bản cài đang hoạt động thứ hai.
- Không có quyền sở hữu rõ ràng thì không tác động tài nguyên đó.
- Khi chưa chắc dữ liệu nào là bản mới nhất, dừng ghi và giữ các bản hiện có.

## 6. Thiết kế cài mới bằng điều kiện vào và hồ sơ đầu ra

### Trước khi chuẩn bị runtime

Bản xem trước cài đặt cần cho biết tên ứng dụng, phiên bản chính xác, nguồn phân phối được chấp nhận, phạm vi người dùng, môi trường đích, tên CLI và các vùng dữ liệu. Không tự mở rộng từ cài cho người dùng hiện tại thành cài toàn hệ thống.

Cổng tiền kiểm tra gồm:

- Đã xác định đúng công cụ quản lý và không có bản cài xung đột không?
- Python và nền tảng có phù hợp hợp đồng phát hành không?
- Bộ phụ thuộc dự kiến có nhất quán và truy về nguồn được chấp nhận không?
- Có đủ quyền và dung lượng cho runtime, hồ sơ điều khiển và dữ liệu không?
- Có thao tác vòng đời khác hoặc phiên ứng dụng đang ghi không?
- Tên lệnh có đang thuộc sản phẩm hay môi trường khác không?
- Có cấu hình/dữ liệu cũ ngoài runtime cần giữ và nhận diện không?

Nếu tên CLI đã thuộc ứng dụng khác, kế hoạch dừng để người dùng chọn phạm vi hoặc tên phù hợp. Không ghi đè wrapper chỉ vì tên trùng. Nếu tiền kiểm tra không đạt, chưa có thay đổi nào đối với dữ liệu người dùng.

### Chuỗi trạng thái thành công dự kiến

| Mốc | Trạng thái | Bằng chứng dự kiến | Cam kết với dữ liệu |
|---|---|---|---|
| I0 | `ABSENT` | Không có bản cài được nhận diện | Chưa thay đổi |
| I1 | `INSTALLING` | Hồ sơ `op-install-001`, phạm vi đã chốt | Chưa tạo đè dữ liệu |
| I2 | `INSTALLING` | Runtime riêng và metadata khớp bản `1.4.2` | Không sửa tài liệu người dùng |
| I3 | `INSTALLING` | Kết quả kiểm tra được ghi cho đúng runtime | Nếu có dữ liệu cũ thì không coi là cài trắng |
| I4 | `READY` | Thế hệ `g-0142` được chọn, đích CLI khớp | Schema `1` được nhận diện hoặc khởi tạo theo hợp đồng |

Các kiểm tra ở I3 phải phân biệt kiểm tra runtime không đụng dữ liệu và kiểm tra trên dữ liệu mẫu. Một phép thử xuất báo cáo không được âm thầm tạo báo cáo trong thư mục làm việc của người dùng. Trong bài này, người học chỉ đọc kết quả giả định, không thực hiện các phép thử đó.

Biên nhận thành công nên trả lời: “Bản nào đã sẵn sàng? Cho ai? Tên lệnh nào? Dữ liệu ở vùng nào? Có điều gì chưa hoàn tất?”. Không dùng thông báo “xong” nếu wrapper chưa trỏ đúng runtime hoặc cấu hình cũ chưa được xử lý an toàn.

### Lỗi cài đặt và cài lại

Nếu chuẩn bị runtime thất bại và xác minh được rằng bản đang hoạt động vẫn chưa đổi, hồ sơ ghi thất bại trước cam kết. Nếu wrapper đã thay đổi nhưng chưa rõ đích đến, trạng thái là `RECOVERY_REQUIRED`, không tự khẳng định máy sạch.

Yêu cầu cài lại bản `1.4.2` trên một bản `1.4.2` khỏe mạnh mặc định là không thay đổi. Sửa chữa một bản hỏng là ý định riêng: giữ dữ liệu, xác định đúng chủ thể quản lý và có kế hoạch thay thế runtime. Nếu dữ liệu schema `2` còn lại từ bản `1.5.0`, không được xem cài `1.4.2` là cài mới hợp lệ.

## 7. Nâng cấp là chọn một cặp runtime và dữ liệu nhất quán

### Vì sao không thay mã tại chỗ rồi hy vọng

Trong ví dụ, `1.4.2` chỉ đọc schema `1`, còn `1.5.0` ghi schema `2`. Nếu đổi dữ liệu trước khi biết runtime mới hoạt động, bản cũ có thể không còn dùng được. Nếu đổi runtime nhưng vẫn mở ghi trong lúc sao chép dữ liệu, bản sao có thể thiếu các thay đổi mới.

Thiết kế minh họa dùng **thế hệ ứng viên** tách biệt và một mốc cam kết chọn cặp runtime/dữ liệu. Đây là yêu cầu kiến trúc của bộ điều phối, không phải bảo đảm giao dịch sẵn có của trình cài gói.

### Các mốc nâng cấp dự kiến

| Mốc | Bản đang được chọn | Công việc logic | Điều kiện đi tiếp |
|---|---|---|---|
| U0 | `g-0142` | Kiểm tra hợp đồng `1.4.2 → 1.5.0` | Có đường chuyển schema `1 → 2` được hỗ trợ |
| U1 | `g-0142` | Giữ quyền điều phối độc quyền; tạm dừng mọi phiên ghi | Không còn tác vụ ghi đang chạy |
| U2 | `g-0142` | Ghi mốc dữ liệu `data-001`, tạo bản sao nhất quán có thể đối chiếu | Bản sao được xác nhận đầy đủ và truy cập được |
| U3 | `g-0142` | Chuẩn bị `runtime-0150` ở vị trí ổn định riêng | Metadata, phụ thuộc và runtime đạt kiểm tra |
| U4 | `g-0142` | Chuyển đổi bản sao thành `data-002`, schema `2` | Các bất biến nghiệp vụ của bản sao đạt |
| U5 | `g-0142` | Kiểm tra ứng viên `g-0150` ghép runtime mới với dữ liệu mới | Chưa có ghi nghiệp vụ mới vào bản gốc hoặc ứng viên |
| U6 | `g-0150` | Cam kết hồ sơ chọn cặp mới | Chỉ một thế hệ được chọn; hồ sơ được lưu bền vững |
| U7 | `g-0150` | Xác nhận đích CLI, mở lại ghi và công bố thành công | Người dùng được báo rõ phiên bản và schema |

Khóa vòng đời phải được các tiến trình ứng dụng tôn trọng. Chỉ khóa trình nâng cấp mà vẫn cho một phiên CLI khác ghi dữ liệu không tạo ra bản sao nhất quán. Khi phiên đang xuất báo cáo chưa kết thúc, lựa chọn mặc định là chờ hoặc dừng yêu cầu nâng cấp, không cưỡng bức kết thúc để vượt qua điều kiện.

Nếu dữ liệu là cơ sở dữ liệu đang mở, “có một bản sao tệp” chưa đủ chứng minh đó là bản sao nhất quán. Đặc tả phải chọn cơ chế sao lưu phù hợp với kho dữ liệu và xác nhận khả năng phục hồi. Bài này dùng các bản ghi kết quả sao lưu giả định, không đưa quy trình sao chép tệp cơ sở dữ liệu thật.

### Chốt thế hệ không đồng nghĩa chốt mọi tệp bằng một thao tác

U6 yêu cầu bộ điều phối có hồ sơ chọn thế hệ và cơ chế lưu bền vững phù hợp với nền tảng. Đổi runtime, dữ liệu, wrapper và nhật ký ở nhiều vị trí không mặc nhiên là một giao dịch nguyên tử.

Bản thiết kế cần trả lời tình huống mất điện giữa U6 và U7: lần tiếp theo phải nhận ra thế hệ đã cam kết, chặn ghi nếu đường lệnh chưa đồng bộ, rồi xác nhận hoặc hoàn thiện theo hồ sơ. Không suy trạng thái chỉ từ một dòng cuối của nhật ký. Việc hiện thực cơ chế lưu và chuyển đích nằm ngoài bài; không tuyên bố đã bảo đảm nguyên tử khi chưa kiểm chứng được cơ chế đó.

## 8. Bản sao an toàn và giới hạn quay lui

Dữ liệu giả định trước nâng cấp gồm 12 mẫu báo cáo và 120 mục lịch sử xuất. Schema `2` bổ sung trường `locale` cho mỗi mẫu, mặc định `vi-VN`; không loại bỏ mẫu và không thay đổi 120 mã lịch sử.

Hồ sơ đối chiếu dự kiến:

| Thuộc tính | `data-001` trước chuyển đổi | `data-002` sau chuyển đổi |
|---|---|---|
| Schema | `1` | `2` |
| Số mẫu | `12` | `12` |
| Số mục lịch sử | `120` | `120` |
| Tập mã mẫu và mã lịch sử | Bộ gốc | Bằng bộ gốc |
| Trường `locale` | Chưa có | Có ở đủ 12 mẫu, giá trị `vi-VN` |
| Tên mẫu có dấu | Bộ tên gốc | Giữ nguyên từng giá trị |
| Báo cáo trong `EXPORTS` | Bộ tài liệu gốc | Không thay đổi |

Số lượng bằng nhau chưa chứng minh nội dung đúng. Cần đối chiếu mã định danh, trường giữ nguyên, trường được biến đổi và khả năng đọc của runtime mới. Không mong hash toàn bộ tệp trước và sau migration giống nhau vì cấu trúc dữ liệu đã thay đổi.

### Ba thời điểm, ba quyết định khác nhau

| Thời điểm lỗi | Dữ liệu mới phát sinh? | Quyết định thiết kế |
|---|---|---|
| Trước U6, ứng viên không đạt | Chưa có | Giữ `g-0142` và dữ liệu schema `1`; không công bố ứng viên |
| Sau U6 nhưng trước khi mở lại ghi | Chưa có | Có thể xem xét chọn lại cặp cũ nếu đã chứng minh không có ghi hay hiệu ứng ngoài nào phát sinh |
| Sau U7, người dùng đã làm việc | Có thể có | Không tự chọn dữ liệu cũ; giữ các thế hệ, dừng thao tác có nguy cơ và lập phương án phục hồi |

Ở hàng cuối, chỉ đưa runtime về `1.4.2` sẽ làm runtime không đọc được schema `2`. Chọn lại cả `data-001` có thể làm biến mất các thay đổi người dùng vừa tạo. Phương án ưu tiên là bản sửa lỗi đọc được schema hiện tại. Nếu cần phục hồi bản cũ, phải đánh giá chuyển đổi ngược hoặc đối soát dữ liệu phát sinh, thông báo rõ giới hạn và có quyết định riêng của người dùng.

“Có bản sao lưu” và “có thể quay lui không mất dữ liệu” là hai khẳng định khác nhau. Đặc tả phải ghi cả thời điểm bản sao, thế hệ gốc, kết quả xác minh và khoảng thay đổi chưa được bao phủ. Bản sao dữ liệu nhạy cảm cũng cần giới hạn quyền truy cập như dữ liệu gốc.

## 9. Tính lặp lại, gián đoạn và thao tác đồng thời

**Tính lặp lại an toàn** nghĩa là xử lý lại cùng một ý định không tạo hiệu ứng nghiệp vụ lần thứ hai. Nó không có nghĩa bỏ qua mọi lỗi rồi báo thành công.

| Đầu vào quan sát được | Kết quả mong đợi |
|---|---|
| Cùng mã thao tác đã hoàn tất, cùng đích | Trả lại kết quả đã xác minh, không migration lại |
| Cùng mã thao tác nhưng đích khác | Từ chối vì hồ sơ yêu cầu mâu thuẫn |
| Bản đích đã hoạt động và khỏe mạnh | Ghi nhận không cần thay đổi |
| Có thao tác vòng đời khác đang giữ quyền | Chờ hoặc từ chối có lý do, không chạy song song |
| Hồ sơ đang ở U4 sau gián đoạn | Nhận diện ứng viên chưa cam kết; xác minh trước khi tiếp tục |
| Không phân biệt được ghi dữ liệu đã xảy ra hay chưa | `RECOVERY_REQUIRED`, không tự phát lại migration |
| Dấu khóa cũ nhưng chủ thể không rõ | Kiểm tra chủ thể và trạng thái; không mặc định dấu khóa là rác |

Bộ điều phối có thể dùng `revision` để phát hiện hồ sơ đã đổi kể từ khi lập kế hoạch. Ví dụ kế hoạch dựa trên revision `7` không được cam kết mù quáng nếu hồ sơ hiện tại đã là `8`. Tuy nhiên, số revision chỉ giúp phát hiện xung đột khi cơ chế cập nhật thực sự kiểm tra nó; bản thân trường JSON không tạo ra khóa hoặc giao dịch.

Migration cần định danh riêng, chẳng hạn `schema-1-to-2`. Hồ sơ phải gắn kết quả migration với đúng thế hệ dữ liệu. Nếu ứng viên đã đạt schema `2`, khởi động lại thao tác không được thêm trường mặc định lần nữa bằng cách đoán từ số phiên bản ứng dụng.

## 10. Gỡ bỏ mặc định phải bảo toàn dữ liệu

Đích của gỡ bỏ trong bài là: **bản cài đã được xác nhận không còn cung cấp CLI đang hoạt động, trong khi dữ liệu người dùng vẫn nguyên vẹn**. Không có quy trình xóa sạch dữ liệu, không có tập lệnh quét thư mục và không có thao tác dọn hàng loạt.

### Hợp đồng trước khi gỡ

Bản xem trước cần nêu:

- Đúng `installation_id`, phạm vi người dùng, chủ thể quản lý và phiên bản liên quan.
- Lệnh CLI nào thuộc bản cài này và có bản cài cùng tên nào ngoài phạm vi không.
- Runtime và metadata nào được công cụ quản lý xác nhận là thuộc bản cài.
- `CONFIG`, `DATA`, `EXPORTS`, `BACKUPS` được giữ; vị trí dữ liệu được trình bày cho người dùng.
- Có phiên đang làm việc hoặc thao tác nâng cấp chưa khép lại không.
- Tình trạng thông tin đăng nhập bên ngoài và cách thông báo rõ rằng gỡ ứng dụng không tự thu hồi quyền truy cập từ xa.

Người dùng xác nhận gỡ một bản cài không đồng nghĩa đồng ý xóa báo cáo hoặc thu hồi tài khoản. Nếu ứng dụng có token trong kho bí mật hệ điều hành, không ghi token vào biên nhận. Trong mô hình của bài, việc giữ hay thu hồi thông tin đăng nhập là quyết định riêng được nêu rõ, không âm thầm thực hiện dưới tên “dọn dẹp”.

### Chuỗi trạng thái gỡ dự kiến

| Mốc | Trạng thái | Kết quả cần quan sát |
|---|---|---|
| D0 | `READY` | Bản cài và các vùng cần giữ đã được nhận diện |
| D1 | `UNINSTALLING` | Yêu cầu được xác nhận đúng phạm vi; không còn phiên ghi đang chạy |
| D2 | `UNINSTALLING` | Công cụ sở hữu xử lý bản cài; không đụng vùng dữ liệu người dùng |
| D3 | `REMOVED_KEEP_DATA` | Đích CLI của bản cài không còn hoạt động, công cụ quản lý xác nhận kết quả |
| D4 | `REMOVED_KEEP_DATA` | Đối chiếu dữ liệu giữ lại đạt, biên nhận ghi rõ phạm vi và giới hạn |

Không coi việc không tìm thấy lệnh qua một `PATH` hiện tại là bằng chứng duy nhất rằng đã gỡ đúng bản. Cũng không coi việc một bản cài khác vẫn cung cấp cùng tên lệnh là lý do tác động bản đó. Hai hiện tượng cần được phân biệt trong biên nhận.

Phụ thuộc dùng chung không thuộc quyền gỡ chỉ vì Bàn Giấy từng sử dụng nó. Môi trường riêng giúp giới hạn phạm vi, nhưng vẫn phải xác minh đó thực sự là môi trường do bản cài này quản lý. Nếu metadata thiếu, nguồn gốc lẫn lộn hoặc có tệp ngoài phạm vi xác nhận, dừng và báo phần chưa xác định.

Tài liệu pip cũng ghi nhận các ngoại lệ đối với khả năng gỡ gói, chẳng hạn một số cách cài cũ thiếu metadata phù hợp. Không thiết kế trên giả định rằng mọi hình thức đưa mã vào Python đều có thể gỡ đầy đủ bằng cùng một công cụ. [Tài liệu `pip uninstall`](https://pip.pypa.io/en/stable/cli/pip_uninstall/#description) nêu các giới hạn đó.

### Hồ sơ sau gỡ

```json
{
  "application_id": "ban-giay",
  "installation_id": "bg-office-user-a",
  "state": "REMOVED_KEEP_DATA",
  "active_generation": null,
  "retained_data": [
    {"data_generation": "data-002", "data_schema": 2}
  ],
  "preserved_regions": ["CONFIG", "DATA", "EXPORTS", "BACKUPS", "CACHE"],
  "external_credentials": "unchanged",
  "last_operation": "op-uninstall-001"
}
```

Đây là phần trích của biên nhận ngoài runtime. Nó không khẳng định tài khoản từ xa đã bị đóng, mọi bản cài trên máy đã biến mất hoặc dữ liệu được giữ có thể đọc bằng bất kỳ phiên bản nào. Khi cài lại, schema `2` là dữ kiện bắt buộc để chọn bản tương thích.

Nếu công cụ quản lý chỉ hoàn tất một phần, giữ trạng thái `RECOVERY_REQUIRED` cùng danh sách kết quả đã biết. Không báo `REMOVED_KEEP_DATA` chỉ vì quá trình gỡ đã bắt đầu. Các vùng người dùng vẫn phải được bảo vệ khi xử lý phần dở dang.

## 11. Viết thông báo theo kết quả có thể chứng minh

Thông báo vòng đời tốt cho người dùng biết điều gì đã đổi và điều gì chưa đổi, không chỉ lặp lại tên thao tác.

| Tình huống | Thông báo dự kiến |
|---|---|
| Cài thành công | “Bàn Giấy 1.4.2 đã sẵn sàng cho người dùng hiện tại. Dữ liệu và báo cáo được lưu tách khỏi môi trường chương trình.” |
| Tiền kiểm tra thất bại | “Chưa thay đổi bản cài. Tên lệnh dự kiến đang thuộc một môi trường khác; cần chọn phạm vi phù hợp trước khi tiếp tục.” |
| Ứng viên nâng cấp lỗi trước cam kết | “Chưa chuyển sang 1.5.0. Bản 1.4.2 và dữ liệu schema 1 vẫn là cặp đang được chọn.” |
| Chưa xác định được kết quả sau gián đoạn | “Cần kiểm tra phục hồi trước khi ghi dữ liệu tiếp. Hồ sơ thao tác cho biết thế hệ đã cam kết nhưng chưa xác nhận được đích CLI.” |
| Gỡ thành công | “Đã gỡ bản cài được chọn. Cấu hình, dữ liệu, báo cáo và bản sao lưu vẫn được giữ. Thông tin đăng nhập bên ngoài không thay đổi.” |

Không hiển thị đường dẫn chứa tên người dùng cho người không có quyền xem. Một bản chẩn đoán chia sẻ ra ngoài cần giảm thiểu thông tin; biên nhận tại máy có thể chứa đường dẫn đầy đủ để chính người dùng tìm lại dữ liệu.

## Sản phẩm mẫu: Hồ sơ vòng đời đầu-cuối của Bàn Giấy

**Đầu vào cụ thể:** Bản cài `bg-office-user-a` đang là `REMOVED_KEEP_DATA`; bộ điều phối vẫn nhận diện `data-001`, schema `1`, có 12 mẫu và 120 mục lịch sử. Cấu hình, tên mẫu có dấu, báo cáo xuất và bản sao lưu đều còn nguyên; không có CLI trùng tên hay phiên ghi đang chạy. Môi trường đích đáp ứng hợp đồng Python 3.12 và nguồn phát hành đã được chấp nhận. Người dùng xác nhận dùng lại dữ liệu với bản `1.4.2`, sau đó nâng cấp lên `1.5.0` và cuối cùng gỡ bản cài này nhưng giữ dữ liệu.

**Sản phẩm đầu ra:** Hồ sơ nghiệm thu tĩnh dưới đây bao trọn ba thao tác. Mỗi phần tử là bản chiếu biên nhận theo cùng một bộ trường, không phải tệp metadata chuẩn hay chương trình để chạy. Các kết quả `PASS` là dữ kiện giả định để người học đối chiếu với điều kiện thiết kế ở trên, không phải kết quả đo trên máy thật.

```json
{
  "application_id": "ban-giay",
  "installation_id": "bg-office-user-a",
  "scope": "current-user",
  "manager_id": "office-lifecycle-manager",
  "receipts": [
    {
      "operation_id": "op-install-001",
      "from_state": "REMOVED_KEEP_DATA",
      "to_state": "READY",
      "application_version": "1.4.2",
      "active_generation": "g-0142",
      "runtime_slot": "runtime-0142",
      "data_generation": "data-001",
      "data_schema": 1,
      "template_count": 12,
      "history_count": 120,
      "entry_point_status": "MATCHED",
      "data_reuse_consent": true,
      "verification": "PASS"
    },
    {
      "operation_id": "op-upgrade-002",
      "from_state": "READY",
      "to_state": "READY",
      "application_version": "1.5.0",
      "active_generation": "g-0150",
      "runtime_slot": "runtime-0150",
      "data_generation": "data-002",
      "data_schema": 2,
      "template_count": 12,
      "history_count": 120,
      "entry_point_status": "MATCHED",
      "migration_id": "schema-1-to-2",
      "commit_stage": "U6",
      "verification": "PASS"
    },
    {
      "operation_id": "op-uninstall-001",
      "from_state": "READY",
      "to_state": "REMOVED_KEEP_DATA",
      "application_version": null,
      "active_generation": null,
      "runtime_slot": null,
      "data_generation": "data-002",
      "data_schema": 2,
      "template_count": 12,
      "history_count": 120,
      "entry_point_status": "INACTIVE_FOR_THIS_INSTALLATION",
      "verification": "PASS"
    }
  ],
  "upgrade_checks": {
    "template_ids_preserved": true,
    "history_ids_preserved": true,
    "unicode_names_preserved": true,
    "locale_vi_VN_count": 12,
    "candidate_read_check": "PASS",
    "consistent_backup_check": "PASS"
  },
  "final_preservation_checks": {
    "CONFIG": "UNCHANGED_FROM_ACCEPTED_CONFIGURATION",
    "DATA": "SCHEMA_2_CONTENT_PRESERVED",
    "EXPORTS": "UNCHANGED",
    "BACKUPS": "RETAINED",
    "CACHE": "RETAINED",
    "external_credentials": "UNCHANGED"
  }
}
```

Điều kiện chấp nhận liên kết đầu vào với hồ sơ:

| Cho trước | Khi xét kết quả dự kiến | Điều kiện đạt |
|---|---|---|
| Dữ liệu schema `1` còn lại và người dùng chấp thuận dùng lại | Cài `1.4.2` | `READY`, CLI khớp `g-0142`, không khởi tạo đè 12 mẫu và 120 lịch sử |
| Quyền ghi đã dừng, ứng viên schema `2` được kiểm chứng | Nâng cấp tới U7 | Chỉ `g-0150` được chọn; giữ mã, tên mẫu và lịch sử; đủ 12 giá trị `locale` |
| Chủ thể quản lý xác nhận đúng bản cài | Gỡ theo yêu cầu đã chốt | `REMOVED_KEEP_DATA`, CLI của bản cài không còn hoạt động, các kiểm tra giữ lại đạt |

**Phân tích thiết kế:**

1. Một `installation_id` xuyên suốt giúp đối chiếu đúng phạm vi; `operation_id` riêng phân biệt ý định và cho phép nhận diện yêu cầu lặp mà không áp dụng migration lần nữa.
2. Mỗi biên nhận ghép runtime với `data_generation` và `data_schema`, vì tên phiên bản ứng dụng không chứng minh bản dữ liệu đang dùng là tương thích.
3. Đối chiếu cả mã, tên Unicode và trường `locale` bổ sung cho số lượng; giữ đủ 120 mục nhưng đổi nhầm mã lịch sử vẫn không đạt.
4. Biên nhận cuối giữ ở `CONTROL` ngoài runtime, chỉ xác nhận CLI của bản cài này không hoạt động. Giá trị `null` của runtime không được diễn giải thành dữ liệu đã mất hay thông tin đăng nhập bên ngoài đã thu hồi.

**Nhánh ngoại lệ độc lập:** Nếu ở U4 chỉ còn 119 mục lịch sử, hồ sơ nâng cấp phải ghi `verification: FAIL`, chưa có `commit_stage: U6` và không được dùng biên nhận nâng cấp thành công ở trên. Sau khi xác minh `g-0142` cùng `data-001` còn nguyên, giữ cặp này ở `READY`; nếu chưa xác minh được thì dùng `RECOVERY_REQUIRED`. Không tiếp tục chuỗi gỡ mặc định khi yêu cầu nâng cấp còn dở dang. Sau nhánh thành công, đề nghị cài lại `1.4.2` cũng phải bị chặn vì dữ liệu giữ lại đã là schema `2`.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Thấy tên `bangia` trong `PATH` rồi báo cài thành công | Tên lệnh có thể trỏ sang runtime hoặc bản cài khác; người dùng chạy sai phiên bản | Đối chiếu distribution, phiên bản, môi trường và đích wrapper; chỉ báo `READY` khi cả bốn khớp |
| Thiếu `RECORD` nhưng đoán tệp theo tên để tiếp tục gỡ | Không có bằng chứng sở hữu phù hợp; dễ tác động tệp ngoài phạm vi | Dừng và xác minh công cụ quản lý hoặc cơ sở dữ liệu sở hữu riêng; không biến tên giống nhau thành quyền quản lý |
| Chỉ khóa trình nâng cấp trong khi một CLI khác vẫn ghi | Bản sao có thể thiếu thay đổi; ứng viên không đại diện cùng một mốc dữ liệu | Yêu cầu mọi tiến trình ghi tôn trọng khóa vòng đời; chờ hoặc dừng yêu cầu khi chưa hết phiên ghi |
| Hai bản sao đều có 12 mẫu nên kết luận migration đạt | Số lượng không phát hiện đổi mã, mất dấu hoặc sai nội dung | Đối chiếu tập mã, tên Unicode, 120 mã lịch sử và đủ 12 giá trị `locale` đúng; kiểm tra khả năng đọc ứng viên |
| Sau U7 đổi riêng runtime về `1.4.2` | Runtime cũ không đọc schema `2`; dùng lại dữ liệu cũ còn bỏ sót thay đổi mới | Giữ các thế hệ, ghi nhận dữ liệu phát sinh và ưu tiên bản sửa đọc schema hiện tại; chỉ phục hồi theo kế hoạch riêng đã đánh giá |
| Gửi lại `op-upgrade-002` rồi áp dụng migration lần nữa | Không đối chiếu mã thao tác với đích và kết quả đã lưu; có thể tạo hiệu ứng lặp | Cùng mã và cùng đích đã hoàn tất thì trả kết quả sau xác minh; cùng mã nhưng khác đích thì từ chối |
| Gỡ xong runtime rồi tuyên bố mọi dữ liệu và quyền truy cập đã biến mất | Nhầm phạm vi chương trình với dữ liệu, bản cài khác và tài khoản ngoài | Biên nhận ghi đúng bản cài không còn CLI hoạt động; liệt kê dữ liệu giữ lại và thông tin đăng nhập ngoài không đổi |

## Bài thực hành

Không thực hiện thao tác trên máy. Với mỗi tình huống sau, hãy viết trạng thái tiếp theo, trường hồ sơ cần bổ sung và lý do bảo toàn dữ liệu.

### Đề bài

**A. Hai yêu cầu trùng nhau.** Hồ sơ `op-upgrade-002` đã hoàn tất, `g-0150` đang hoạt động với 12 mẫu và 120 mục lịch sử. Cùng mã thao tác, cùng đích phiên bản được gửi lại.

**B. Cài lại với dữ liệu giữ lại.** Hồ sơ là `REMOVED_KEEP_DATA`, còn `data-002` schema `2`. Người dùng đề nghị cài `1.4.2`. Tên CLI hiện chưa có bản cài nào khác sở hữu.

**C. Nâng cấp không đạt kiểm tra.** Đang ở U4; runtime `1.5.0` đã chuẩn bị. Bản sao mới có 12 mẫu nhưng chỉ còn 119 mục lịch sử, thay vì 120. Chưa cam kết, chưa mở lại ghi.

**D. Gỡ thiếu bằng chứng.** Yêu cầu gỡ đúng tên sản phẩm nhưng hồ sơ công cụ quản lý không xác nhận được chủ thể sở hữu các tệp chương trình. Cấu hình và báo cáo vẫn truy cập được.

**E. Quay lui sau khi làm việc.** Nâng cấp đến U7 thành công. Người dùng thêm một mẫu mới, nên dữ liệu schema `2` hiện có 13 mẫu. Bản sao schema `1` vẫn có 12 mẫu. Người dùng gặp lỗi hiển thị ở `1.5.0`.

Các bài độc lập, đi từ nhận diện thao tác lặp đến tương thích, lỗi ứng viên, thiếu bằng chứng và phục hồi tổng hợp. Mỗi bài nộp một hàng quyết định gồm **trạng thái tiếp theo, trường hồ sơ/bằng chứng cần ghi và lý do bảo toàn dữ liệu**. Riêng bài E cần thêm hai phương án xử lý có điều kiện và nêu phương án nào không được tự động chọn.

<details>
<summary>Đáp án gợi ý bài thực hành A–E</summary>

| Ca | Quyết định hợp lý | Bằng chứng cần ghi |
|---|---|---|
| A | Giữ `READY`, trả kết quả thao tác đã hoàn tất sau khi đối chiếu hồ sơ hiện tại; không migration lại | Cùng mã, cùng đích, thế hệ đích đã hoạt động; không thêm hiệu ứng vì ý định đã hoàn tất |
| B | Không tiến hành cài bản không đọc schema hiện tại; giữ `REMOVED_KEEP_DATA` | Schema còn lại là `2`, `1.4.2` chỉ đọc `1`; cần chọn bản tương thích hoặc kế hoạch dữ liệu riêng |
| C | Không cam kết ứng viên; giữ cặp `g-0142` làm bản hoạt động sau khi xác minh cặp đó nguyên vẹn | Kiểm tra lịch sử không đạt: thiếu 1 mục; ứng viên chưa được chọn; nếu không xác minh được bản cũ thì ghi `RECOVERY_REQUIRED` |
| D | Dừng tác động bản cài và yêu cầu xác minh chủ thể quản lý; nếu đang xử lý dở thì `RECOVERY_REQUIRED` | Phần xác định được, phần chưa xác định, vùng dữ liệu được giữ; không đoán danh sách tệp |
| E | Không tự chọn bản sao cũ; giữ dữ liệu mới và đánh giá bản sửa lỗi tương thích schema `2` | Có 1 mẫu mới sau nâng cấp; phục hồi mù bản sao cũ sẽ bỏ sót thay đổi này; nếu cần chặn ghi để đánh giá phục hồi thì dùng `RECOVERY_REQUIRED` |

Với ca E, ưu tiên bản sửa lỗi đọc được schema `2` sau khi được kiểm chứng; phương án thứ hai là phục hồi có đối soát toàn bộ thay đổi phát sinh và quyết định riêng của người dùng. Không tự đưa về bản sao 12 mẫu. Việc một mẫu mới tồn tại không cho biết toàn bộ thay đổi đã phát sinh. Một kế hoạch phục hồi thật còn phải đối chiếu lịch sử, cấu hình và mọi hiệu ứng ngoài dữ liệu nội bộ. Không suy “chỉ mất một mẫu” từ thông tin giới hạn của đề.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao distribution package, import package và tên CLI không thể thay thế cho nhau khi xác nhận đúng bản cài?
2. `Requires-Python` khác gì với hợp đồng schema dữ liệu của ứng dụng?
3. Vì sao hồ sơ `revision` không tự cung cấp khóa hoặc giao dịch?
4. Hai bản sao có cùng số mẫu và số lịch sử đã đủ chứng minh chuyển đổi đúng chưa? Vì sao?
5. Điều gì khác nhau giữa lỗi sau U6 nhưng chưa mở ghi và lỗi sau U7 khi người dùng đã làm việc?
6. Vì sao trạng thái không còn runtime nhưng giữ dữ liệu phải khác `ABSENT`?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Distribution nhận diện sản phẩm đã cài, import package là không gian tên mã, còn CLI là điểm gọi có thể trỏ tới môi trường khác. Cần đối chiếu cả môi trường, phiên bản và đích wrapper để không công bố nhầm bản.
2. `Requires-Python` giới hạn phiên bản trình thông dịch phù hợp, không mô tả dữ liệu ứng dụng. Bản thỏa điều kiện Python vẫn có thể không đọc được schema đang giữ, nên phải kiểm tra hai hợp đồng riêng.
3. `revision` chỉ là dữ liệu để phát hiện thay đổi nếu cơ chế cập nhật thực sự so sánh và từ chối xung đột. Không có cơ chế lưu/cập nhật phù hợp, hai tác nhân vẫn có thể cùng ghi dù đều nhìn thấy số revision.
4. Chưa đủ, vì mất một mã và thêm nhầm một mã khác vẫn cho số lượng bằng nhau. Phải đối chiếu mã, nội dung giữ nguyên, phép biến đổi như `locale`, tên Unicode và khả năng đọc của runtime mới.
5. Sau U6 chưa mở ghi, có thể cân nhắc chọn lại cặp cũ nếu chứng minh không có ghi hoặc hiệu ứng ngoài. Sau U7 có thay đổi mới, chọn lại dữ liệu cũ có thể bỏ sót chúng nên phải đánh giá phục hồi và không tự quay lui.
6. Dữ liệu còn lại có schema, quyền sở hữu và ý nghĩa cần được nhận diện trước khi cài lại. `REMOVED_KEEP_DATA` buộc quy trình kiểm tra tương thích và sự đồng ý dùng lại, tránh khởi tạo đè vì nhầm là máy chưa từng có dữ liệu.

</details>

## Checklist nghiệm thu

- [ ] Bản xem trước nêu đúng `installation_id`, phạm vi người dùng, công cụ quản lý và phiên bản đích được chấp nhận.
- [ ] Hồ sơ xác nhận môi trường Python/nền tảng phù hợp và không vượt dấu `EXTERNALLY-MANAGED` như một bước mặc định.
- [ ] Bảng tài nguyên tách `RUNTIME`, `CONTROL`, `CONFIG`, `DATA`, `EXPORTS`, `BACKUPS`, `CACHE` và nêu rõ vùng được giữ.
- [ ] Điều kiện `READY` đối chiếu được runtime, schema, thế hệ đang chọn và đích CLI, không chỉ tên lệnh trong `PATH`.
- [ ] Kế hoạch nâng cấp kiểm tra riêng bốn hợp đồng runtime, CLI, cấu hình và dữ liệu.
- [ ] Mọi phiên ghi đều được kiểm soát trước mốc sao lưu; có bằng chứng bản sao nhất quán và truy cập được.
- [ ] Ứng viên schema `2` giữ đủ mã của 12 mẫu, 120 lịch sử, tên Unicode và thêm đúng 12 giá trị `locale`.
- [ ] Hồ sơ phân biệt U6 với U7, nêu cách dừng sau gián đoạn và không tự quay lui khi có dữ liệu mới.
- [ ] Cùng mã thao tác/cùng đích trả kết quả đã xác minh; cùng mã/khác đích bị từ chối; xung đột revision không cam kết mù.
- [ ] Thiếu bằng chứng sở hữu dẫn tới dừng xác minh, không suy danh sách tài nguyên từ tên gần giống.
- [ ] Biên nhận gỡ xác nhận CLI của đúng bản cài không còn hoạt động, các vùng dữ liệu giữ lại đạt và thông tin đăng nhập ngoài không đổi.
- [ ] Sản phẩm nộp chỉ gồm đặc tả và kết quả giả định; không có thao tác cài, migration, chạy CLI, gỡ hay dọn dữ liệu trên máy thật.

## Kết luận

Một quy trình cài đặt, nâng cấp và gỡ bỏ đáng tin cậy phải có phạm vi sở hữu, điều kiện vào, bằng chứng đầu ra và đường dừng an toàn. Tách runtime khỏi dữ liệu giúp thay thế chương trình mà không coi tài sản người dùng là phần dư của bản cài. Tách phiên bản ứng dụng khỏi schema giúp nhận ra giới hạn quay lui. Hồ sơ trạng thái nhất quán giúp lần xử lý tiếp theo biết phải tiếp tục, giữ bản cũ hay dừng để phục hồi.

Với Bàn Giấy, tiêu chí hoàn tất không phải “một công cụ đã kết thúc”, mà là **đúng bản cài đạt trạng thái đã công bố và dữ liệu người dùng vẫn được bảo vệ theo hợp đồng**.

## Tài liệu tham khảo

- [PyPA — Recording installed projects](https://packaging.python.org/en/latest/specifications/recording-installed-packages/): Tra cứu `.dist-info`, `RECORD`, `INSTALLER` và giới hạn nâng cấp/gỡ khi thiếu hồ sơ tệp.
- [PyPA — Entry points specification](https://packaging.python.org/en/latest/specifications/entry-points/#use-for-scripts): Tra cứu `console_scripts`, wrapper và ranh giới với việc thiết lập `PATH`.
- [PyPA — Externally Managed Environments](https://packaging.python.org/en/latest/specifications/externally-managed-environments/): Tra cứu dấu `EXTERNALLY-MANAGED` và cách phân định môi trường do công cụ khác quản lý.
- [PyPA — Version specifiers](https://packaging.python.org/en/latest/specifications/version-specifiers/): Tra cứu thứ tự phiên bản, tiền phát hành và điều kiện chọn phiên bản.
- [Python 3.12 — venv](https://docs.python.org/3.12/library/venv.html): Tra cứu tính tách biệt, khả năng tái tạo và giới hạn di chuyển môi trường ảo.
- [pip — pip uninstall](https://pip.pypa.io/en/stable/cli/pip_uninstall/#description): Tra cứu phạm vi gỡ và các trường hợp công cụ không có đủ metadata để gỡ đầy đủ.
