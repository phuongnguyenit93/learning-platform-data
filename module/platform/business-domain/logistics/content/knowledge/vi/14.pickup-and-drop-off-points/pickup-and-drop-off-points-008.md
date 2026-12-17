# Thu hộ hoặc thu phí tại điểm nhận theo khả năng của từng điểm

> **Trọng tâm bài học:** Thiết kế quy tắc thu COD và phí theo đúng năng lực có hiệu lực của điểm nhận, từng nghĩa vụ tiền và tập kiện thực giao. **Nguyên tắc cốt lõi:** Bằng chứng thu tiền, bằng chứng trao kiện và bằng chứng nộp tiền là ba việc khác nhau; quét trùng, nhận một phần hay lệch quỹ không được làm mất liên kết hoặc phát sinh nghĩa vụ thu lại sai cho khách.

## Mục tiêu học tập

- Phân biệt COD, phí vận chuyển và phí tại điểm; liên kết từng nghĩa vụ với đúng đơn hàng, vận đơn, kiện và lần nhận.
- Thiết kế bảng năng lực điểm theo loại khoản thu, phương thức, phạm vi hạn mức và thời gian hiệu lực.
- Xác định điều kiện chuyển trạng thái tiền và hàng từ nhật ký quét, xác nhận thanh toán và bằng chứng nhận hàng.
- Kiểm chứng quy tắc giao một phần, xử lý lặp, bản tin sai thứ tự và mất kết nối mà không thu trùng hoặc che giấu hàng đã trao.
- Tính tồn quỹ dự kiến, chênh lệch cuối ca và phân biệt thiếu tiền tại điểm với nghĩa vụ còn nợ của người nhận.

Một điểm nhận có thể giao được hàng nhưng không có quyền thu tiền mặt; một điểm khác chỉ thu được phí dịch vụ, không được thu hộ tiền hàng. Vì vậy, điều kiện “kiện đã đến điểm” chưa đủ để thông báo rằng người nhận có thể đến lấy và trả tiền tại đó. Hệ thống phải kiểm tra đồng thời khả năng của điểm, khoản phải thu, phương thức thanh toán và điều kiện bàn giao.

Bài này tập trung vào điểm gửi và nhận trong mạng lưới logistics, đặc biệt là bước người nhận đến lấy kiện tại điểm. Các mức tiền, mã giao dịch và chính sách trong ví dụ đều là giả định học tập, không phải quy định áp dụng chung cho mọi nhà vận chuyển. Mục tiêu phân tích là xác định đúng **điểm nào được thu khoản gì, bằng cách nào, lúc nào được giao kiện và ai chịu trách nhiệm về tiền đã thu**.

## 1. Xác định khoản thu trước khi thiết kế thao tác thu tiền

### 1.1. Không gộp thu hộ tiền hàng với phí dịch vụ

| Khoản thu | Bản chất nghiệp vụ | Bên có quyền hưởng hoặc nhận đối soát | Câu hỏi BA phải làm rõ |
|---|---|---|---|
| Tiền hàng thu hộ, thường gọi là COD | Điểm thu thay cho bên được chỉ định, không mặc nhiên là doanh thu của điểm | Người bán hoặc đơn vị nhận tiền theo thỏa thuận | Ai chỉ định số tiền, ai được sửa, bao giờ chuyển trả? |
| Phí vận chuyển trả tại điểm | Người nhận trả một nghĩa vụ vận chuyển chưa được thanh toán | Đơn vị cung cấp dịch vụ theo cấu hình hợp đồng | Đã thu ở nơi gửi chưa, thu theo vận đơn hay theo kiện? |
| Phí dịch vụ tại điểm | Khoản phí đã được công bố và được phép thu cho dịch vụ cụ thể | Điểm hoặc đơn vị vận hành theo thỏa thuận | Điều kiện phát sinh, người trả, giá và người phê duyệt là ai? |
| Khoản thu bổ sung hoặc điều chỉnh | Nghĩa vụ mới hay thay đổi nghĩa vụ cũ đã được phê duyệt | Theo loại khoản thu | Có căn cứ nào, có hiệu lực từ khi nào, người nhận đã được thông báo chưa? |

Tên gọi trên giao diện không đủ để xác định bản chất. Nếu hệ thống gọi tổng tiền nhận tại quầy là “COD”, báo cáo dễ đưa cả phí vận chuyển vào tiền phải chuyển cho người bán. Nên giữ từng dòng khoản thu với mã loại, số tiền, bên được hưởng và trạng thái riêng; tổng trên màn hình chỉ là tổng để người nhận thanh toán.

Không cho nhân viên tự thêm phí để bù thiếu quỹ, bù chênh lệch tiền hàng hoặc xử lý khi máy thanh toán hỏng. Tiền công của điểm, khoản khấu trừ được phép và tiền phải thu người nhận là các quan hệ khác nhau. Nếu thỏa thuận cho phép khấu trừ khi đối soát, việc đó phải thể hiện trên bảng kê, không làm biến mất số tiền gốc đã thu.

### 1.2. Gắn nghĩa vụ thu với đúng đối tượng logistics

- **Đơn hàng** là yêu cầu mua bán hoặc yêu cầu phục vụ. Một đơn có thể tách thành nhiều kiện, nhiều vận đơn.
- **Kiện hàng** là đơn vị vật lý được quản lý qua mã kiện và các lần quét. Người nhận có thể thực nhận một kiện nhưng chưa nhận các kiện còn lại.
- **Vận đơn** là hồ sơ vận chuyển. Phí có thể được quy định ở cấp vận đơn, không mặc nhiên được nhân lên theo số kiện.
- **Lần nhận tại điểm** là một phiên hoặc một lần phục vụ người đến nhận. Một lần có thể gồm nhiều kiện; một vận đơn có thể cần nhiều lần nhận.
- **Nghĩa vụ thu** là dòng tiền phải thu, có định danh độc lập và liên kết đến đối tượng chịu khoản thu.
- **Giao dịch thanh toán** là hồ sơ một lần xử lý tiền theo phương thức cụ thể; chỉ kết quả thành công được xác nhận mới chứng minh tiền đã được tiếp nhận. Một giao dịch thành công có thể phân bổ cho nhiều nghĩa vụ.

Không dùng số lần quét mã để tính số lần phải thu. Cũng không dùng số kiện đã giao để tự chia đều COD. Nếu COD được quy định ở cấp đơn hàng, phải có quy tắc phân bổ được chủ thể có thẩm quyền phê duyệt trước khi cho nhận một phần. Nếu chưa có quy tắc đó, hệ thống không được tự suy ra tiền của từng kiện.

## 2. Biến “khả năng của điểm” thành quy tắc có thể kiểm tra

### 2.1. Hồ sơ năng lực của điểm

Khả năng thu tiền cần được quản lý theo phiên bản và thời gian hiệu lực, không chỉ bằng một nhãn “có COD”. Các chiều tối thiểu gồm:

