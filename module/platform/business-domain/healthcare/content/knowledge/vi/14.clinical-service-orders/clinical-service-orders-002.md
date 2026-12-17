# Phân biệt yêu cầu dịch vụ, phiếu chỉ định và lần thực hiện

> **Trọng tâm bài học:** Phân biệt nhu cầu được phép trong yêu cầu dịch vụ, nội dung được xác nhận trên phiếu và công việc được ghi nhận ở từng lần thực hiện. **Nguyên tắc cốt lõi:** Dùng mã, phiên bản và liên kết riêng để truy vết phạm vi; không suy số dịch vụ hay số tiền phải trả từ số phiếu, số lần xử lý hoặc số phiên bản kết quả.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân loại đúng yêu cầu dịch vụ, phiếu chỉ định, lần thực hiện, kết quả và dòng phí trong một luồng từ lịch hẹn đến đối soát.
2. Biểu diễn quan hệ phiếu–yêu cầu 1:n và yêu cầu–lần thực hiện n:m theo chính sách giả lập, giữ được phạm vi đáp ứng của từng liên kết.
3. Thiết kế quy tắc mã/phiên bản, chia/ghép, hủy và kiểm tra xung đột mà không xóa bằng chứng đã xảy ra hoặc tự mở rộng quyền thực hiện.
4. Đối chiếu đúng nghĩa vụ 600.000 đồng với phần người bệnh 240.000 đồng, bên chi trả 360.000 đồng và chứng từ tạm thu/hoàn trong ca mẫu.
5. Viết tiêu chí nghiệm thu cho in lại, gửi lại sự kiện, sửa kết quả, hành động vượt quyền và truy vết hai chiều giữa yêu cầu–kết quả–phí.

Trong vận hành cơ sở y tế, câu nói “đã có chỉ định” có thể được dùng cho nhiều việc: đã nhập nhu cầu, đã được người có thẩm quyền xác nhận, đã in một phiếu, hoặc đơn vị nhận đã bắt đầu xử lý. Nếu hệ thống dùng một mã và một trạng thái cho tất cả những việc đó, người tiếp nhận, đơn vị thực hiện và thu ngân có thể hiểu khác nhau dù cùng nhìn một màn hình.

Bài này phân biệt ba đối tượng nghiệp vụ: **yêu cầu dịch vụ**, **phiếu chỉ định** và **lần thực hiện**. Các khái niệm BA nền tảng như thực thể, quan hệ, trạng thái và phân quyền được sử dụng trực tiếp, không trình bày lại từ đầu. Trọng tâm là đường đi vận hành từ lịch hẹn, tiếp nhận và lượt đến giao việc, kết quả và đối soát tiền.

> Phạm vi: toàn bộ mã, đơn vị, giá và tình huống dưới đây là giả lập. Quyết định chuyên môn và kế hoạch chuyên môn đã được người có thẩm quyền cung cấp là **đầu vào** của quy trình. Bài không hướng dẫn lựa chọn dịch vụ để chẩn đoán, điều trị, kê thuốc hoặc thực hiện thao tác chuyên môn.

## 1. Ba câu hỏi khác nhau cần ba loại đối tượng

| Đối tượng | Câu hỏi nó trả lời | Dữ liệu cốt lõi | Điều không thể suy ra chỉ từ sự tồn tại của nó |
|---|---|---|---|
| Yêu cầu dịch vụ | Đang đề nghị hoặc đã được phép cung cấp dịch vụ nào, cho ai, trong phạm vi nào? | Mã yêu cầu, người bệnh, lượt liên quan, mã và phiên bản dịch vụ, phạm vi/số lượng, nguồn yêu cầu, người xác nhận, trạng thái | Chưa chứng minh đã thực hiện, đã có kết quả hoặc đã được bên chi trả chấp nhận |
| Phiếu chỉ định | Những yêu cầu nào được tập hợp và xác nhận trong chứng từ nào, tại phiên bản nào? | Mã phiếu, phiên bản, các dòng tham chiếu yêu cầu, người ký/xác nhận, thời điểm hiệu lực, thông tin sửa đổi hoặc hủy | Một bản in không chứng minh có thêm yêu cầu, thêm lần thực hiện hoặc thêm khoản thu |
| Lần thực hiện | Một đơn vị đã nhận và xử lý phần việc nào, vào lần nào, dựa trên yêu cầu có hiệu lực nào? | Mã lần thực hiện, đơn vị nhận, các liên kết đáp ứng yêu cầu, thời điểm, trạng thái, người cập nhật, bằng chứng hoàn thành | Một lần thực hiện không mặc nhiên tương ứng một yêu cầu, một kết quả hay một đơn vị tính phí |

### 1.1. Yêu cầu dịch vụ: ý định và phạm vi được phép

Trong mô hình của bài, một **yêu cầu dịch vụ** là một dòng nhu cầu có định danh riêng, liên quan đến một người bệnh và một dịch vụ theo danh mục. Nó có thể đi qua các bước nháp, chờ xác nhận, có hiệu lực, đáp ứng một phần, hoàn tất hoặc hủy.

“Có nhu cầu” và “được phép thực hiện” là hai tình trạng khác nhau. Một yêu cầu mới nhập chưa chắc đã đủ thẩm quyền, đủ dữ liệu hay đủ điều kiện vận hành để chuyển sang hàng đợi thực hiện. Việc nào cần xác nhận, ai được xác nhận và điều kiện hiệu lực phải được chủ quy trình quy định, không suy từ tên nút “Lưu”.

Một màn hình có thể nhập cả gói dịch vụ, nhưng cần xác định rõ đó là một yêu cầu tổng có các dòng con hay nhiều yêu cầu riêng cùng mã nhóm. Không dùng đồng thời hai cách đếm mà không công bố quy tắc. Trong ca giả lập ở phần 5, **mỗi yêu cầu là một dịch vụ, số lượng yêu cầu bằng 1 đơn vị dịch vụ**; phiếu gom nhiều yêu cầu.

### 1.2. Phiếu chỉ định: chứng từ có nội dung và phiên bản

Trong bài này, **phiếu chỉ định** là chứng từ điện tử tập hợp các yêu cầu và dấu xác nhận tương ứng. Nội dung của một phiên bản đã phát hành là ảnh chụp nghiệp vụ tại thời điểm đó: mã yêu cầu, phiên bản yêu cầu được viện dẫn và phạm vi hiệu lực đều phải truy được.

Cần tách:

- **Mã phiếu logic**: nhận diện cùng một phiếu qua lịch sử, ví dụ `PCD-501`.
- **Phiên bản phiếu**: nội dung cụ thể đã phát hành, ví dụ `PCD-501@v1` và `PCD-501@v2`.
- **Bản thể hiện/bản in**: PDF, trang giấy hoặc lượt in của một phiên bản, ví dụ `PRINT-901` in từ `PCD-501@v1`.

In lại do mất giấy chỉ tạo thêm sự kiện in hoặc bản thể hiện. Nó không tạo một yêu cầu mới và không tự khôi phục hiệu lực của một yêu cầu đã hủy. Bản in cũ cần mang thông tin nhận diện phiên bản và khả năng kiểm tra trạng thái hiện hành theo chính sách truy cập của cơ sở.

Tên gọi ngoài thực tế có thể khác. Có hệ thống dùng chính một bản ghi yêu cầu đã xác nhận làm “phiếu”, không có thực thể chứng từ riêng. BA không cần ép hệ thống đó sinh thêm tầng chỉ để giống sơ đồ trong bài. Điều bắt buộc là nhận diện được **nội dung được phép**, **bằng chứng xác nhận**, **phiên bản** và **lịch sử thực hiện**, dù chúng được lưu bằng cấu trúc nào.

### 1.3. Lần thực hiện: một lần tiếp nhận và xử lý phạm vi công việc

**Lần thực hiện** là đối tượng vận hành để theo dõi một lần xử lý đã được lập kế hoạch hoặc đã xảy ra. Bản ghi được tạo để đặt kế hoạch chưa chứng minh công việc đã bắt đầu. Vì vậy, báo cáo phải phân biệt:

- Số lần dự kiến hoặc đã xếp hàng.
- Số lần đã bắt đầu thực tế.
- Số lần đã hoàn tất.
- Số lần bị dừng sau khi bắt đầu.
- Số bản ghi bị hủy trước khi bắt đầu.

Trong bài, `TH-204` có thể là mã lần thực hiện dự kiến nhưng bị hủy trước khi bắt đầu. Nó vẫn tồn tại để truy vết, nhưng không được tính là một lần đã thực hiện thực tế. Những trạng thái này là quy ước nội bộ cho ca giả lập, không phải bộ mã chuẩn dùng chung cho mọi cơ sở.

## 2. Đặt ba đối tượng vào đúng bối cảnh

Những đối tượng lân cận giải quyết các việc khác nhau:

| Đối tượng lân cận | Vai trò vận hành | Ranh giới cần giữ |
|---|---|---|
| Hồ sơ định danh người bệnh | Xác định chủ thể và các liên kết hồ sơ | Một hồ sơ có thể có nhiều lượt, nhiều yêu cầu; không dùng mã phiếu thay mã người bệnh |
| Lịch hẹn | Đặt chỗ, thời gian và nguồn lực dự kiến | Hai lịch trùng không chứng minh có hai nhu cầu được phép hoặc hai dịch vụ tính phí |
| Lượt tiếp nhận/lượt phục vụ | Gom bối cảnh người bệnh đến cơ sở theo quy tắc của cơ sở | Chuyển đơn vị thực hiện trong cùng lượt không nhất thiết mở một lượt tiếp nhận mới |
| Kết quả/báo cáo kết quả | Ghi nhận đầu ra, trạng thái phát hành và phiên bản đầu ra | Có bản kết quả sửa đổi hoặc in lại không chứng minh đã phát sinh thêm công việc tính phí |
| Dòng phí, chứng từ thu, khoản hoàn | Ghi nhận giá trị phải trả, đã thu, đã hoàn và bên chịu trách nhiệm | Không lấy số phiếu, số trang in hay số tệp kết quả làm số lượng dịch vụ tính phí |

Khi phát hiện hai hồ sơ có khả năng trùng, không được tự ghép phiếu hoặc lần thực hiện chỉ vì cùng tên. Quy trình xác minh định danh phải do người có quyền xử lý. Sau khi liên kết hay hợp nhất hồ sơ được phê duyệt, vẫn phải giữ các mã nguồn và lịch sử để truy được yêu cầu, chứng từ, kết quả và nghĩa vụ tiền đã phát sinh.