| Nhóm năng lực | Dữ liệu cần mô tả | Tác động đến vận hành |
|---|---|---|
| Quyền thu | Được thu COD, phí vận chuyển, phí dịch vụ nào | Không hiển thị nút thu cho khoản ngoài phạm vi |
| Phương thức | Tiền mặt, thẻ, chuyển khoản qua luồng được công nhận hoặc phương thức khác | Chỉ hướng dẫn người nhận dùng phương thức được hỗ trợ |
| Tiền tệ | Loại tiền được tiếp nhận | Không tự quy đổi hoặc trộn tiền tệ để so hạn mức |
| Hạn mức | Giá trị, phạm vi áp dụng, chu kỳ đặt lại | Kiểm tra đúng giới hạn theo phiên nhận, giao dịch, ngày hoặc tồn quỹ |
| Nhận một phần | Có được nhận từng kiện; điều kiện tách khoản thu | Quyết định có thể giao độc lập hay phải nhận đủ |
| Thu nhiều phương thức | Có hỗ trợ một lần nhận trả bằng hai phương thức không | Kiểm soát tổng phân bổ và tránh trả trùng |
| Hoàn tiền | Điểm có quyền thực hiện hay chỉ gửi yêu cầu; phương thức hoàn | Không hứa hoàn ngay nếu điểm không có khả năng đó |
| Vận hành | Giờ phục vụ thu tiền, nhân sự có quyền, thiết bị cần thiết | Điểm đang mở chưa chắc quầy thu đang hoạt động |
| Đối soát | Đơn vị quản lý tiền, kỳ chốt, đầu mối nộp tiền | Gán trách nhiệm và phát hiện tiền chưa chuyển |

“Hạn mức 1.000.000 đồng” là yêu cầu chưa đầy đủ. Cần hỏi: áp dụng cho một kiện hay toàn bộ lần nhận, cho riêng COD hay cả phí, là tổng thu trong ngày hay tiền mặt đang giữ? Với hạn mức tồn quỹ, phải xác định cả tiền đầu ca và cách tính khoản nộp chưa được xác nhận. Hai loại giới hạn này không thay thế nhau.

Nếu giới hạn áp dụng cho một lần phục vụ, không cho tách cùng một lần đó thành nhiều giao dịch để vượt giới hạn. Nếu giới hạn áp dụng theo người hoặc nhóm kiện liên quan, hệ thống cũng cần giữ đúng phạm vi đó. Việc nhận một phần hợp lệ phải xuất phát từ chính sách giao nhận, không phải cách lách hạn mức.

### 2.2. Phân biệt quyền được thu với tình trạng sẵn sàng

Có ba lớp kiểm tra độc lập:

1. **Năng lực được cấp:** điểm được phép thu loại khoản và phương thức đó.
2. **Tình trạng hiện tại:** thiết bị hoạt động, nhân viên có quyền, quầy đang phục vụ, tiền mặt còn trong giới hạn được phép giữ.
3. **Điều kiện của lần nhận:** kiện đúng điểm, người nhận hợp lệ, nghĩa vụ chưa thanh toán, tổng tiền và điều kiện giao một phần phù hợp.

Ví dụ, điểm được cấp quyền thu bằng thẻ nhưng thiết bị đang mất kết nối. Không nên sửa cấu hình dài hạn thành “không hỗ trợ thẻ”. Nên ghi nhận trạng thái tạm ngừng, thời điểm phát hiện và phương thức còn dùng được. Thông báo cho người nhận cần phản ánh tình trạng có ích cho chuyến đi của họ.

Công thức nghiệp vụ có thể diễn đạt như sau:

```text
Được tiếp nhận thanh toán =
  đúng phạm vi ủy quyền của điểm
  VÀ đúng loại khoản thu, phương thức, tiền tệ
  VÀ trong mọi hạn mức áp dụng
  VÀ nhân sự và công cụ hiện sẵn sàng
  VÀ nghĩa vụ còn hiệu lực, chưa được thanh toán đủ
  VÀ không có khóa xử lý đang ngăn giao dịch.
```

### 2.3. Kiểm tra nhiều thời điểm, không chỉ lúc chọn điểm

- **Khi chọn điểm:** loại bỏ điểm không thể phục vụ nghĩa vụ đã biết; cho người nhận thấy phương thức và giới hạn liên quan.
- **Trước khi điều chuyển hàng:** kiểm tra lại nếu khoản thu hoặc điểm nhận thay đổi. Không gửi một kiện COD đến điểm chỉ giao hàng trả trước mà không có luồng giải quyết đã được chấp thuận.
- **Khi kiện sẵn sàng nhận:** cập nhật hướng dẫn nhận hàng và phương thức thanh toán.
- **Trước khi thu và trước khi giao:** kiểm tra năng lực có hiệu lực cùng tình trạng mới nhất. Kết quả kiểm tra cũ không phải giấy phép vĩnh viễn.

Lưu phiên bản chính sách đã dùng khi thông báo và phiên bản đã dùng khi xử lý. Nếu điểm mất quyền thu sau khi hàng đã đến, không tự cho nhân viên bỏ qua kiểm soát. Cần nhánh xử lý: thanh toán trước qua kênh được phép, đổi phương thức, hẹn lại hoặc chuyển điểm theo quy trình có thẩm quyền. Đổi điểm còn làm phát sinh một lần bàn giao vật lý; không chỉ sửa mã điểm trên màn hình.

## 3. Luồng nghiệp vụ từ đến điểm đến chốt khoản thu

Sơ đồ dưới đây tách cổng cho phép thu khỏi cổng cho phép giao. Nhánh chờ xác minh không được xem là thanh toán thất bại để tự thu lại.

```mermaid
flowchart TD
    A["Quét kiện và tạo phiên nhận"] --> B["Đọc nghĩa vụ và năng lực điểm có hiệu lực"]
    B --> C{"Đủ quyền, phương thức và mọi hạn mức?"}
    C -->|Không| X["Dừng thu, chọn phương án được phép"]
    C -->|Có| D["Chốt số tiền và khởi tạo ý định thu"]
    D --> E{"Kết quả tiền đã xác nhận?"}
    E -->|Chưa rõ| T["Giữ kiện và tra cứu tham chiếu gốc"]
    T --> E
    E -->|Thất bại| R["Giữ kiện và xử lý lần thử thất bại"]
    E -->|Thành công| F["Phân bổ tiền cho COD và phí"]
    F --> G{"Đủ điều kiện bàn giao?"}
    G -->|Có| H["Trao đúng kiện và lưu bằng chứng"]
    G -->|Không| I["Ghi sự cố hàng, giữ lịch sử khoản đã thu"]
    H --> J["Lập bảng kê tiền và trạng thái hàng độc lập"]
    I --> J
```

Việc lập bảng kê không tự đóng mọi ngoại lệ. Nếu hàng đã thực rời điểm trái điều kiện, phải ghi nhận sự thật đó vào hồ sơ ngoại lệ thay vì dựng trạng thái “vẫn ở điểm” để khớp luồng chuẩn.

### 3.1. Chuẩn bị phiên nhận

Nhân viên xác định người nhận hoặc người được ủy quyền theo chính sách, quét mã các kiện khách muốn nhận, kiểm tra kiện thực có tại điểm và các khóa xử lý. Chỉ thu thập bằng chứng cần thiết; không mặc định chụp toàn bộ giấy tờ cá nhân nếu quy trình không yêu cầu.

Hệ thống tạo mã phiên nhận, lập danh sách kiện và tính các nghĩa vụ còn mở. Giao diện phải trình bày riêng COD, phí và tổng phải trả; chỉ rõ khoản nào đã thanh toán trước. Người nhận được xác nhận số tiền trước khi trả. Mọi thay đổi danh sách kiện sau bước này phải làm lại phép tính và kiểm tra.

### 3.2. Chốt số tiền và thực hiện thu

Trước khi gửi yêu cầu thanh toán, khóa phiên bản số tiền cho lần thử đó. Nếu văn phòng điều hành đồng thời sửa COD, hệ thống không được âm thầm dùng giá trị mới trên một màn hình đang xác nhận giá trị cũ. Phải dừng, thông báo thay đổi và yêu cầu xác nhận lại theo quyền được quy định.

- **Tiền mặt:** ghi số tiền phải thu, số tiền khách đưa và tiền thừa. Giá trị ghi nhận vào nghĩa vụ là số thực phải thu, không phải toàn bộ tiền khách đưa.
- **Thẻ hoặc phương thức điện tử:** chờ kết quả từ kênh xác nhận được hệ thống chấp nhận. Trạng thái đã gửi yêu cầu hoặc khách đã mở ứng dụng chưa phải đã thu thành công.
- **Chuyển khoản:** dùng mã tham chiếu và bằng chứng xác nhận từ luồng nhận tiền được phê duyệt. Ảnh chụp màn hình của khách chỉ là dữ liệu hỗ trợ tra soát, không tự đủ để xác nhận khoản tiền đã vào đúng nơi nhận.

Nếu không biết giao dịch đã thành công hay chưa, đưa vào chờ xác minh. Không yêu cầu người nhận trả lại ngay bằng phương thức khác khi giao dịch trước còn có khả năng thành công, trừ khi có quy trình xử lý thanh toán trùng và người nhận đã được giải thích rõ.

### 3.3. Bàn giao và ghi nhận bằng chứng

Chỉ cho phép bàn giao khi các nghĩa vụ áp dụng cho đúng tập kiện đã được đáp ứng, đồng thời các điều kiện giao nhận khác vẫn hợp lệ. Thu đủ tiền không tự động chứng minh rằng hàng đã được trao. Ngược lại, quét mã “khách đến nhận” không chứng minh đã thu tiền.

Bằng chứng nhận hàng phải liên kết đến mã phiên nhận, các kiện thực trao, người thực hiện, thời điểm và bằng chứng xác nhận theo chính sách của đơn vị. Nếu khách trả tiền xong nhưng không nhận được kiện do phát hiện sai hàng, ghi riêng sự cố bàn giao và xử lý khoản đã thu. Không ghi thành công để làm đẹp trạng thái, cũng không xóa giao dịch tiền đã xảy ra.

### 3.4. Đóng phiên và bàn giao trách nhiệm tiền

Phiên có thể kết thúc với một phần kiện đã giao, một phần vẫn ở điểm. Hệ thống phát hành xác nhận thanh toán theo mẫu của đơn vị, thể hiện các khoản và kiện liên quan. Hồ sơ nghiệp vụ này không tự thay thế hóa đơn hoặc chứng từ chuyên biệt khác nếu quy trình của đơn vị yêu cầu chúng.

Cuối ca, nhân viên lập bảng kê theo phương thức, loại khoản thu và bên nhận tiền. Người chịu trách nhiệm tiếp theo xác nhận việc nhận tiền hoặc tiếp nhận khoản phải nộp. **Đã thu từ khách**, **đã nộp về đơn vị quản lý** và **đã chuyển trả bên hưởng COD** là ba mốc khác nhau.

## 4. Mô hình trạng thái và bằng chứng chuyển trạng thái

Không nên ép tình trạng hàng và tình trạng tiền vào một trường duy nhất như “hoàn tất”. Nên theo dõi các chiều độc lập và quy định điều kiện liên kết giữa chúng.

### 4.1. Trạng thái hàng và phiên nhận

| Trạng thái nghiệp vụ | Bằng chứng hoặc điều kiện | Không được suy ra |
|---|---|---|
| Kiện đang giữ tại điểm | Sự kiện tiếp nhận hợp lệ và chưa có bàn giao ra | Người nhận đã trả tiền |
| Kiện sẵn sàng nhận | Đủ điều kiện phục vụ, không có khóa ngăn giao | Mọi điểm đều thu được khoản còn thiếu |
| Phiên nhận đang xử lý | Danh sách kiện và người xử lý được xác định | Hàng đã rời điểm |
| Kiện đã trao người nhận | Sự kiện bàn giao thực tế kèm bằng chứng nhận hợp lệ | COD đã được chuyển trả người bán |
| Ngoại lệ cần xử lý | Thiếu hàng, sai người, kết quả tiền chưa rõ hoặc bằng chứng không khớp | Được tự động giải phóng kiện để đóng phiên |

### 4.2. Trạng thái nghĩa vụ và giao dịch tiền

Một nghĩa vụ có thể còn mở, đã được đáp ứng bằng khoản thanh toán hợp lệ, hoặc được điều chỉnh/hủy bởi quyết định có thẩm quyền. Một giao dịch tiền có vòng đời riêng: khởi tạo, chờ xác nhận, thành công, thất bại; hoàn tiền và đảo giao dịch phải có liên kết với giao dịch gốc.

Không dùng “đã đối soát” làm đồng nghĩa với “khách đã trả”. Đối soát có thể phát hiện giao dịch chưa nằm trong bảng kê hoặc tiền đã thu nhưng chưa được nộp đủ. Những sự kiện đó không tự tạo lại công nợ đối với khách.

### 4.3. Ba nguồn bằng chứng phải nối được với nhau

| Nguồn | Câu hỏi được giải đáp | Khóa liên kết cần có |
|---|---|---|
| Nhật ký quét mã | Kiện nào được thao tác tại điểm nào, bởi ai, trong phiên nào? | Mã sự kiện, mã kiện, mã điểm, mã phiên nhận |
| Bằng chứng giao hàng/nhận hàng | Kiện nào thực sự được trao và xác nhận thế nào? | Mã bàn giao, tập mã kiện, mã phiên, tham chiếu bằng chứng |
| Bảng kê COD và phí | Đã thu khoản nào, bằng phương thức gì, phải nộp cho ai, còn lệch gì? | Mã nghĩa vụ, giao dịch tiền, phân bổ, ca và lô đối soát |

Nhật ký quét là dấu vết vận hành, không phải sổ thu tiền. Bảng kê tiền không thay thế bằng chứng giao hàng. Khi ba nguồn khác nhau, phải có hàng chờ ngoại lệ và người chịu trách nhiệm tra soát, thay vì chọn nguồn nào giúp đóng hồ sơ nhanh nhất.

## 5. Ví dụ hoàn chỉnh: hai kiện, một lần nhận một phần

### 5.1. Dữ kiện và chính sách giả định

Đơn `DH-501` được vận chuyển theo vận đơn `VD-501`, gồm hai kiện `K-01` và `K-02`, hiện có tại điểm `DN-07`. Thỏa thuận cho phép nhận riêng từng kiện và đã phân bổ COD như sau:

| Kiện | COD đã phê duyệt | Phí trả khi nhận | Tổng nghĩa vụ khi nhận kiện |
|---|---:|---:|---:|
| K-01 | 420.000 đ | 15.000 đ | 435.000 đ |
| K-02 | 280.000 đ | 15.000 đ | 295.000 đ |
| Tổng | 700.000 đ | 30.000 đ | 730.000 đ |

Trong ca này, COD chuyển trả người bán, còn phí thuộc đơn vị vận chuyển; DN-07 tiếp nhận tiền và phải đối soát riêng hai loại khoản. Trong ví dụ, phí là 15.000 đồng **mỗi kiện**, không phải phí một lần cho vận đơn. Nếu hợp đồng quy định phí cấp vận đơn, phải dùng quy tắc khác và không sao chép khoản phí cho cả hai kiện.

Điểm `DN-07` được thu COD và phí bằng tiền mặt hoặc phương thức điện tử đã tích hợp; chỉ chấp nhận VND. Tổng thu tối đa cho một lần phục vụ là 1.000.000 đồng. Giới hạn tiền mặt tại quầy là 2.000.000 đồng, tiền mặt đầu ca 500.000 đồng. Điểm đang hoạt động bình thường. Luồng tiền mặt trong ví dụ không có giao dịch nào khác.