Đối chiếu với một chuẩn trao đổi giúp kiểm tra ranh giới, không thay thế việc định nghĩa mô hình nội bộ. Trong FHIR R4, `ServiceRequest` thể hiện yêu cầu; `Task` có thể theo dõi công việc đáp ứng yêu cầu. Một `ServiceRequest` yêu cầu một dịch vụ; nhiều dịch vụ được mô tả bằng nhiều tài nguyên yêu cầu có thể liên kết với nhau. Vì vậy, không ánh xạ một phiếu nhiều dòng thành một yêu cầu đơn chỉ vì giao diện trình bày trên một trang. [HL7 FHIR R4: ServiceRequest](https://hl7.org/fhir/R4/servicerequest.html)

## 3. Quan hệ không mặc định là một-một

### 3.1. Phiếu và yêu cầu

**Chính sách giả lập của bài:** một phiên bản phiếu có ít nhất một dòng; mỗi dòng tham chiếu đúng một phiên bản yêu cầu. Một yêu cầu tại một thời điểm chỉ có một liên kết xác nhận đang có hiệu lực trong quy trình này. Khi phát hành sửa đổi, hệ thống chỉ rõ phiên bản thay thế hoặc bổ sung và phạm vi hiệu lực, không để hai phiên bản vô tình cấp hai lần quyền cho cùng một nhu cầu.

Theo chính sách đó:

- Ở góc nhìn hiện hành, một phiếu có thể gom nhiều yêu cầu: **1:n**.
- Ở góc nhìn lịch sử, một yêu cầu có thể được viện dẫn trong nhiều phiên bản phiếu, nhưng các lần viện dẫn đó không tạo nhiều yêu cầu.
- Phiếu sửa đổi có thể giữ các yêu cầu không thay đổi và đánh dấu yêu cầu bị hủy. Không cần nhân bản các yêu cầu còn hiệu lực.

Một cơ sở khác có thể cho phép nhiều chứng từ bổ sung độc lập cho cùng một yêu cầu. Nếu có, cần định nghĩa vai trò từng chứng từ, điều kiện kết hợp và cách tính hiệu lực. Không áp dụng quy tắc “một phiếu hiện hành” trong bài như một quy định chung của ngành.

### 3.2. Yêu cầu và lần thực hiện

Ba kiểu quan hệ vận hành cần xem xét:

| Kiểu quan hệ | Ví dụ trừu tượng | Điều kiện dữ liệu |
|---|---|---|
| Một yêu cầu, một lần thực hiện | Một phạm vi được xử lý và hoàn tất trong một lần | Có liên kết từ lần thực hiện tới đúng yêu cầu và phiên bản cho phép |
| Một yêu cầu, nhiều lần thực hiện | Cùng phạm vi được chia thành các phần xử lý, hoặc có lần chưa hoàn tất và lần tiếp theo | Có mã phần việc hoặc loại lần; quy tắc cộng dồn phạm vi, hoàn tất và thu phí được công bố |
| Nhiều yêu cầu, một lần thực hiện dùng chung | Cơ sở cho phép một lần xử lý chung phục vụ nhiều yêu cầu đã được xác nhận | Có liên kết riêng tới từng yêu cầu, phạm vi đáp ứng riêng và phê duyệt phù hợp |

Nếu hệ thống cho phép cả chia và xử lý chung, quan hệ tổng quát là **n:m**, được biểu diễn bằng đối tượng liên kết đáp ứng. Không nhét duy nhất `request_id` vào lần thực hiện rồi bỏ mất yêu cầu thứ hai. Cũng không thêm một bản sao giả của lần thực hiện chỉ để đủ khóa ngoại.

Các từ “chia” và “ghép” trong bài chỉ nói về **tổ chức và ghi nhận vận hành**. Việc có thể xử lý chung hay phải tách riêng là đầu vào đã được người có thẩm quyền xác nhận theo quy trình của cơ sở. Hệ thống BA không tự quyết định tính phù hợp chuyên môn. Trong ca này, chỉ liên kết công việc thuộc cùng người bệnh và cùng lượt; không ghép xuyên người bệnh.

### 3.3. Mô hình liên kết tối thiểu

```mermaid
flowchart LR
    L["Lượt phục vụ"] --> Y["Yêu cầu có mã riêng"]
    Y --> YV["Các phiên bản yêu cầu"]
    P["Phiếu có mã riêng"] --> PV["Các phiên bản phiếu"]
    PV --> D["Dòng phiếu: tham chiếu phiên bản yêu cầu"]
    D --> YV
    YV --> A["Liên kết đáp ứng: phạm vi, vai trò, hiệu lực"]
    T["Lần thực hiện có mã riêng"] --> A
    T --> K["Liên kết đầu ra"]
    K --> R["Kết quả có mã và phiên bản riêng"]
    A --> B["Căn cứ đối soát dòng phí"]
```

Sơ đồ thể hiện đường truy vết, không khẳng định mọi liên kết đều bắt buộc ở mọi trạng thái. Yêu cầu chưa nhận xử lý có thể chưa có lần thực hiện; lần bị hủy trước khi bắt đầu không có đầu ra hoàn tất. Khi quan hệ đầu ra cũng là n:m, đối tượng liên kết đầu ra phải giữ được yêu cầu/phạm vi tương ứng, thay vì chỉ giữ một đường dẫn tệp.

## 4. Mã riêng, phiên bản riêng và trạng thái riêng

### 4.1. Không lấy một mã đại diện cho mọi lớp

| Lớp | Mã ví dụ | Thứ làm thay đổi phiên bản | Thứ không tạo một đối tượng nghiệp vụ mới |
|---|---|---|---|
| Yêu cầu | `YC-101` | Thay đổi phạm vi có phê duyệt, hủy hoặc thay đổi dữ liệu được quản lý phiên bản | In lại phiếu đang chứa yêu cầu |
| Phiếu | `PCD-501` | Phát hành nội dung sửa đổi đã được xác nhận | Tạo PDF hoặc in thêm cùng phiên bản |
| Lần thực hiện | `TH-201` | Cập nhật trạng thái/thông tin của cùng một lần phải lưu lịch sử theo thiết kế | Gửi lại cùng một sự kiện hoàn tất do lỗi mạng |
| Kết quả | `KQ-701` | Phát hành sửa đổi nội dung được duyệt | Tải lại, gửi lại hoặc in lại cùng phiên bản |
| Sự kiện in | `PRINT-901` | Mỗi lần in là sự kiện riêng | Không làm tăng số yêu cầu hay số dịch vụ được tính phí |

`YC-101@v1` là phiên bản của cùng `YC-101`, không phải một nhu cầu thứ hai. `TH-202` chỉ được tạo khi thật sự có một lần xử lý độc lập theo quy tắc của cơ sở, không phải do hệ thống nhận lại thông điệp `TH-201`.

Nếu sửa sai định danh ảnh hưởng tới người bệnh/lượt, quy trình phải xác minh tác động, quyền sửa và các liên kết phía sau trước khi áp dụng. Không cho phép sửa trực tiếp mã người bệnh trên một phiếu đã phát hành để “chuyển toàn bộ lịch sử” sang người khác mà không có quy trình sửa sai và lưu vết.

### 4.2. Các chiều trạng thái không thay thế nhau

- **Hiệu lực yêu cầu**: nháp, có hiệu lực, tạm giữ, hủy hoặc được thay thế.
- **Mức đáp ứng yêu cầu**: chưa đáp ứng, đáp ứng một phần, hoàn tất; được tổng hợp từ phạm vi thực hiện hợp lệ.
- **Chứng từ phiếu**: nháp, đã phát hành, có sửa đổi hoặc hết hiệu lực theo phạm vi.
- **Lần thực hiện**: dự kiến, đã nhận, đang xử lý, hoàn tất, dừng hoặc hủy trước khi bắt đầu.
- **Đầu ra**: chưa phát hành, đã phát hành, sửa đổi hoặc thu hồi theo chính sách.
- **Tài chính**: dự tính, đủ căn cứ tính phí, đã lập chứng từ, đã thu một phần/đủ, chờ hoàn hoặc đã hoàn.

Đây là những chiều mô tả, không phải danh sách trạng thái bắt buộc phải triển khai nguyên dạng. Nếu hệ thống dùng một trường trạng thái, cần làm rõ trường đó quản lý chiều nào và các chiều còn lại được biểu diễn ở đâu.

Ví dụ, “phiếu đã phát hành” không có nghĩa mọi dòng đã thực hiện; “lần thực hiện hoàn tất” không có nghĩa kết quả đã được phép phát hành; “đã thu tiền” không tự xác nhận quyền thực hiện. Cách xử lý điều kiện thanh toán, công nợ hoặc trường hợp ngoại lệ do cơ sở quy định riêng.

Không nên đồng nhất mọi lần xử lý nội bộ với tài nguyên FHIR `Procedure`. Tài liệu FHIR phân biệt sự kiện thực hiện với bước công việc `Task`, và không phải mọi quy trình tạo đầu ra đều cần một bản ghi `Procedure` riêng. Việc ánh xạ cần theo ngữ nghĩa và hồ sơ tích hợp đã chọn. [HL7 FHIR R4: Procedure](https://hl7.org/fhir/R4/procedure.html)

## 5. Sản phẩm mẫu: bốn yêu cầu, chia lần, xử lý chung và hủy

### 5.1. Dữ kiện và chính sách được chọn

Cơ sở giả lập `CS-SIM-01` tiếp nhận người bệnh `NB-SIM-042` theo lịch `LH-300`, mở lượt `LUOT-042`. Các mã danh mục `DV-A` đến `DV-D` chỉ là nhãn vận hành, không mang ý nghĩa lựa chọn chuyên môn.

Người có thẩm quyền đã xác nhận bốn yêu cầu, mỗi yêu cầu số lượng 1 đơn vị dịch vụ:

| Yêu cầu đang có hiệu lực ban đầu | Dịch vụ/phiên bản danh mục | Đơn giá giả lập | Phần người bệnh | Phần bên chi trả |
|---|---|---:|---:|---:|
| `YC-101@v1` | `DV-A@2026-01` | 300.000 đồng | 120.000 đồng | 180.000 đồng |
| `YC-102@v1` | `DV-B@2026-01` | 180.000 đồng | 72.000 đồng | 108.000 đồng |
| `YC-103@v1` | `DV-C@2026-01` | 120.000 đồng | 48.000 đồng | 72.000 đồng |
| `YC-104@v1` | `DV-D@2026-01` | 200.000 đồng | 200.000 đồng | 0 đồng |
| **Tổng dự tính ban đầu** | | **800.000 đồng** | **440.000 đồng** | **360.000 đồng** |

Các giả định bắt buộc của ca:

1. Một phiên bản phiếu được phát hành có thể chứa nhiều yêu cầu. `PCD-501@v1` chứa bốn yêu cầu trên, lưu đúng phiên bản yêu cầu và danh mục lúc xác nhận.
2. Đơn vị nhận đã được phép chia phạm vi `YC-101` thành hai phần vận hành `A1`, `A2`. Cả hai phần phải hoàn tất thì yêu cầu mới hoàn tất; hai phần cộng lại vẫn là **1 đơn vị dịch vụ DV-A**.
3. Đơn vị nhận đã được phép xử lý chung `YC-102` và `YC-103` trong một lần. Việc này không gộp hai yêu cầu thành một dịch vụ và không thay đổi đơn giá của từng yêu cầu.
4. Phí chỉ đủ căn cứ ghi nhận khi toàn bộ phạm vi dịch vụ tương ứng hoàn tất và được xác nhận theo chính sách ca. Chia lần không có phụ phí. Xử lý chung không tự giảm giá. Không có phí in, phí cấp lại hoặc phí hủy trong ca này.
5. Người bệnh tạm nộp 440.000 đồng; đây là **tạm thu**, không phải bằng chứng cả bốn dịch vụ đã hoàn tất. Bên chi trả chưa chuyển tiền.
6. Phân bổ 40%/60% cho A, B, C và 100% người bệnh cho D là điều khoản mô phỏng đã thống nhất cho ca. Không coi đây là tỷ lệ bảo hiểm áp dụng trong thực tế.

### 5.2. Các bản ghi lần thực hiện

| Lần thực hiện | Liên kết đáp ứng | Phạm vi được giao | Trạng thái cuối ca | Tác động tới số lượng tính phí |
|---|---|---|---|---|
| `TH-201` | `YC-101@v1` | Phần `A1` | Hoàn tất | Chưa tự tạo thêm 1 đơn vị DV-A |
| `TH-202` | `YC-101@v1` | Phần `A2` | Hoàn tất | Kết hợp với A1 đủ điều kiện cho tổng 1 đơn vị DV-A |
| `TH-203` | Hai liên kết riêng: `YC-102@v1`, `YC-103@v1` | Toàn bộ B và toàn bộ C | Hoàn tất | Đối soát riêng 1 đơn vị DV-B và 1 đơn vị DV-C |
| `TH-204` | `YC-104@v1` | Phạm vi D dự kiến | Hủy trước khi bắt đầu | 0 đơn vị đủ căn cứ thu trong ca |

Đối tượng liên kết của `TH-203` phải có hai dòng, chẳng hạn `LK-203-B` và `LK-203-C`. Mỗi dòng cho biết yêu cầu, phạm vi và kết quả xác nhận đáp ứng riêng. Một trong hai yêu cầu có vướng mắc không được tự làm yêu cầu còn lại thành hoàn tất hoặc hủy.

### 5.3. Trình tự xử lý và bằng chứng

**Bước 1. Phát hành và bàn giao.** Người có quyền phát hành `PCD-501@v1`. Đơn vị nhận kiểm tra đúng người bệnh, lượt, phiên bản và phạm vi có hiệu lực. Tiếp nhận phiếu chỉ là xác nhận nhận việc, chưa phải xác nhận đã hoàn tất dịch vụ.

**Bước 2. In lại không tạo nhu cầu mới.** Nhân viên được phép in `PCD-501@v1` hai lần, sinh `PRINT-901` và `PRINT-902`. Cả hai cùng trỏ về một phiên bản phiếu và cùng bốn yêu cầu. Hệ thống không thêm dòng thu nào do hai lần in này.

**Bước 3. Chia và xử lý chung theo phê duyệt.** Tạo `TH-201`, `TH-202`, `TH-203` cùng các liên kết trong bảng. `TH-204` được tạo để dự kiến xử lý D, nhưng chưa bắt đầu. Lý do chia/ghép, người phê duyệt và phiên bản kế hoạch được lưu; bài không suy diễn cách thực hiện chuyên môn từ các nhãn A1, A2.

**Bước 4. Hủy một yêu cầu trước khi bắt đầu.** Người có quyền chấp thuận hủy `YC-104`, tạo `YC-104@v2` với trạng thái hủy và lý do vận hành giả lập “người yêu cầu rút dịch vụ trước khi xử lý”. Đơn vị nhận xác nhận `TH-204` chưa bắt đầu và loại khỏi hàng đợi. Hệ thống phát hành phụ lục sửa đổi `PCD-501@v2`, giữ dòng D cùng dấu hủy và liên kết đến quyết định hủy.

Phiên bản v2 giữ A, B, C tham chiếu các phiên bản yêu cầu v1 không thay đổi. Nó không tạo thêm quyền thực hiện hay dịch vụ mới cho A, B, C. Chứng từ v1 được giữ làm lịch sử; bản in v1 không còn là căn cứ độc lập để thực hiện D. Cần có cơ chế thông báo và xác nhận nhận hủy; nếu đơn vị thực hiện chưa xác nhận được trạng thái, chuyển xử lý ngoại lệ thay vì tuyên bố đã dừng thành công.

**Bước 5. Xác nhận đáp ứng.** `TH-201` hoàn tất A1 làm `YC-101` mới đáp ứng một phần. Khi `TH-202` hoàn tất A2, tổng phạm vi mới đủ A1 và A2, không trùng phần việc. `TH-203` hoàn tất và có bằng chứng đáp ứng riêng B, C. Lịch sử các lần thực hiện lưu căn cứ xác nhận `PCD-501@v1` và các yêu cầu v1; khi tra cứu cũng thấy quyết định sửa đổi/hủy về sau, không ghi đè chứng cứ tại thời điểm tiếp nhận.

**Bước 6. Phát hành đầu ra.** Trong ca, `KQ-701@v1` liên kết với `YC-101`, `TH-201` và `TH-202`. `KQ-702@v1` chứa các phần đầu ra B, C, mỗi phần giữ liên kết với yêu cầu tương ứng và `TH-203`. Không có kết quả hoàn tất cho D.

Giả sử sửa lỗi tên đơn vị phát hành trên `KQ-701`, người có quyền phát hành `KQ-701@v2` thay thế v1 theo quy trình sửa đổi. Đây là sửa thông tin báo cáo, không có công việc dịch vụ mới; không thêm lần thực hiện và không thu lại phí A. Bản v1 vẫn được lưu như phiên bản bị thay thế, có dấu nhận biết và quyền truy cập lịch sử phù hợp.

FHIR `DiagnosticReport` tách thông tin báo cáo khỏi yêu cầu và có thể liên kết tới yêu cầu cùng các dữ liệu đầu ra liên quan. Điều này hỗ trợ việc không đồng nhất số báo cáo với số yêu cầu hay số lần xử lý nội bộ. Tên tài nguyên không phải quy tắc đếm phí của cơ sở. [HL7 FHIR R4: DiagnosticReport](https://hl7.org/fhir/R4/diagnosticreport.html)

### 5.4. Cuối ca phải đếm được gì?

| Chỉ số | Giá trị cuối ca | Cách hiểu |
|---|---:|---|
| Yêu cầu có mã logic | 4 | A, B, C, D vẫn còn trong lịch sử |
| Yêu cầu hoàn tất | 3 | A, B, C |
| Yêu cầu hủy | 1 | D, không xóa vật lý |
| Phiếu có mã logic | 1 | `PCD-501` |
| Phiên bản phiếu đã phát hành | 2 | v1 ban đầu và v2 ghi nhận sửa đổi/hủy |
| Bản ghi lần thực hiện đã lập | 4 | Bao gồm `TH-204` bị hủy trước khi bắt đầu |
| Lần thực hiện thực tế hoàn tất | 3 | `TH-201`, `TH-202`, `TH-203` |
| Kết quả có mã logic | 2 | `KQ-701`, `KQ-702` |
| Phiên bản kết quả đã phát hành | 3 | 701 v1, 701 v2 và 702 v1 |
| Đơn vị dịch vụ đủ căn cứ tính phí | 3 | Mỗi dịch vụ A, B, C một đơn vị; D bằng 0 |

Trong ca, tổng ba lần hoàn tất tình cờ bằng ba đơn vị dịch vụ tính phí. Đây không phải quan hệ một-một: riêng A đã có hai lần, còn B và C dùng chung một lần. Nếu chỉ nhìn tổng, lỗi mô hình có thể bị che khuất.

### 5.5. Các lựa chọn thiết kế và sản phẩm bàn giao

Bộ đầu ra của ca gồm bảng yêu cầu/danh mục ở 5.1, bảng liên kết đáp ứng ở 5.2, lịch sử có hiệu lực ở 5.3, báo cáo đếm ở 5.4, bảng đối soát tại 6.2 và bộ tiêu chí dưới đây. Các bảng có chung mã tham chiếu nên người rà soát có thể lần từ một nghĩa vụ phí về đúng yêu cầu, phần việc, căn cứ xác nhận và đầu ra, thay vì chỉ nhìn các tổng khớp nhau.

| Điểm thiết kế | Lựa chọn trong sản phẩm | Vì sao và cách kiểm chứng |
|---|---|---|
| Tách danh tính khỏi phiên bản và bản in | `PCD-501` có v1/v2; `PRINT-901`, `PRINT-902` cùng thuộc v1 | Giữ nguyên bằng chứng từng lần phát hành mà không nhân nhu cầu. Từ bản in truy được phiên bản nguồn và trạng thái hiện hành của từng dòng. |
| Giữ liên kết đáp ứng theo phạm vi | A có hai phần A1/A2; `TH-203` có hai liên kết B/C | Cho phép chia và xử lý chung mà không giả tạo yêu cầu hay lần thực hiện. Đếm tập phần việc hợp lệ của A, không đếm số thông điệp hoàn tất; kiểm tra B/C riêng. |
| Tách hiệu lực hiện hành khỏi lịch sử | D có quyết định hủy v2, còn v1 và `TH-204` được giữ | Chặn thực hiện bằng bản in cũ nhưng vẫn giải thích được vì sao đã từng xếp hàng. Kiểm tra xác nhận của đơn vị nhận trước khi kết luận dừng thành công. |
| Tách nghĩa vụ khỏi tiền chuyển thực tế | A/B/C đủ căn cứ 600.000; thu ròng NB 240.000; còn phải thu 360.000 | Tránh báo thu đủ khi bên chi trả chưa chuyển tiền. Đối chiếu chứng từ hoàn thành công 200.000 với tạm thu 440.000, không chỉ nhìn trạng thái “đã duyệt hoàn”. |

### 5.6. Tiêu chí nghiệm thu Given–When–Then

| Mã | Given — điều kiện đầu vào | When — sự kiện | Then — đầu ra phải quan sát được |
|---|---|---|---|
| AC-01 | Bốn yêu cầu v1 được xác nhận, `PCD-501@v1` đã phát hành | Người có quyền in hai bản | Có hai sự kiện in tham chiếu v1; vẫn bốn yêu cầu, một phiếu logic và dự tính 800.000 đồng. Không tự sinh lần thực hiện hoặc phí in. |
| AC-02 | A cần đủ A1+A2, không có phụ phí chia lần | A1 hoàn tất rồi A2 hoàn tất; sự kiện A2 được gửi lại với cùng mã và nội dung | Sau A1, A chỉ đáp ứng một phần; sau A2, A hoàn tất một đơn vị DV-A, giá trị 300.000 đồng. Thông điệp lặp không tạo phần việc, lần hay phí mới. |
| AC-03 | `TH-203` đã được phép đáp ứng B và C bằng hai liên kết | Cả hai phạm vi được xác nhận hoàn tất | Giữ hai yêu cầu và hai căn cứ phí độc lập 180.000/120.000 đồng, dù chỉ có một lần xử lý. Không tự chuyển thành giá gói. |
| AC-04 | D chưa bắt đầu; hủy có phê duyệt và đơn vị nhận đã xác nhận loại khỏi hàng đợi | Phát hành `YC-104@v2`, `PCD-501@v2`; sau đó có người dùng bản in v1 để bắt đầu D | D bị chặn ở luồng thông thường, `TH-204` không tính là lần đã thực hiện; lịch sử v1/v2 và lần từ chối còn truy được. D có 0 đơn vị tính phí trong ca. |
| AC-05 | `KQ-701@v1` đã phát hành, không có dịch vụ mới | Sửa tên đơn vị bằng v2 và tiếp nhận dùng tài khoản không có quyền thử sửa phạm vi yêu cầu | V2 giữ liên kết cũ, v1 được đánh dấu bị thay thế; không tăng phí. Hành động vượt quyền bị từ chối và lưu sự kiện theo chính sách, không sửa yêu cầu. |
| AC-06 | A/B/C hoàn tất; NB đã tạm nộp 440.000; bên chi trả chấp nhận nhưng chưa trả | Hoàn D 200.000 có bằng chứng chi thành công và khóa đối soát | Nghĩa vụ 600.000 = NB 240.000 + bên chi trả 360.000; thu ròng NB 240.000 và phải thu bên chi trả 360.000. Không hiển thị “đã thu đủ 600.000”. |

**Nhánh ngoại lệ của AC-04:** Nếu đơn vị nhận chưa xác nhận hoặc báo đã bắt đầu D trước khi tiếp nhận hủy, dữ kiện “chưa bắt đầu” không còn được chứng minh. Hồ sơ chuyển trạng thái chờ xác minh, giao điều phối đối chiếu thời điểm/sự kiện và người có quyền quyết định phần dừng theo quy trình; tài chính chờ căn cứ để xác định điều chỉnh. Không áp dụng máy móc mức 0 đồng và hoàn 200.000 của nhánh chính, không ghi lùi thời điểm hoặc xóa phần đã xảy ra. Nếu hoàn tiền thất bại ở AC-06, giữ khoản chờ hoàn và tiền thực giữ của NB 440.000, chưa báo thu ròng NB còn 240.000.

## 6. Tài chính: tính theo căn cứ dịch vụ, không theo tờ giấy

### 6.1. Khóa căn cứ tính phí

Một căn cứ phí cần nhận diện ít nhất:

- Yêu cầu và đơn vị dịch vụ được tính theo chính sách.
- Phiên bản danh mục, đơn giá và quy tắc phân bổ áp dụng.
- Phạm vi thực hiện đã đủ điều kiện, gồm các liên kết đáp ứng chứng minh điều đó.
- Trạng thái loại trừ: bị hủy, bị thay thế, trùng hoặc chưa đủ căn cứ.
- Các dòng điều chỉnh và chứng từ thu/hoàn liên quan, nếu có.

Trong ca, có thể dùng khóa nghiệp vụ như `YC-101 / don-vi-dich-vu-1 / chinh-sach-phi-SIM-v1` để ngăn ghi nhận trùng một nghĩa vụ phí. Đây chỉ là minh họa cho **cùng căn cứ không được ghi nhận hai lần**, không phải thiết kế khóa chuẩn cho mọi hợp đồng. Các khoản điều chỉnh có mã riêng và liên kết về dòng gốc; không mở đường thu trùng bằng cách đổi phiên bản chính sách trên cùng một nghiệp vụ đã ghi nhận.

Không dùng `PRINT-901`, `KQ-701@v2` hoặc số lượng liên kết đáp ứng làm khóa tự sinh một dòng thu mới. Giá theo gói, theo buổi hoặc theo đơn vị khác phải có quy tắc riêng. Tách lần, làm lại hoặc sửa kết quả không tự quyết định có được thu bổ sung hay không; cần căn cứ hợp đồng, chính sách và phê duyệt. Trong ca này không có thu bổ sung.

### 6.2. Đối soát số giả lập

| Nội dung | Tổng | Người bệnh chịu | Bên chi trả chịu |
|---|---:|---:|---:|
| Dự tính ban đầu A+B+C+D | 800.000 | 440.000 | 360.000 |
| Loại D đã hủy, chưa thực hiện | -200.000 | -200.000 | 0 |
| **Đủ căn cứ sau hoàn tất A+B+C** | **600.000** | **240.000** | **360.000** |

Đơn vị tiền là đồng. Tổng cuối ca:

```text
Giá trị dịch vụ đủ căn cứ = 300.000 + 180.000 + 120.000 = 600.000
Người bệnh chịu          = 120.000 + 72.000 + 48.000   = 240.000
Bên chi trả chịu         = 180.000 + 108.000 + 72.000  = 360.000
Đối chiếu phân bổ        = 240.000 + 360.000           = 600.000

Tạm thu từ người bệnh    = 440.000
Hoàn cho người bệnh     = 200.000
Tiền thu ròng từ NB      = 440.000 - 200.000           = 240.000
```

Giả sử sau đối soát, bên chi trả đã chấp nhận 360.000 đồng nhưng chưa chuyển khoản. Cuối ca có tiền thu ròng 240.000 đồng và khoản phải thu bên chi trả 360.000 đồng; không báo “đã thu đủ 600.000 đồng”. Khoản 200.000 đồng chỉ được báo “đã hoàn” khi có bằng chứng chi hoàn thành công, không phải khi mới duyệt yêu cầu hoàn.

Trong ca, 800.000 đồng ban đầu là **dự tính**, chưa phải hóa đơn cuối cùng đã phát hành. Vì vậy, bước loại D điều chỉnh dự tính và xác định nghĩa vụ hoàn tạm thu. Nếu chứng từ tài chính đã phát hành trước đó, cần luồng điều chỉnh chứng từ phù hợp do bộ phận tài chính xác nhận; không xóa dòng đã phát hành để làm số liệu trông khớp.

## 7. Hủy, dừng và sửa sai phải dựa trên trạng thái thực tế

| Tình huống | Xử lý vận hành | Xử lý tài chính cần xác minh |
|---|---|---|
| Nhập nhầm khi còn nháp, chưa bàn giao | Đánh dấu rút/nhập sai theo chính sách; chưa tạo bằng chứng đã thực hiện | Hủy dự tính hoặc giải phóng giữ chỗ; kiểm tra có tạm thu hay không |
| Phiếu đã phát hành, đơn vị nhận chưa bắt đầu | Gửi yêu cầu hủy; nhận xác nhận dừng hàng đợi; giữ phiên bản cũ và quyết định hủy | Xác định khoản không còn phải trả, hoàn hoặc bù trừ theo quyền được duyệt |
| Hủy đến khi đang xử lý | Phân biệt yêu cầu dừng với dừng đã được xác nhận; ghi phần đã xảy ra và phần còn lại | Không mặc định phí bằng 0 hoặc bằng toàn bộ; chuyển đối soát theo chính sách và bằng chứng |
| Đã hoàn tất nhưng người dùng muốn “hủy” để sửa lỗi hành chính | Dùng quy trình sửa sai/đính chính; bảo toàn sự kiện đã xảy ra | Điều chỉnh riêng nếu có căn cứ, không xóa thực hiện để xóa doanh thu |
| Cùng sự kiện hoàn tất được gửi lại | Nhận diện trùng bằng mã nguồn/sự kiện và đối chiếu nội dung | Không thêm phí, không tăng số lượng vì gửi lại |
| Hai yêu cầu nghi trùng nhưng có hai mã | Tạm đưa vào rà soát theo quyền; xác minh ý định và phạm vi trước khi kết luận | Không thu hai lần chỉ vì có hai mã; cũng không tự bỏ nghĩa vụ hợp lệ chỉ vì cùng mã dịch vụ |

### Cuộc đua giữa hủy và bắt đầu

Ví dụ, hệ thống gửi hủy `YC-104` trong lúc màn hình đơn vị thực hiện còn giữ dữ liệu cũ. Nếu chỉ đổi trạng thái ở màn hình thu ngân, hàng đợi thực hiện vẫn có thể còn việc.

Luồng vận hành cần trả lời được:

1. Khi nhận lệnh bắt đầu, hệ thống kiểm tra hiệu lực hiện hành của yêu cầu nào, phiên bản nào?
2. Nếu trạng thái đã thay đổi kể từ lúc tải màn hình, lệnh được từ chối hay chuyển người có quyền xác minh?
3. Hệ thống đã nhận yêu cầu hủy hay đã xác nhận dừng thành công?
4. Nếu không liên lạc được với đơn vị thực hiện, ai chịu trách nhiệm xử lý và trạng thái chờ được hiển thị ra sao?

Không được cho người bệnh biết “đã hủy và sẽ hoàn toàn bộ” khi chưa xác minh việc đã bắt đầu hay chưa. Cũng không được tự chuyển trạng thái thành hoàn tất để né xung đột.

## 8. Quyền hạn và lưu vết theo từng hành động

Quyền cần áp dụng cho hành động và phạm vi dữ liệu, không chỉ cho menu. Ma trận dưới đây là chính sách giả lập, cần được cơ sở xác nhận trước khi dùng trong một dự án thực tế.

| Vai trò | Được làm trong phạm vi được giao | Không được tự làm |
|---|---|---|
| Nhân viên tiếp nhận | Kiểm tra định danh, liên kết lịch và lượt, nhập dữ liệu hành chính, in bản được phép | Tự tạo hoặc thay đổi quyết định chuyên môn; nhận in lại thành yêu cầu mới |
| Người có thẩm quyền yêu cầu/xác nhận | Xác nhận phạm vi theo phân công; sửa đổi hoặc chấp thuận hủy theo quy trình | Ghi thay bằng chứng thực hiện của đơn vị khác hoặc tự duyệt hoàn tiền ngoài quyền |
| Điều phối đơn vị thực hiện | Nhận việc, đề xuất chia/ghép vận hành và ghi nhận phê duyệt phù hợp | Mở rộng phạm vi yêu cầu để tiện xếp hàng; ghép khác người bệnh |
| Người được giao ghi nhận thực hiện | Cập nhật lần thực hiện và bằng chứng trong phạm vi được giao | Tự sửa phiếu đã phát hành hoặc xóa lần đã xảy ra |
| Thu ngân | Tạm thu, thu, lập đề nghị hoàn và đối chiếu chứng từ theo quyền | Xác nhận thay việc hoàn tất dịch vụ hoặc tự quyết định tỷ lệ bên chi trả |
| Người duyệt tài chính | Duyệt điều chỉnh/hoàn theo hạn mức và bằng chứng | Sửa nội dung yêu cầu để hợp thức hóa khoản thu |
| Kiểm soát/kiểm toán được cấp quyền | Tra cứu lịch sử liên kết và nhật ký theo phạm vi cần thiết | Sửa hoặc xóa lịch sử để làm mất dấu |

Việc một người được kiêm nhiều vai trò có được phép hay không phải có quy tắc, đặc biệt với cặp đề nghị hoàn và duyệt hoàn. Không mặc định tài khoản quản trị ứng dụng có quyền xác nhận nghiệp vụ thay mọi vai trò.

Một sự kiện lưu vết tối thiểu nên cho biết:

- Ai, với vai trò và phạm vi quyền nào, đã thực hiện hành động gì; thành công hay bị từ chối.
- Đối tượng đích, mã và phiên bản trước/sau nếu có thay đổi.
- Thời điểm xảy ra và thời điểm hệ thống ghi nhận; nguồn phát sinh, mã tương quan với hệ thống khác nếu có.
- Lý do và căn cứ phê duyệt cho hủy, chia/ghép, sửa sai hoặc điều chỉnh tiền.
- Liên kết tới việc thông báo, xác nhận nhận việc/nhận hủy và chứng từ có liên quan.

Truy cập, in và xuất dữ liệu cần được ghi theo chính sách kiểm soát truy cập của cơ sở, không chỉ lưu các lần sửa. Hạn chế đưa nội dung người bệnh không cần thiết vào nhật ký; nhật ký cũng cần quyền đọc và bảo vệ riêng.

FHIR `AuditEvent` phục vụ ghi nhận các sự kiện liên quan tới an toàn, truy cập và sử dụng hệ thống. `Provenance` có vai trò khác: thể hiện nguồn gốc và bối cảnh tạo/thay đổi dữ liệu. Chỉ có cột “người sửa cuối” không đủ để thay thế cả lịch sử thay đổi lẫn nhật ký truy cập. [HL7 FHIR R4: AuditEvent](https://hl7.org/fhir/R4/auditevent.html), [HL7 FHIR R4: Provenance](https://hl7.org/fhir/R4/provenance.html).

## 9. Chuyển các phân biệt thành quy tắc nghiệp vụ kiểm chứng được

Các quy tắc sau áp dụng cho **chính sách ca giả lập**, không thay thế xác nhận của chủ quy trình:

| Mã | Quy tắc | Ví dụ chứng minh |
|---|---|---|
| QD-01 | Mỗi dòng phiếu phát hành xác định được phiên bản yêu cầu và phạm vi được xác nhận | Từ `PCD-501@v1` truy tới đúng bốn yêu cầu v1, không tự nhảy tới dữ liệu hiện tại |
| QD-02 | In hoặc tải lại không tạo yêu cầu, lần thực hiện hay phí | Sau hai lượt in, vẫn bốn yêu cầu và tổng dự tính 800.000 đồng |
| QD-03 | Chia lần phải bảo toàn và không đếm trùng phạm vi | A1 hoàn tất chưa làm A hoàn tất; A1+A2 hợp lệ mới hoàn tất A với tổng số lượng dịch vụ bằng 1 |
| QD-04 | Xử lý chung phải giữ trạng thái đáp ứng từng yêu cầu | `TH-203` có hai liên kết; B, C tra cứu và đối soát riêng được |
| QD-05 | Hủy yêu cầu không xóa chứng cứ đã phát hành hoặc đã xảy ra | `YC-104@v1`, quyết định hủy v2, `TH-204` và các phiên bản phiếu đều truy được |
| QD-06 | Bắt đầu công việc phải kiểm tra hiệu lực hiện hành, không dựa riêng vào tờ in cũ | Quét bản in v1 sau khi D đã hủy không cho bắt đầu D bằng luồng thông thường |
| QD-07 | Cùng sự kiện được gửi lại không tăng số lần hay nghĩa vụ phí | Nhận lại hoàn tất `TH-202` không sinh `TH-205` và không thêm 300.000 đồng |
| QD-08 | Sửa kết quả hành chính không tự tạo dịch vụ mới | `KQ-701@v2` vẫn liên kết các lần cũ; giá trị đủ căn cứ của A giữ 300.000 đồng |
| QD-09 | Phân bổ, thực thu và hoàn tiền phải đối chiếu nhưng không bị đồng nhất | Cuối ca: nghĩa vụ 600.000 đồng; tiền thu ròng 240.000 đồng; phải thu bên chi trả 360.000 đồng |
| QD-10 | Hành động vượt quyền phải bị từ chối và có dấu vết phù hợp | Tiếp nhận không thể tự sửa phạm vi chuyên môn; thu ngân không thể tự đánh dấu `TH-203` hoàn tất |

Khi ghi yêu cầu cho màn hình tra cứu, nên cho phép đi theo hai hướng: từ phiếu xuống từng yêu cầu/lần/kết quả/phí, và từ một dòng thu hoặc kết quả quay về yêu cầu cùng căn cứ cho phép. Trạng thái hiện hành cần nhìn thấy ngay; lịch sử phiên bản và lý do đổi trạng thái phải truy được theo quyền, không trộn toàn bộ lịch sử thành nhiều dòng “đang chờ” giống nhau.

## Lỗi thường gặp và cách sửa

### “Một phiếu là một dịch vụ”

Một phiếu có bốn dòng không nên bị tính thành một dịch vụ, cũng không nên tạo bốn bản ghi người bệnh. Tách mã phiếu, dòng phiếu và yêu cầu; công bố rõ báo cáo đang đếm phiếu hay đếm dịch vụ.

**Nguyên nhân/hệ quả:** Dùng mã chứng từ làm mã nhu cầu khiến báo cáo thiếu dịch vụ hoặc nhân hồ sơ định danh; việc sửa một dòng dễ bị hiểu thành sửa toàn phiếu. Kiểm thử phiếu bốn dòng phải truy được bốn yêu cầu riêng.

### “Một yêu cầu chỉ có một lần thực hiện”

Ràng buộc này làm mất A2 hoặc buộc nhập lại A thành yêu cầu mới. Nếu chủ quy trình cho phép chia lần, giữ liên kết đáp ứng và quy tắc hoàn tất theo phạm vi. Nếu không cho phép, từ chối việc chia có giải thích; không âm thầm đổi mô hình.

**Nguyên nhân/hệ quả:** Nhầm “một nhu cầu” với “một lần xử lý” có thể vừa bỏ sót phần việc vừa thu trùng A khi tạo yêu cầu thứ hai. Kiểm thử hoàn tất A1 phải còn thiếu A2, không tăng số lượng DV-A lên 2.

### “Ghép lần thì ghép luôn phí”

Một lần chung cho B, C không tự tạo giá gói và không cho phép xóa một bên chịu trách nhiệm thanh toán. Giữ từng nghĩa vụ và chỉ áp dụng giá gói khi có quy tắc danh mục/hợp đồng riêng đã xác nhận.

**Nguyên nhân/hệ quả:** Gắn nghĩa vụ vào lần xử lý chung thay vì căn cứ dịch vụ làm mất giá và phân bổ riêng. Kiểm thử `TH-203` vẫn đối chiếu được B 180.000 và C 120.000 đồng, không chỉ một tổng không có nguồn gốc.

### “Có kết quả là thu thêm một lần”

Kết quả có thể được chia thành nhiều phần, tổng hợp hoặc sửa phiên bản. Dùng căn cứ dịch vụ và chính sách phí, không đếm tệp PDF. Trường hợp làm lại thực sự là một quyết định nghiệp vụ riêng cần bằng chứng và quy tắc, không suy từ số phiên bản kết quả.

**Nguyên nhân/hệ quả:** Dùng sự kiện phát hành kết quả làm căn cứ thu mặc định sẽ nhân phí khi sửa lỗi hành chính hoặc in lại. Kiểm thử `KQ-701@v2` giữ tổng phí A 300.000 đồng vì không có dịch vụ mới.

### “Đổi trạng thái phiếu là đã hủy mọi thứ”

Hủy cần xác nhận ở các yêu cầu, hàng đợi thực hiện và tài chính có liên quan. Bảo toàn sự kiện đã xảy ra; theo dõi phần còn chờ xử lý. Không tạo một trạng thái chung che mất việc đơn vị nhận chưa đồng ý dừng hoặc khoản hoàn chưa chi thành công.

**Nguyên nhân/hệ quả:** Đồng nhất ba chiều trạng thái khiến thu ngân hứa hoàn khi công việc vẫn chạy, hoặc báo đã hoàn khi lệnh chi thất bại. Kiểm thử hủy không có xác nhận phải ở nhánh ngoại lệ, không tự kết thúc cả công việc lẫn hoàn tiền.

### “Cùng dịch vụ, cùng lượt là trùng”

Đây chỉ là tín hiệu rà soát. Có thể là nhu cầu độc lập được xác nhận, yêu cầu thay thế, nhập lặp hoặc thông điệp được gửi lại. Phân biệt bằng nguồn, ý định, phạm vi và lịch sử phê duyệt trước khi quyết định loại trừ hoặc tính phí.

**Nguyên nhân/hệ quả:** Khóa loại trùng chỉ dựa trên người bệnh–dịch vụ–lượt có thể xóa nhu cầu độc lập hợp lệ hoặc bỏ lọt bản lặp có mã khác. Chuyển các mã nghi trùng cho người có quyền xác minh và giữ quyết định loại trừ/thay thế có lý do, thay vì tự ghép.

## Bài thực hành

Các bài dưới đây độc lập với nhau và với ca mẫu. Tất cả mã, giá và chính sách đều giả lập; quyết định chuyên môn, nếu liên quan, đã được cấp có thẩm quyền cung cấp như đầu vào.

### Bài 1. Đếm đúng từng loại đối tượng

**Đầu vào:** `NB-E01`, lượt `L-E01` có `YC-E01` và `YC-E02`, mỗi yêu cầu một dịch vụ. `PCD-E01@v1` gom hai yêu cầu và được in ba lần. Hai lần xử lý `TH-E01`, `TH-E02` đã hoàn tất, mỗi lần đáp ứng toàn bộ một yêu cầu tương ứng. Một báo cáo `KQ-E01` có hai phần giữ liên kết riêng tới hai yêu cầu, đã phát hành v1 rồi sửa tên đơn vị thành v2. Phí mỗi dịch vụ là 90.000 đồng khi hoàn tất; không có phí in/sửa báo cáo và không có tạm thu.

**Đầu ra cần nộp:** Bảng đếm yêu cầu logic, phiếu logic, phiên bản phiếu, sự kiện in, lần hoàn tất, kết quả logic, phiên bản kết quả và đơn vị tính phí; tính tổng nghĩa vụ. Nêu hai loại thông tin không thể kết luận từ dữ kiện này.

### Bài 2. Chia và xử lý chung có kiểm soát

**Đầu vào:** Cùng `NB-E02`, lượt `L-E02` có hai yêu cầu đã được xác nhận `YC-E11@v1`, `YC-E12@v1`. Phạm vi E11 gồm `X1`, `X2`; E12 gồm `Y`. Từng yêu cầu chỉ hoàn tất và đủ căn cứ tính phí khi toàn bộ phạm vi của chính nó được xác nhận; không bắt buộc các phần việc khác trong lần xử lý chung đều đã xong. Kế hoạch chia/ghép đã được người có thẩm quyền phê duyệt: `TH-E11` làm X1; `TH-E12` xử lý chung X2 và Y. Cuối ngày có bằng chứng X1 và X2 hoàn tất; Y chưa được xác nhận nên `TH-E12` vẫn đang xử lý. Thông điệp xác nhận X1 được gửi lại với cùng mã sự kiện và cùng nội dung. Phí E11 là 240.000 đồng, E12 là 160.000 đồng; không có phụ phí chia/ghép.

**Đầu ra cần nộp:** Bảng ba liên kết đáp ứng có yêu cầu/phiên bản, lần thực hiện, phạm vi và mức đáp ứng; trạng thái đáp ứng từng yêu cầu; tổng giá trị đủ căn cứ tính phí. Giải thích vì sao gửi lại X1 không đổi kết quả đếm và vì sao không cần đánh dấu cả `TH-E12` hoàn tất để xác nhận riêng E11.

### Bài 3. Hủy trong khi có dữ liệu cũ

**Đầu vào:** `YC-E21@v1` được xác nhận trên `PCD-E21@v1`, `TH-E21` đang xếp hàng. Lệnh hủy có thẩm quyền được ghi ở hệ thống trung tâm; chưa nhận xác nhận từ đơn vị thực hiện. Màn hình đơn vị đang hiển thị v1 và gửi yêu cầu bắt đầu. Giá dịch vụ 250.000 đồng, toàn bộ do NB chịu; NB đã tạm nộp 250.000 đồng. Chính sách ca: nếu xác minh chưa bắt đầu và hủy hoàn tất thì nghĩa vụ bằng 0, hoàn đủ tạm thu; nếu đã bắt đầu thì phải duyệt đối soát riêng, chưa có mức phí mặc định.

**Đầu ra cần nộp:** Hai nhánh quyết định cho kết quả “xác minh chưa bắt đầu” và “có bằng chứng đã bắt đầu trước khi nhận hủy”; quy tắc kiểm tra hiệu lực lúc nhận lệnh bắt đầu; ít nhất bốn trường lưu vết và người chịu trách nhiệm điều phối/tài chính. Nêu điều được phép báo về tiền ở thời điểm chưa xác minh và khi duyệt hoàn nhưng chưa chi thành công.

### Bài 4. Bộ nghiệm thu vận hành và tài chính

**Đầu vào:** `NB-E04`, lượt `L-E04`, phiếu `PCD-E31@v1` có `YC-E31` giá 400.000 đồng và `YC-E32` giá 100.000 đồng, mỗi yêu cầu một đơn vị. E31 hoàn tất qua hai phần Z1/Z2 đã được phép chia; NB chịu 160.000, bên chi trả chịu 240.000. E32 do NB chịu toàn bộ, đã được duyệt hủy trước khi bắt đầu và đơn vị nhận đã xác nhận. NB đã tạm nộp 260.000, khoản hoàn E32 100.000 có bằng chứng chi thành công. Bên chi trả đã chấp nhận 240.000 nhưng mới chuyển 90.000. Kết quả E31 được sửa lỗi hành chính v1 thành v2; không có dịch vụ mới và không có phụ phí. Tài khoản thu ngân thử tự đổi phạm vi E31 nhưng không có quyền.

**Đầu ra cần nộp:** Bảng đối soát nghĩa vụ từng bên, thu ròng từng bên, tổng tiền thực thu ròng và phải thu còn lại. Viết bốn tiêu chí Given–When–Then lần lượt kiểm tra: chia lần không nhân phí; hủy và bảo toàn lịch sử; kết quả v2 không thu lại; từ chối vượt quyền có audit. Mỗi tiêu chí chỉ rõ kết quả có thể quan sát.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Có 2 yêu cầu logic, 1 phiếu logic, 1 phiên bản phiếu, 3 sự kiện in, 2 lần hoàn tất, 1 kết quả logic và 2 phiên bản kết quả. Có 2 đơn vị tính phí, tổng nghĩa vụ `2 × 90.000 = 180.000 đồng`. In ba lần và sửa báo cáo không sinh dịch vụ vì chỉ tạo bản thể hiện/phiên bản của đối tượng cũ. Chưa thể kết luận ai chịu từng khoản hoặc đã thu bao nhiêu: dữ kiện không có chính sách phân bổ và chứng từ thanh toán; “không có tạm thu” cũng không chứng minh không có khoản thu sau hoàn tất.

**Bài 2.** Giữ đúng hai phiên bản yêu cầu v1 đã được xác nhận trong đề:

| Liên kết | Yêu cầu/phiên bản | Lần thực hiện | Phạm vi | Kết quả xác nhận |
|---|---|---|---|---|
| LK-E11-X1 | `YC-E11@v1` | `TH-E11` | X1 | Hoàn tất |
| LK-E11-X2 | `YC-E11@v1` | `TH-E12` | X2 | Hoàn tất |
| LK-E12-Y | `YC-E12@v1` | `TH-E12` | Y | Chưa xác nhận |

E11 hoàn tất vì đủ X1+X2; E12 chưa hoàn tất vì Y chưa xác nhận, không được coi là đã đáp ứng. `TH-E12` vẫn đang xử lý tổng công việc, nhưng phần X2 đã có bằng chứng hợp lệ nên không ngăn E11 hoàn tất. Giá trị đủ căn cứ là 240.000 đồng cho một đơn vị E11; E12 chưa đủ căn cứ ghi nhận phí theo chính sách đề. X1 lặp có cùng mã/nội dung được nhận diện là cùng sự kiện, không thêm phần việc hoặc lần xử lý; nếu mã giống nhưng nội dung khác thì phải báo xung đột, không ghi đè im lặng.

**Bài 3.** Lệnh bắt đầu phải kiểm tra lại hiệu lực/phiên bản hiện hành, phạm vi, quyền và trạng thái hàng đợi, không tin riêng màn hình v1. Trong chính sách giả lập này, khi đang chờ xác minh hủy, không cho bắt đầu mới ở luồng thông thường; giao điều phối xác nhận với đơn vị nhận. Nhánh chưa bắt đầu: ghi xác nhận loại hàng đợi, giữ v1 và bản ghi dự kiến, phát hành sửa đổi theo quyền; nghĩa vụ 0 đồng và cần hoàn 250.000 khi phê duyệt tài chính phù hợp. Chỉ báo “đã hoàn” sau bằng chứng chi thành công. Nhánh có bằng chứng đã bắt đầu: giữ sự kiện thực tế và thứ tự tiếp nhận, chuyển xử lý dừng/đối soát theo quyền; chưa có dữ kiện để gán mức phí hoặc hoàn 250.000. Không sửa thành “chưa bắt đầu” để khớp đơn hủy.

Lưu ít nhất: mã/phiên bản đối tượng; người và vai trò; thời điểm sự kiện lẫn thời điểm nhận; mã tương quan lệnh hủy/bắt đầu; kết quả kiểm tra quyền/hiệu lực; lý do và căn cứ phê duyệt. Điều phối chịu trách nhiệm theo dõi xác nhận với đơn vị nhận; người có thẩm quyền xử lý quyết định hủy/dừng; tài chính duyệt và thu ngân thực hiện hoàn theo phân công. Lúc chưa xác minh chỉ báo “đang xác minh hủy, chưa chốt điều chỉnh”; duyệt hoàn nhưng chưa chi thành công vẫn là chờ hoàn, tiền thực giữ NB còn 250.000 đồng.

**Bài 4.** Nghĩa vụ cuối là 400.000 đồng, không phải 500.000; E32 có nghĩa vụ 0 vì nhánh hủy đã được chứng minh.

| Chỉ tiêu | NB | Bên chi trả | Tổng |
|---|---:|---:|---:|
| Nghĩa vụ | 160.000 | 240.000 | 400.000 |
| Tiền nhận trước hoàn | 260.000 | 90.000 | 350.000 |
| Đã hoàn thành công | 100.000 | 0 | 100.000 |
| Tiền thu ròng | 160.000 | 90.000 | 250.000 |
| Phải thu còn lại | 0 | 150.000 | 150.000 |

Đối chiếu: `250.000 + 150.000 = 400.000`. Không dùng số tiền bên chi trả chấp nhận làm số đã chuyển. Bốn tiêu chí có thể viết:

1. Given E31 có hai phần Z1/Z2 với phạm vi được phép; When cả hai hoàn tất; Then giữ một yêu cầu/một đơn vị E31, phí 400.000, truy được hai phần và không thu 800.000.
2. Given E32 chưa bắt đầu và đơn vị nhận xác nhận hủy; When phát hành bản sửa đổi theo quyền và hoàn thành công 100.000; Then E32 có 0 đơn vị tính phí, bản ghi xếp hàng/v1 không bị xóa, có quyết định hủy, xác nhận nhận hủy và chứng từ hoàn cùng tham chiếu.
3. Given kết quả v1 của E31; When v2 chỉ sửa hành chính; Then giữ quan hệ yêu cầu–hai phần việc cũ, đánh dấu v1 bị thay thế, không tạo lần hoặc phí mới.
4. Given tài khoản thu ngân không có quyền sửa phạm vi; When gửi hành động sửa E31; Then yêu cầu không đổi, hành động bị từ chối, lưu người/vai trò, đối tượng, thời điểm và kết quả theo chính sách audit. Có quyền thu không đồng nghĩa có quyền thay đổi phạm vi dịch vụ.

</details>

## Câu hỏi tự kiểm tra

1. Có thể từ trạng thái “phiếu đã phát hành” kết luận tất cả dịch vụ đã thực hiện và đã thanh toán không? Vì sao?
2. Với cùng `PCD-501`, điểm khác nhau giữa v2 sửa nội dung và bản in thứ hai của v1 là gì?
3. Khi nào quan hệ yêu cầu–lần thực hiện cần n:m thay vì chỉ một khóa yêu cầu trong bản ghi lần thực hiện?
4. Vì sao chỉ nhìn tổng “ba lần hoàn tất, ba đơn vị tính phí” trong ca mẫu vẫn có thể che lỗi mô hình?
5. Nếu đã duyệt hoàn 200.000 đồng nhưng lệnh chi thất bại, có được báo tiền thu ròng NB còn 240.000 đồng không?
6. Nhật ký truy cập, lịch sử thay đổi nguồn gốc dữ liệu và cột “người sửa cuối” có thay thế cho nhau không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Không.** Phát hành thể hiện chứng từ đã được xác nhận trong phạm vi của nó; hoàn tất cần bằng chứng đáp ứng, còn thanh toán cần chứng từ tiền và phân bổ từng bên. Ba chiều có thể ở các trạng thái khác nhau.
2. **V2 là nội dung sửa đổi được quản lý hiệu lực; bản in là bản thể hiện của v1.** Cả hai không tự tạo nhu cầu mới, nhưng v2 cần truy được căn cứ thay đổi và quan hệ thay thế/bổ sung; bản in thứ hai chỉ thêm sự kiện in cùng phiên bản nguồn.
3. **Khi chính sách cho phép cả chia một yêu cầu qua nhiều lần và một lần đáp ứng nhiều yêu cầu.** Cần liên kết đáp ứng chứa yêu cầu/phiên bản, phạm vi, lần và trạng thái riêng; một khóa duy nhất sẽ mất ít nhất một quan hệ hoặc buộc nhân bản sai đối tượng.
4. **Hai quan hệ ngược nhau tình cờ bù số lượng.** A có hai lần cho một đơn vị; B/C có một lần cho hai đơn vị. Phải kiểm tra từng yêu cầu/phạm vi và căn cứ phí, không lấy sự khớp tổng làm bằng chứng một-một.
5. **Không.** Khi chưa có khoản chi hoàn thành công, tiền thực giữ từ NB vẫn 440.000 đồng và có khoản chờ hoàn 200.000; nghĩa vụ NB 240.000 không đổi. Chỉ sau hoàn thành công mới báo thu ròng NB 240.000 đồng.
6. **Không.** Nhật ký truy cập giải thích ai đọc/in/xuất hay bị từ chối; nguồn gốc/lịch sử phiên bản giải thích dữ liệu được tạo, ký, sửa từ đâu và bởi ai. “Người sửa cuối” không giữ toàn bộ chuỗi sự kiện hoặc các lần chỉ đọc, nên không đủ cho truy vết.

</details>

## Checklist trước khi xuất bản

- [ ] Từ một dòng phiếu truy được đúng mã và phiên bản yêu cầu được xác nhận, không tự nhảy sang dữ liệu hiện tại.
- [ ] Mã người bệnh, lịch, lượt, yêu cầu, phiếu, lần thực hiện và kết quả được phân biệt; liên kết sai định danh không được sửa tùy tiện trên phiếu đã phát hành.
- [ ] Quy tắc 1:n/n:m là chính sách đã nêu; ca không ghép xuyên người bệnh hoặc tự quyết định tính phù hợp chuyên môn.
- [ ] Mỗi liên kết đáp ứng có phạm vi riêng; kiểm tra đủ phần và không trùng phần trước khi đánh dấu hoàn tất yêu cầu.
- [ ] Báo cáo tách số lần dự kiến, bị hủy trước bắt đầu, đã bắt đầu và hoàn tất; không tính `TH-204` như dịch vụ đã làm.
- [ ] In lại, sửa kết quả hành chính và gửi lại cùng sự kiện không tự tạo yêu cầu, lần thực hiện hoặc nghĩa vụ phí mới.
- [ ] Lệnh bắt đầu kiểm tra hiệu lực hiện hành; hủy thiếu xác nhận hoặc xung đột được giao xử lý ngoại lệ, không báo dừng thành công sớm.
- [ ] Phiên bản cũ, quyết định hủy, căn cứ chia/ghép và sự kiện đã xảy ra còn truy được theo quyền; không xóa để làm số liệu khớp.
- [ ] Đối soát ca mẫu khớp nghĩa vụ 600.000 = NB 240.000 + bên chi trả 360.000, không nhầm nghĩa vụ với tiền đã nhận.
- [ ] Khoản hoàn 200.000 chỉ ghi đã hoàn khi chi thành công; nếu bên chi trả chưa chuyển, còn phải thu 360.000 đồng.
- [ ] Hành động vượt quyền bị từ chối, nhật ký có người/vai trò–đối tượng–thời điểm–kết quả; quyền đọc nhật ký cũng được giới hạn.
- [ ] Tiêu chí Given–When–Then và đáp án bài tập kiểm tra được cả nhánh chính, xung đột và tiền từng bên, không đưa hướng dẫn chẩn đoán/điều trị/kê thuốc/thao tác chuyên môn.

## Kết luận

Yêu cầu dịch vụ giữ ý định và phạm vi được phép; phiếu chỉ định giữ nội dung chứng từ cùng bằng chứng xác nhận; lần thực hiện giữ lịch sử tiếp nhận và đáp ứng công việc. Mã và phiên bản của ba lớp cần được nối bằng liên kết truy vết, không thay thế cho nhau.

Quan hệ một-nhiều hay nhiều-nhiều phải là lựa chọn có chính sách rõ ràng. Chia lần không tự nhân số lượng dịch vụ, xử lý chung không tự nhập các nghĩa vụ tiền thành một, và phát hành thêm bản in hoặc phiên bản kết quả không tự phát sinh phí. Khi giữ đúng các ranh giới đó, cơ sở mới đối chiếu được việc đã được phép, việc đã xảy ra, đầu ra đã phát hành và tiền từng bên thực sự phải trả.

## Tài liệu tham khảo

Các trang dưới đây là đặc tả HL7 FHIR R4 v4.0.1, dùng để đối chiếu ranh giới dữ liệu và luồng trao đổi, không phải quy định viện phí, tỷ lệ bảo hiểm hay quy trình chuyên môn của Việt Nam. Mô hình phiếu nội bộ, quyền chia/ghép, điều kiện hoàn tất và toàn bộ số tiền trong bài là chính sách giả lập; không suy rằng chúng được FHIR bắt buộc.

1. [HL7 FHIR R4 — ServiceRequest](https://hl7.org/fhir/R4/servicerequest.html): Tra phần Scope and Usage, Boundaries and Relationships để phân biệt yêu cầu dịch vụ với công việc đáp ứng; đối chiếu cách biểu diễn nhiều dịch vụ bằng nhiều yêu cầu.
2. [HL7 FHIR R4 — Task](https://hl7.org/fhir/R4/task.html): Tra Scope and Usage và Tasks State Machine để tham chiếu việc giao nhận, hàng đợi và tiến trình công việc; không coi trạng thái công việc là bằng chứng thanh toán.
3. [HL7 FHIR R4 — Procedure](https://hl7.org/fhir/R4/procedure.html): Tra Boundaries and Relationships để phân biệt sự kiện thực hiện với bước công việc, tránh ánh xạ mọi lần xử lý nội bộ thành Procedure.
4. [HL7 FHIR R4 — DiagnosticReport](https://hl7.org/fhir/R4/diagnosticreport.html): Tra thông tin báo cáo và các liên kết `basedOn`, `result` để đối chiếu việc nối đầu ra tới yêu cầu/dữ liệu liên quan, không lấy số báo cáo làm số dịch vụ.
5. [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html): Tra Scope and Usage, Background and Context về nhật ký an toàn, quyết định truy cập và giới hạn sửa/xóa nhật ký.
6. [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html): Tra Scope and Usage về nguồn gốc hoạt động tạo, sửa, ký một phiên bản dữ liệu và các chủ thể liên quan; phân biệt với nhật ký truy cập.