Người nhận chỉ muốn lấy `K-01`. Hệ thống lập phiên `PN-901`, tổng cần thu 435.000 đồng. Cả giới hạn lần phục vụ và giới hạn tiền mặt đều được đáp ứng. Đây là nhận một phần được cho phép từ trước, không phải chia giao dịch để vượt hạn mức.

### 5.2. Chuỗi sự kiện và cách diễn giải

| Sự kiện | Dữ liệu chính | Kết quả nghiệp vụ |
|---|---|---|
| Q-101 | Quét K-01 vào PN-901 | Đưa K-01 vào tập kiện dự kiến nhận, chưa giao |
| Q-101 gửi lại | Cùng định danh sự kiện | Không thêm kiện lần nữa, không sinh nghĩa vụ mới |
| TT-201 | Thu tiền mặt thành công 435.000 đ | Phân bổ 420.000 đ vào COD K-01, 15.000 đ vào phí K-01 |
| BG-301 | Trao K-01, có bằng chứng nhận hợp lệ | K-01 đã giao; K-02 vẫn ở điểm |
| BG-301 gửi lại | Cùng mã bàn giao | Không phát sinh giao hàng hoặc thu tiền lần hai |

Sau phiên:

- COD của `K-01` đã thu 420.000 đồng, chưa mặc nhiên đã chuyển trả người bán.
- Phí `K-01` đã thu 15.000 đồng; không thu lại trong lần sau.
- `K-02` còn nghĩa vụ 295.000 đồng và vẫn thuộc trách nhiệm giữ hàng của điểm.
- Vận đơn có kết quả giao một phần; không gán “đã giao đủ” cho toàn bộ đơn hàng chỉ vì một kiện đã rời điểm.

Nếu chỉ có một giao dịch 435.000 đồng nhưng không có phân bổ, bảng kê không đủ căn cứ biết đã đáp ứng khoản nào. Nếu chỉ có dòng “VD-501 đã thu 435.000”, lần nhận sau có thể thu nhầm 730.000 đồng hoặc bỏ sót một khoản. Phân bổ phải được lưu cùng giao dịch và có thể truy ngược về quyết định phân bổ COD ban đầu.

### 5.3. Chốt ca phát hiện thiếu tiền

Tiền mặt dự kiến tại quầy là:

```text
500.000 tiền đầu ca + 435.000 thực thu - 0 đã chi/nộp = 935.000 đồng
Tiền kiểm đếm thực tế: 925.000 đồng
Chênh lệch = thực tế - dự kiến = -10.000 đồng
```

Thiếu quỹ 10.000 đồng là ngoại lệ của ca thu, không phải khoản khách còn nợ. Dòng COD đã thu 420.000 đồng và phí đã thu 15.000 đồng vẫn giữ nguyên. Hệ thống lập biên bản chênh lệch, chỉ định người xử lý và theo dõi khoản phải nộp theo thỏa thuận. Không tự giảm COD của người bán xuống 410.000 đồng, không cộng thiếu quỹ vào `K-02`, không đổi `K-01` thành chưa thanh toán.

Nếu điểm thực nộp được ít hơn mức phải nộp, bảng kê phải thể hiện cả nghĩa vụ, số đã nộp và số còn thiếu. Việc tiền nộp đã vào tài khoản và việc phân bổ cho bên hưởng COD còn cần bằng chứng riêng; nhân viên bấm “đã nộp” chưa đủ để khẳng định toàn bộ chu trình tiền đã xong.

### 5.4. Sản phẩm đặc tả bàn giao cho nhóm triển khai

Bộ quy tắc sau chốt đầu ra của ca từ chọn kiện, thu tiền, giao một phần đến đối soát. Mỗi dòng phải được kiểm tra cả trên màn hình lẫn ba nguồn bằng chứng ở mục 4.3.

| Mã | Điều kiện và hành động | Kết quả bắt buộc |
|---|---|---|
| QT-01 | Khi PN-901 chỉ chọn K-01 và chính sách phân bổ còn hiệu lực | Tổng xác nhận 435.000 đ gồm COD 420.000 đ và phí 15.000 đ; K-02 không vào phiên |
| QT-02 | Khi TT-201 xác nhận thu tiền mặt thành công | Chỉ tạo một tác động thu 435.000 đ, lưu hai phân bổ và tăng tiền mặt ròng đúng 435.000 đ |
| QT-03 | Khi BG-301 hợp lệ sau TT-201 | K-01 đã trao; vận đơn giao một phần; K-02 vẫn giữ tại DN-07 và còn phải thu 295.000 đ |
| QT-04 | Khi Q-101, TT-201 hoặc BG-301 được gửi lại cùng định danh | Trả kết quả đã có, không tạo thêm kiện, phân bổ tiền hay lần giao; vẫn lưu dấu vết tiếp nhận lặp |
| QT-05 | Khi chốt ca dự kiến 935.000 đ nhưng thực đếm 925.000 đ | Ghi chênh lệch -10.000 đ vào ca, mở hồ sơ xử lý; không sửa các khoản khách đã trả hoặc giảm COD phải đối soát |

Ba quyết định thiết kế quan trọng:

1. **Phân bổ theo nghĩa vụ đã duyệt:** 420.000 đ COD và 15.000 đ phí có bên hưởng khác nhau. Lưu chúng riêng giúp lần nhận K-02 không bị thu lại tiền của K-01 và bảng kê không coi toàn bộ 435.000 đ là COD.
2. **Chỉ chuyển trách nhiệm hàng bằng BG-301:** TT-201 chứng minh tiền đã thu, còn BG-301 chứng minh kiện đã trao. Nếu bao bì sai sau khi thu, hệ thống giữ trạng thái tiền và mở ngoại lệ hàng, không giả lập giao thành công.
3. **Chênh lệch thuộc ca và người giữ tiền:** Thiếu 10.000 đ được truy vết bằng kiểm đếm, chứng từ nộp và phê duyệt xử lý. Không đẩy rủi ro quản lý quỹ thành khoản thu mới của người nhận hoặc tự khấu trừ tiền người bán.

## 6. Các tình huống biên quyết định thiết kế kiểm soát

### 6.1. Điểm chỉ có một phần khả năng cần thiết

Giả sử `DN-08` được thu phí nhưng không được thu COD. Một kiện còn COD không thể được giao tại đó chỉ vì điểm có nút “thu tiền”. Hệ thống cần chỉ rõ khoản không được hỗ trợ. Nếu COD đã được thanh toán hợp lệ từ trước và chỉ còn phí thuộc quyền thu của điểm, có thể phục vụ theo điều kiện hiện hành.

Nếu điểm không hỗ trợ hoàn tiền, điều đó không nhất thiết cấm điểm thu mọi khoản. Nhưng phải có tuyến yêu cầu hoàn, người phê duyệt và cách báo cho khách. Không thiết kế một nút “hủy nhận” vừa xóa giao hàng vừa hoàn tiền mà không kiểm tra từng việc đã xảy ra đến đâu.

### 6.2. Thanh toán chưa rõ kết quả và thanh toán trùng

Khi yêu cầu thanh toán hết thời gian chờ, không kết luận ngay là thất bại. Cần tra cứu kết quả bằng mã tham chiếu ổn định. Khi khách hoặc nhân viên thử lại, lần thử phải liên kết với cùng nghĩa vụ để phát hiện đã được đáp ứng.

Nếu hai khoản tiền thực sự cùng thành công, không được xóa một khoản khỏi lịch sử. Ghi nhận tiền nhận thừa, mở xử lý hoàn hoặc điều chỉnh theo chính sách, đồng thời bảo đảm một nghĩa vụ không bị tính đã thu hai lần trong báo cáo phải nộp cho bên hưởng. Báo cáo vẫn phải thể hiện mọi dòng tiền đã thực nhận để đối chiếu với tiền mặt hoặc tài khoản.

### 6.3. Quét trùng khác với hai giao dịch thu thật

Cùng một sự kiện quét được gửi lại do mạng yếu phải cho cùng một kết quả nghiệp vụ, không thu lại. Hai sự kiện khác mã nhưng cùng kiện trong một phiên cũng phải được kiểm tra trùng theo ý nghĩa thao tác. Tuy nhiên, không được xóa máy móc mọi sự kiện cùng mã kiện: quét nhập điểm, quét kiểm tra và quét bàn giao là những hành động khác nhau.

Với tiền, mã chống xử lý lặp phải gắn với một ý định thu và nghĩa vụ cụ thể. Nếu cần tạo một lần thử mới sau thất bại đã được xác nhận, hệ thống vẫn giữ lần thử cũ. Quy tắc chống lặp ngăn sinh tác động lần hai, không phải xóa dấu vết.

### 6.4. Sự kiện đến sai thứ tự

Thiết bị có thể gửi bằng chứng bàn giao trước khi máy chủ nhận kết quả thanh toán đã xảy ra trước đó. Không nên lấy thứ tự nhận bản tin làm thứ tự nghiệp vụ duy nhất. Cần lưu thời điểm sự kiện tại nguồn, thời điểm tiếp nhận, nguồn phát và liên kết phiên/giao dịch.

Tuy vậy, một bản tin đến muộn không tự chứng minh quy trình đúng. Khi chưa có bằng chứng thanh toán đáp ứng, bản tin bàn giao phải được kiểm tra và có thể đưa vào ngoại lệ chờ xác minh. Nếu hàng đã thực rời điểm, phải ghi nhận sự thật và trách nhiệm phát sinh; không giả vờ rằng điểm vẫn giữ kiện chỉ để thỏa điều kiện trạng thái. Quyết định hợp thức hóa hay xử lý sai quy trình cần có thẩm quyền và dấu vết, không phải tự sửa thời gian.

### 6.5. Mất kết nối

BA phải yêu cầu một chính sách rõ cho từng phương thức, không để nhân viên tự quyết theo độ dài hàng đợi. Chính sách dùng trong ví dụ này là: **khi không xác minh được nghĩa vụ và điều kiện thu trên hệ thống, không khởi tạo thu mới và không bàn giao kiện còn phải thu**. Điểm giải thích, hẹn lại hoặc chuyển sang phương án đã được đơn vị cho phép.

Nếu doanh nghiệp muốn có chế độ ngoại tuyến, đó là một phạm vi cần phân tích riêng: hạn mức được cấp trước, dữ liệu hết hạn khi nào, quyền của người thao tác, bằng chứng cần giữ, tránh hai quầy cùng thu và cách xử lý khi đồng bộ thất bại. Không gọi một khoản “đã thanh toán” chỉ vì thiết bị lưu được thao tác cục bộ. Khôi phục mạng phải đối chiếu trước khi cho thử thu lại.

### 6.6. Đổi số tiền, đổi điểm hoặc hủy nhận sau khi đã thu

- **Đổi số tiền trước khi thu:** kiểm tra người có quyền, lý do, phiên bản nghĩa vụ và năng lực của điểm với số tiền mới.
- **Đổi số tiền trong khi kết quả đang chờ:** chặn thay đổi trực tiếp; giải quyết giao dịch đang chờ hoặc dùng quy trình điều chỉnh được kiểm soát.
- **Đổi điểm khi đã thu:** giữ giao dịch và nghĩa vụ đã đáp ứng; điểm mới chỉ thu phần còn thiếu hợp lệ. Việc chuyển trách nhiệm hàng và trách nhiệm tiền có thể không cùng thời điểm.
- **Hủy sau khi đã thu, trước khi trao hàng:** giữ nguyên sự kiện thu, mở yêu cầu hoàn/điều chỉnh và giữ hàng theo trạng thái thực tế.
- **Khách đã nhận hàng rồi trả lại:** đây là luồng hoàn hàng liên kết giao nhận và tài chính, không phải xóa lần giao ban đầu.

## 7. Dữ liệu và quyền hạn cần thể hiện trong đặc tả

### 7.1. Các nhóm dữ liệu cốt lõi

| Nhóm | Thuộc tính tiêu biểu | Lý do nghiệp vụ |
|---|---|---|
| Năng lực điểm | Mã điểm, quyền thu, phương thức, tiền tệ, hạn mức và phạm vi, hiệu lực, phiên bản | Giải thích được vì sao chấp nhận hoặc từ chối phục vụ |
| Nghĩa vụ thu | Mã nghĩa vụ, loại khoản, đối tượng gốc, số tiền, tiền tệ, bên hưởng, phiên bản, trạng thái | Không thu trùng, không trộn COD với phí |
| Phiên nhận | Mã phiên, điểm, nhân viên, tập kiện, trạng thái, phiên bản số tiền | Xác định phạm vi một lần phục vụ và hạn mức liên quan |
| Giao dịch và phân bổ | Mã giao dịch, tham chiếu ngoài, phương thức, số tiền, kết quả, danh sách nghĩa vụ được đáp ứng | Nối xác nhận thanh toán với đúng kiện và bảng kê |
| Bàn giao | Mã bàn giao, kiện thực trao, người thực hiện, thời điểm, bằng chứng nhận | Chứng minh trách nhiệm giữ hàng đã chuyển |
| Ca và đối soát | Tiền đầu ca, tổng thu/chi hợp lệ, kiểm đếm, chênh lệch, khoản nộp, người xác nhận | Tách tiền khách đã trả khỏi thiếu quỹ và tiền chưa chuyển |
| Điều chỉnh | Tham chiếu gốc, loại thay đổi, lý do, người đề nghị/phê duyệt, số tiền, bằng chứng | Sửa sai mà không phá lịch sử |

Tiền cần được lưu với đơn vị và độ chính xác nhất quán. Báo cáo ví dụ dùng đồng Việt Nam nguyên đồng. Không cộng các tiền tệ khác nhau thành một tổng rồi so với hạn mức VND nếu chưa có quy tắc chuyển đổi được phê duyệt. Thời gian cần đủ thông tin để xác định ca, hiệu lực và thứ tự nghiệp vụ; không chỉ lưu phần giờ hiển thị.

### 7.2. Phân quyền theo trách nhiệm thực tế

Nhân viên điểm có thể được phép thu và xác nhận thao tác bàn giao, nhưng không mặc nhiên được sửa COD, tăng hạn mức hay duyệt xóa chênh lệch của chính mình. Điều hành có thể xử lý tuyến chuyển điểm mà không có quyền sửa tiền. Bộ phận tài chính hoặc vai trò được chỉ định xử lý phân bổ, xác nhận nộp và hoàn tiền theo thỏa thuận.

Cần mô tả rõ các trường hợp cần phê duyệt độc lập: thay khoản phải thu, thay bên hưởng, ghi nhận thiếu/thừa, hoàn khoản đã thu và thay quyền thu của điểm. Mọi ngoại lệ được phê duyệt vẫn phải có phạm vi, thời hạn và dấu vết; không dùng tài khoản quản trị chung để bỏ qua điều kiện bàn giao.

## 8. Tiêu chí nghiệm thu từ hành vi vận hành

Các tiêu chí dưới đây dùng chính dữ kiện giả định ở mục 5, trừ khi ghi khác. Chúng mô tả kết quả cần quan sát được, không phụ thuộc tên nút hoặc công nghệ triển khai.

| Tình huống | Điều kiện và hành động | Kết quả phải kiểm tra |
|---|---|---|
| Điểm không có quyền thu COD | Chọn điểm chỉ được thu phí cho kiện còn COD | Không cho tiếp tục như thể điểm thu được toàn bộ; nêu đúng khoản không hỗ trợ và phương án được phép |
| Đủ khả năng thu | Thu K-01 tại DN-07, tiền mặt 435.000 đ | Tạo một giao dịch, phân bổ COD 420.000 đ và phí 15.000 đ; không cập nhật K-02 thành đã thanh toán |
| Khách đưa thừa | Khách đưa 500.000 đ để trả K-01 | Tiền thừa 65.000 đ; khoản thu hợp lệ 435.000 đ; tồn quỹ tăng ròng 435.000 đ |
| Đúng ranh giới hạn mức | Giới hạn lần phục vụ 1.000.000 đ, các điều kiện khác hợp lệ | Tổng đúng 1.000.000 đ được chấp nhận nếu chính sách quy định giới hạn bao gồm bằng; tổng 1.000.001 đ bị chặn |
| Vượt giới hạn tồn quỹ | Giữ nguyên tiền đầu ca 500.000 đ nhưng giả định giới hạn quầy chỉ 900.000 đ | Không thu thêm 435.000 đ bằng tiền mặt vì dự kiến 935.000 đ; không tự chia nhỏ để thu |
| Quét gửi lại | Gửi lại Q-101 | Không tăng số kiện hay tổng phải thu; giữ khả năng truy vết bản tin lặp |
| Lệnh thu gửi lại | Gửi lại yêu cầu TT-201 đã thành công | Không tạo tác động tài chính thứ hai; trả về kết quả gắn giao dịch đã có |
| Giao một phần | Sau khi thu K-01, chỉ bàn giao K-01 với bằng chứng hợp lệ | K-01 đã giao; K-02 còn ở điểm và còn 295.000 đ; vận đơn thể hiện một phần |
| Thiếu bằng chứng nhận | Có tiền TT-201 nhưng chưa có bàn giao xác nhận | Không tự gán đã giao; nhân viên phải xử lý bước bàn giao hoặc ngoại lệ |
| Kết quả thanh toán chưa rõ | Đã gửi yêu cầu điện tử nhưng chưa có xác nhận | Chưa giải phóng kiện theo luồng bình thường, không đánh dấu thất bại chắc chắn, không thu lại không kiểm tra |
| Bản tin sai thứ tự | Bản tin bàn giao đến trước kết quả thanh toán | Giữ cả hai dấu vết; chờ liên kết/xác minh; không tạo khoản tiền hoặc sửa thời gian giả để hợp thức hóa |
| Mất mạng | Không kiểm tra được nghĩa vụ trong chính sách ví dụ | Không khởi tạo thu mới hoặc giao kiện còn phải thu; khi kết nối lại phải tra cứu trước khi thử lại |
| Thiếu quỹ cuối ca | Dự kiến 935.000 đ, kiểm đếm 925.000 đ | Ghi thiếu 10.000 đ tại ca; COD K-01 vẫn đã thu 420.000 đ; không chuyển thiếu quỹ cho khách hoặc K-02 |
| Thay năng lực giữa chừng | Điểm bị dừng quyền thu trước khi bắt đầu thanh toán | Kiểm tra lại và dừng/đổi phương án có kiểm soát; thông báo cũ không cho phép bỏ qua quyền hiện tại |

Ngoài kết quả màn hình, cần đối chiếu dữ liệu sau mỗi ca kiểm thử: nhật ký quét, tập kiện trong bằng chứng nhận, giao dịch tiền, phân bổ nghĩa vụ và bảng kê. Nếu giao diện đúng nhưng bảng kê phát sinh hai dòng thu cho một lần thanh toán, tiêu chí chưa đạt.

## Lỗi thường gặp và cách sửa

| Lỗi / biểu hiện sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Gom mọi khoản tại quầy thành COD | Không mô hình hóa bên hưởng; chuyển thừa cho người bán hoặc thiếu phí vận chuyển | Sai: COD K-01 = 435.000 đ. Đúng: COD 420.000 đ + phí 15.000 đ, từng nghĩa vụ và phân bổ riêng |
| Chỉ có cờ “điểm thu tiền được” | Bỏ qua quyền theo loại khoản và phương thức; gửi kiện COD tới điểm chỉ thu phí | Lập ma trận quyền theo loại khoản, phương thức, tiền tệ và hiệu lực; trả rõ khoản không hỗ trợ trước khi điều chuyển |
| Mỗi lần quét lại sinh một dòng phí | Nhầm sự kiện nhận diện với nghĩa vụ; mạng yếu làm khách bị thu hai lần | Dùng mã nghĩa vụ ổn định, kiểm tra trùng theo mã sự kiện và theo kiện–loại thao tác–phiên; quét không tự nhân bản phí |
| Cho giao theo ảnh chuyển khoản hoặc khi yêu cầu hết thời gian chờ | Nhầm dữ liệu hỗ trợ với xác nhận tiền; có thể giao hàng khi chưa thu hoặc thu lại giao dịch đang chờ | Đặt trạng thái chờ xác minh, tra cứu tham chiếu qua kênh được phê duyệt; chỉ mở cổng giao khi có bằng chứng phù hợp |
| Tách một lần phục vụ thành hai giao dịch để tránh giới hạn | Kiểm tra hạn mức từng giao dịch thay vì phạm vi chính sách; vượt mức giữ tiền hoặc quyền được cấp | Tính tổng trên đúng phiên/ngày/tồn quỹ; chặn toàn bộ lần phục vụ vượt giới hạn và chỉ đề xuất phương án được phép |
| Đổi cả vận đơn thành đã giao sau khi trao một kiện | Không lưu tập kiện thực trao; kiện còn ở điểm mất trách nhiệm theo dõi | BG-301 chỉ cập nhật K-01; suy diễn trạng thái vận đơn từ tất cả kiện và giữ rõ K-02 còn tại điểm |
| Trừ thiếu quỹ vào COD hoặc thu thêm của khách | Trộn trách nhiệm nhân viên giữ tiền với nghĩa vụ người nhận; sai bảng kê và gây tranh chấp | Giữ nguyên tiền đã thu, ghi chênh lệch ở cấp ca và mở xử lý có người chịu trách nhiệm, không sửa ngầm giao dịch gốc |

## Bài thực hành

Các bài dưới đây độc lập, không cộng dồn tiền hoặc sự kiện giữa các bài. Chính sách đều là giả định học tập; không suy ra quyền thu thực tế của bất kỳ nhà vận chuyển nào.

1. **Cơ bản: chọn điểm theo khoản và phương thức.** Trước khi điều chuyển, kiện K-10 còn COD 320.000 đ và phí 20.000 đ. Ba điểm đều phục vụ VND, đang sẵn sàng, có hạn mức lần nhận 500.000 đ bao gồm cả COD và phí, không có khóa hay giới hạn khác: P-A thu COD và phí bằng tiền mặt; P-B chỉ thu phí bằng tiền mặt; P-C thu COD và phí chỉ bằng phương thức điện tử tích hợp. **Đầu ra:** lập bảng ba dòng cho biết điểm nào hỗ trợ toàn bộ khoản còn thiếu, phương thức nào hợp lệ và vì sao P-B không thể chỉ thu 20.000 đ rồi giao kiện.

2. **Xử lý biên: điểm chỉ thu phí và bằng chứng tiền chưa rõ.** Điểm DN-09 được thu phí bằng tiền mặt VND, không được thu COD; quầy đang phục vụ bình thường và đủ hạn mức cho khoản phí. Kiện K-03 còn COD 600.000 đ và phí 20.000 đ. Người nhận gửi ảnh chuyển khoản 600.000 đ rồi yêu cầu trả phí bằng tiền mặt để lấy kiện; hệ thống chưa xác nhận khoản COD. Nhân viên quét hai lần do phản hồi chậm; kiện vẫn ở quầy. **Đầu ra:** trả lời bốn ý: (a) có được giao ngay và điều kiện nào còn thiếu; (b) hai lần quét có sinh hai phí và cần kiểm tra khóa nào; (c) lưu hồ sơ gì cho ca sau; (d) nếu COD sau đó được xác nhận, phí đã thu nhưng khách không nhận vì bao bì sai, phải giữ riêng những trạng thái nào.

3. **Đối soát: tác động của lặp sự kiện và thiếu quỹ.** DN-10 có tiền đầu ca 200.000 đ. PN-100 chỉ thu một giao dịch tiền mặt T-100 gồm COD 180.000 đ và phí 20.000 đ; giao dịch đã thành công. Bản tin T-100 và bản tin bàn giao BG-100 có bằng chứng hợp lệ đều bị gửi lại cùng định danh một lần. Trong ca không có thu/chi nào khác ngoài khoản nộp 100.000 đ đã được bên nhận xác nhận; kiểm đếm cuối ca là 295.000 đ. **Đầu ra:** tính tiền mặt dự kiến, chênh lệch theo công thức thực tế trừ dự kiến, số COD và phí đã thu hợp lệ; nêu khách còn nợ không và ít nhất ba nhóm bằng chứng để tra soát chênh lệch.

4. **Thiết kế tổng hợp: giao một phần, bản tin đến muộn và mất mạng.** DN-11 được thu COD và phí bằng phương thức điện tử tích hợp, VND; hạn mức lần nhận 500.000 đ. Hai kiện thuộc VD-110 đang được giữ tại DN-11, đã có phân bổ được duyệt và được nhận riêng: K-21 có COD 250.000 đ và phí 10.000 đ; K-22 có COD 140.000 đ và phí 10.000 đ. PN-110 chỉ chọn K-21. Chính sách cấm thu mới và bàn giao kiện còn phải thu khi không xác minh được trên hệ thống. T-110 thực tế thành công 260.000 đ trước lúc trao hàng nhưng bản tin xác nhận bị trễ. Nhân viên vẫn trao K-21 khi màn hình chưa xác minh tiền; BG-110 có bằng chứng nhận đến máy chủ trước kết quả T-110. Khi mất mạng, nhân viên muốn thử thu T-111 cho cùng nghĩa vụ. Sau khôi phục, hệ thống nhận T-110 thành công và nhận lại BG-110 cùng định danh. **Đầu ra:** viết tối thiểu năm tiêu chí nghiệm thu, bao phủ trạng thái trước/sau xác minh, yêu cầu T-111, lặp BG-110, K-22 và dấu vết sai quy trình. Không hợp thức hóa hành vi giao ngoại tuyến chỉ vì cuối cùng thu được tiền.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **Chọn điểm:**

   | Điểm | Hỗ trợ toàn bộ 340.000 đ? | Phương thức và lý do |
   |---|---|---|
   | P-A | Có | Thu COD 320.000 đ và phí 20.000 đ bằng tiền mặt, trong hạn mức 500.000 đ |
   | P-B | Không | Chỉ được thu phí; COD 320.000 đ vẫn mở nên không đủ điều kiện giao |
   | P-C | Có | Thu đủ hai khoản bằng phương thức điện tử tích hợp, không nhận tiền mặt |

   Chưa có bằng chứng COD đã trả qua kênh khác, vì vậy thu riêng phí tại P-B không mở quyền giao. Cả hai điểm hợp lệ vẫn cần kiểm tra lại quyền và hạn mức trước khi thực thu, vì chọn điểm chưa phải xác nhận thanh toán.

2. **Điểm chỉ thu phí:**
   - (a) Chưa được giao. DN-09 không được tự thu COD; ảnh chuyển khoản chưa chứng minh nghĩa vụ 600.000 đ đã đáp ứng. Cần xác nhận qua kênh được phép và gắn đúng nghĩa vụ. Sau khi COD được xác nhận, điểm mới thu phí trong quyền của mình và kiểm tra các điều kiện giao nhận khác.
   - (b) Không sinh phí lần hai: quét nhận diện không phải lần phát sinh nghĩa vụ mới. Kiểm tra mã sự kiện, mã kiện, loại thao tác, mã phiên và mã nghĩa vụ; hai mã sự kiện khác nhau vẫn có thể đang thêm cùng một kiện vào cùng phiên.
   - (c) Giữ COD và phí riêng; trạng thái chờ xác minh, tham chiếu ảnh hỗ trợ, tham chiếu giao dịch nếu có, nhật ký quét, phiên và người xử lý. Ca sau phải phân biệt chưa xác nhận với thất bại, và chưa thu phí với đã thu phí, để không trả lại hoặc thu lại sai.
   - (d) Giữ riêng COD đã đáp ứng, phí đã thực thu, kiện chưa giao và ngoại lệ bao bì. Nếu cần hoàn hoặc điều chỉnh, lập hồ sơ liên kết giao dịch gốc và đúng thẩm quyền; không xóa sự kiện thu hoặc ghi giao thành công khi hàng vẫn ở quầy.

3. **Đối soát:** Tiền dự kiến = 200.000 + 200.000 − 100.000 = **300.000 đ**. Chênh lệch = 295.000 − 300.000 = **−5.000 đ**. Bản tin lặp không tăng tiền hoặc tạo lần giao mới; COD đã thu vẫn là 180.000 đ, phí 20.000 đ và khách không còn nghĩa vụ từ phiên này. Cần đối chiếu giao dịch và phân bổ T-100, nhật ký quét cùng BG-100, chứng từ nộp được xác nhận, biên bản tiền đầu/kiểm đếm cuối ca và người giữ tiền. Thiếu quỹ là ngoại lệ ca cần điều tra, không đủ căn cứ quy lỗi cho một người hay thu lại của khách.

4. **Tiêu chí nghiệm thu tổng hợp:**
   - Khi BG-110 đến trước T-110, lưu sự kiện hàng thực đã trao và bằng chứng, mở ngoại lệ chờ xác minh tiền; không tự sinh thanh toán thành công hoặc giả vờ hàng vẫn ở điểm.
   - Khi chưa xác minh được do mất mạng, chặn T-111 và không cho tiếp tục bàn giao qua luồng chuẩn; khi có mạng, tra cứu ý định thu T-110 trước khi cho phép bất kỳ lần thử mới nào, vì kết quả trước còn chưa rõ.
   - Khi T-110 được xác nhận đúng tham chiếu và số tiền, tạo đúng một tác động 260.000 đ, phân bổ COD 250.000 đ và phí 10.000 đ cho K-21.
   - Khi bằng chứng BG-110 được kiểm chứng hợp lệ, trạng thái phản ánh K-21 đã trao; bản tin BG-110 gửi lại không tạo lần giao thứ hai. Lịch sử ngoại lệ giao khi chưa xác minh vẫn giữ để xử lý trách nhiệm.
   - Sau cập nhật, K-22 vẫn ở DN-11 và còn phải thu 150.000 đ; VD-110 chỉ giao một phần, không tự coi toàn bộ 410.000 đ là đã thu.
   - Hồ sơ giữ thời điểm phát sinh và tiếp nhận, người thao tác, phiên, giao dịch và bằng chứng; không sửa lùi thời gian hoặc xóa dấu vết để làm cho lần giao trái chính sách trở thành hợp lệ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao điểm được cấp quyền thu bằng thẻ vẫn có thể không sẵn sàng phục vụ phương thức đó ở một thời điểm?
2. Một giao dịch đã thành công có đủ để đánh dấu kiện “đã trao” không? Còn cần bằng chứng nào?
3. Vì sao không được tự chia COD cấp đơn hàng theo số kiện hoặc theo số lần quét?
4. Hạn mức tổng tiền thu trong ngày khác hạn mức tiền mặt đang giữ ở quầy thế nào khi có một lần nộp tiền được xác nhận?
5. Vì sao thiếu quỹ cuối ca không tự trở thành khoản còn nợ của người nhận dù giao dịch được thực hiện bằng tiền mặt?
6. Thông báo “đến điểm trả tiền mặt” đã gửi hôm trước có cho phép thu hôm nay nếu quyền thu tiền mặt của điểm vừa bị đình chỉ không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Quyền thu là cấu hình được cấp, còn sẵn sàng là tình trạng hiện thời: thiết bị có thể hỏng hoặc quầy không có nhân viên đủ quyền. Phải kiểm tra cả hai để không hướng khách đến một dịch vụ thực tế không dùng được.
2. Không. Thành công thanh toán chứng minh tiền, không chứng minh việc chuyển trách nhiệm hàng; cần sự kiện bàn giao liên kết đúng tập kiện và bằng chứng nhận hợp lệ.
3. Nghĩa vụ do chính sách và phân bổ có thẩm quyền quyết định, không do thao tác vật lý. Chia đều hoặc nhân theo quét có thể thu sai tiền của từng kiện, nhất là khi nhận một phần hoặc gửi lại bản tin.
4. Tổng thu trong ngày đo doanh số thu theo phạm vi phương thức được quy định; nộp tiền không tự giảm số đã thu đó. Tồn quỹ đo tiền đang giữ, nên khoản nộp hợp lệ đã xác nhận làm giảm tồn quỹ; không thay thế kiểm soát giới hạn ngày.
5. Khách đã trả theo giao dịch hợp lệ thì nghĩa vụ được đáp ứng. Chênh lệch xuất hiện trong khâu giữ, kiểm đếm hoặc nộp tiền cần được điều tra riêng, không đủ căn cứ đảo trạng thái đã trả của khách.
6. Không. Phải kiểm tra quyền đang có hiệu lực trước lúc thu; thông báo cũ chỉ giải thích kỳ vọng của khách, không cấp quyền mới. Cần thông báo lại và đưa phương án được phép như đổi phương thức, chờ xử lý hoặc chuyển điểm có kiểm soát.

</details>

## Checklist nghiệm thu

- [ ] Mỗi nghĩa vụ có mã, loại khoản, đối tượng gốc, số tiền, tiền tệ và bên hưởng; tổng hiển thị không thay thế các dòng riêng.
- [ ] Năng lực điểm ghi rõ quyền theo loại khoản và phương thức, phiên bản hiệu lực; kiểm tra lại trước thu và trước giao.
- [ ] Từng hạn mức nêu rõ phạm vi, cách tính bằng/vượt ngưỡng và tác động của khoản nộp đã hoặc chưa được xác nhận.
- [ ] Danh sách kiện thay đổi buộc tính lại số tiền; nhận một phần chỉ được mở khi có phân bổ hợp lệ và không dùng để lách giới hạn.
- [ ] Gửi lại cùng sự kiện, lệnh thu hoặc mã bàn giao không phát sinh tác động lần hai; kiểm thử cả trùng theo ý nghĩa dù khác mã sự kiện quét.
- [ ] Giao dịch chưa rõ kết quả được chờ xác minh theo tham chiếu, không tự đánh thất bại hoặc thu lại bằng phương thức khác.
- [ ] Mất mạng áp dụng đúng chính sách không thu mới/không giao kiện còn phải thu; khôi phục mạng phải tra cứu trước khi thử lại.
- [ ] Bản tin sai thứ tự giữ cả thời điểm tại nguồn và tiếp nhận; hàng thực đã trao phải được ghi nhận cùng ngoại lệ, không sửa thời gian giả.
- [ ] Bằng chứng giao liên kết đúng tập kiện, phiên và người thực hiện; trả tiền xong nhưng chưa nhận kiện vẫn được biểu diễn riêng.
- [ ] Bảng kê nối được nhật ký quét, bằng chứng nhận, giao dịch và phân bổ; tách đã thu, đã nộp và đã chuyển COD.
- [ ] Kiểm đếm thiếu/thừa tạo chênh lệch cấp ca và người xử lý; không sửa tiền khách đã trả hay tự giảm COD của bên hưởng.
- [ ] Điều chỉnh, hoàn tiền và chuyển điểm giữ tham chiếu gốc, người có quyền cùng lịch sử; không xóa giao dịch hoặc lần giao đã xảy ra.

## Kết luận

Thu tiền tại điểm nhận là một lần chuyển trách nhiệm có hai dòng song hành: **trách nhiệm giữ và giao kiện**, cùng **trách nhiệm giữ và chuyển tiền**. Phân tích tốt bắt đầu từ các khoản phải thu rõ nguồn gốc, năng lực có hiệu lực của từng điểm và bằng chứng cho mỗi lần chuyển trạng thái. Khi nhận một phần, quét trùng, bản tin đến muộn, mất mạng hoặc lệch quỹ, hệ thống vẫn phải trả lời được: kiện nào đã trao, khoản nào thực thu, tiền đang do ai chịu trách nhiệm và ngoại lệ nào còn phải xử lý.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để tra cứu chuẩn và phạm vi kiểm soát, không thay thế ma trận năng lực, hợp đồng hoặc chính sách giả định của bài. Liên kết dẫn tới trang chính thức; tìm theo đúng tên tài liệu được nêu.

1. [GS1 — EPCIS và Core Business Vocabulary (CBV)](https://www.gs1.org/): tra cứu cách biểu diễn sự kiện truy xuất, đối tượng hàng, địa điểm và bước nghiệp vụ để thiết kế nhật ký quét cùng liên kết bàn giao; chuẩn sự kiện không tự chứng minh đã nhận tiền.
2. [UPU — Postal Payment Services Agreement](https://www.upu.int/): tra cứu văn kiện về dịch vụ thanh toán bưu chính và trách nhiệm trong luồng tiền; dùng để đặt câu hỏi về ủy quyền thu, thanh toán và đối soát, không suy ra mọi điểm nhận đều được cung ứng các dịch vụ đó.
3. [PCI Security Standards Council — PCI DSS](https://www.pcisecuritystandards.org/): tra cứu phạm vi bảo vệ dữ liệu thanh toán khi điểm hỗ trợ thẻ, phục vụ phân tích quyền thao tác và bằng chứng phù hợp; không coi ảnh thẻ hoặc lưu dữ liệu thẻ tùy tiện là yêu cầu bằng chứng giao nhận.
