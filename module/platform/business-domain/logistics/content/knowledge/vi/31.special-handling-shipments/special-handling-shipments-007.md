# Kiểm soát điều kiện trộn tải giữa các nhóm hàng không tương thích

> **Trọng tâm bài học:** Đặc tả điều kiện đi cùng chặng của các kiện hàng thông thường theo chính sách dịch vụ giả lập, dựa trên hiện diện và bằng chứng bàn giao. **Nguyên tắc cốt lõi:** Chỉ cấp quyền xếp sau khi kiểm tra cả kiện hiện diện, quyền còn hiệu lực và trường hợp chưa rõ; kế hoạch, trạng thái vận đơn hoặc tiền COD không thay thế xác nhận xếp và dỡ của từng kiện.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Mô hình hóa điều kiện trộn tải ở cấp **kiện hàng, chuyến xe và chặng vận chuyển**.
- Chuyển một chính sách dạng văn bản thành bảng quyết định có phiên bản, có thời điểm áp dụng và có chủ sở hữu.
- Phân biệt cảnh báo khi lập kế hoạch với quyền xếp và bằng chứng đã xếp hoặc đã dỡ thực tế.
- Đặc tả cách xử lý giao một phần, dỡ một phần, quét trùng, sự kiện đến sai thứ tự và mất kết nối mà không làm sai hiện trạng hàng.
- Liên kết nhật ký quét mã, biên bản bàn giao, bằng chứng giao hàng và bảng kê COD để nghiệm thu xuyên suốt luồng vận hành.

## 1. Bài toán nghiệp vụ và giới hạn của bài học

Một chuyến xe có thể nhận thêm kiện tại nhiều kho, dỡ một phần tại trạm trung chuyển rồi tiếp tục hành trình. Danh sách dự kiến xuất kho không nhất thiết giống danh sách thực tế còn trên xe. Vì vậy, kiểm tra “hai đơn này có được đi cùng nhau không?” tại lúc lập kế hoạch là chưa đủ. Hệ thống phải trả lời được câu hỏi cụ thể hơn:

> Với những kiện đã xác nhận hiện diện, những quyền xếp còn hiệu lực và những kiện chưa rõ đã dỡ hay chưa, kiện đang được yêu cầu xếp có vi phạm quy tắc của chặng sắp đi không?

Bài học tập trung vào phân tích nghiệp vụ logistics: xác định đối tượng kiểm soát, phạm vi áp dụng quy tắc, bằng chứng bàn giao, chuyển trạng thái và tiêu chí nghiệm thu. Không bàn về thiết kế phương tiện, cách chằng buộc, tính toán tải trọng hay lựa chọn giải pháp kỹ thuật bảo vệ hàng.

**Toàn bộ chính sách và dữ liệu bên dưới là tình huống giả lập của doanh nghiệp An Việt.** Các mặt hàng chỉ gồm đồ nội thất bằng gỗ, tác phẩm gốm trang trí và hàng vải đã đóng kiện. Đây là những đồ vật thông thường, không có tính chất nguy hiểm. Quy định không đi cùng nhau là chính sách dịch vụ và xử lý khiếu nại của doanh nghiệp trong tình huống học tập, không phải kết luận kỹ thuật hay quy định pháp luật áp dụng chung cho các mặt hàng này.

## 2. Chọn đúng đối tượng và phạm vi kiểm soát

### 2.1. Không dùng đơn hàng làm đơn vị trộn tải

| Đối tượng | Ý nghĩa trong nghiệp vụ | Vai trò đối với kiểm soát trộn tải |
|---|---|---|
| Đơn hàng | Yêu cầu mua hoặc gửi hàng của khách | Có thể gồm nhiều loại hàng, được chia thành nhiều kiện và nhiều vận đơn |
| Kiện hàng | Đơn vị vật lý có mã nhận diện được quét khi bàn giao | Là đơn vị xác định nhóm xử lý và sự hiện diện trên chuyến |
| Vận đơn | Hồ sơ vận chuyển gắn với cam kết giao nhận | Liên kết các kiện; không chứng minh tất cả kiện đang ở cùng một chỗ |
| Chuyến xe | Một lần vận hành theo hành trình được quản lý | Là đối tượng tập hợp các kiện đang được vận chuyển |
| Chặng | Phần hành trình giữa hai điểm dừng liên tiếp | Là phạm vi đánh giá việc các kiện cùng hiện diện |
| Lần giao | Một lần nhân viên thực hiện giao cho người nhận, có tập kiện và kết quả riêng | Có thể giao thành công một phần; không đồng nghĩa hoàn thành cả vận đơn |
| Bảng kê bàn giao | Danh sách hàng dự kiến hoặc đã xác nhận giữa các bên | Phải phân biệt bản kế hoạch với bản đã xác nhận thực tế |

Ví dụ, đơn `DH-101` có vận đơn `VD-501`, gồm hai kiện đồ gỗ `K-G01`, `K-G02` và một kiện vải `K-V01`. Nếu chỉ `K-V01` được chuyển sang xe khác, nhóm hàng của đơn vẫn không đổi, nhưng tập kiện trên từng xe đã thay đổi. Kiểm tra theo nhãn duy nhất của đơn sẽ không trả lời đúng kiện nào còn trên xe.

Một vận đơn cũng không thể được đánh dấu “đã dỡ hết” chỉ vì có một mã kiện thuộc vận đơn đó được quét dỡ. Hệ thống cần tổng hợp từ kết quả của từng kiện theo danh sách có hiệu lực.

### 2.2. Phạm vi chính sách giả lập

Doanh nghiệp quy định:

1. Quy tắc trộn tải áp dụng cho **toàn bộ kiện cùng hiện diện trên một chuyến, trong cùng một chặng**.
2. Đồ gỗ thuộc nhóm `GO` và tác phẩm gốm thuộc nhóm `GOM` không được cùng hiện diện trong phạm vi đó.
3. Hàng vải thuộc nhóm `VAI` được đi cùng một trong hai nhóm đã biết trên theo chính sách này.
4. Kiện chưa xác minh nhóm không được cấp quyền xếp.
5. Không có cơ chế điều phối viên tự bỏ qua lệnh cấm `GO`–`GOM` của phiên bản quy tắc này.
6. Hai nhóm không tương thích có thể đi trên **cùng mã chuyến nhưng khác chặng**, nếu có bằng chứng tất cả kiện của nhóm trước đã dỡ khỏi chuyến trước khi nhóm sau được xếp.

Không suy ra rằng một nhãn “đã phân khu” hoặc một ghi chú tự do trên bảng kê cho phép bỏ qua quy tắc toàn chuyến. Nếu doanh nghiệp muốn đổi phạm vi chính sách, đó là một thay đổi quy tắc cần được phê duyệt, có hiệu lực rõ ràng và được kiểm thử riêng.

**Chặng sau phải kế thừa kiện thực tế còn lại trên chuyến.** Không khởi tạo xe rỗng chỉ vì đã chuyển sang mã chặng mới, đã đến trạm, hoặc bảng kế hoạch ghi “dỡ toàn bộ tại trạm”.

## 3. Từ phân loại kiện đến bảng quyết định

### 3.1. Nhóm xử lý phải có căn cứ

Trong tình huống này, hồ sơ phân loại tối thiểu của một kiện gồm:

| Dữ liệu | Mục đích |
|---|---|
| Mã kiện | Gắn phân loại với đúng đơn vị vật lý |
| Nhóm xử lý | `GO`, `GOM`, `VAI` hoặc `CHUA_XAC_MINH` |
| Trạng thái xác minh | Phân biệt dữ liệu khách khai với dữ liệu đã được kho chấp nhận |
| Nguồn và người xác minh | Truy ngược phiếu tiếp nhận, kiểm tra tại kho hoặc biên bản điều chỉnh |
| Phiên bản phân loại, thời điểm hiệu lực | Giải thích quyết định đã được đưa ra theo dữ liệu nào |
| Liên kết vận đơn và lịch sử đổi mã | Tránh bỏ sót kiện khi chia kiện, đóng lại hoặc thay nhãn |

Không xác định nhóm chỉ bằng tên hàng viết tự do. “Bộ trang trí phòng khách” có thể chưa đủ để kết luận thuộc nhóm nào. Khi chưa xác minh được, kết quả đúng là chờ làm rõ, không phải tự chọn một nhóm dễ được đi cùng.

Nếu đóng lại một kiện thành hai kiện mới, phải có nghiệp vụ đóng mã cũ, tạo mã mới và liên kết nguồn gốc. Hai kiện mới cần có phân loại riêng. Không được để mã cũ và mã mới đồng thời được tính là ba kiện độc lập đang hiện diện. Việc tách kiện không tự tạo quyền đi cùng nhau và không làm mất lịch sử bàn giao.

Một kiện có nội dung thuộc nhiều nhóm không được mặc nhiên đổi thành `VAI` hoặc chọn nhóm “ưu tiên”. Trong chính sách giả lập này, kiện đó chuyển về chờ xác minh cách xử lý nghiệp vụ. Bài học không hướng dẫn cách đóng gói lại hoặc giải pháp kỹ thuật để làm cho nó tương thích.

### 3.2. Ma trận tương thích của phiên bản `R-03`

Ma trận đọc theo cặp nhóm của **hai kiện khác nhau** đang xét trong cùng phạm vi:

| Nhóm của kiện đề nghị xếp / Nhóm đã có hoặc đã giữ quyền xếp | GO | GOM | VAI | CHUA_XAC_MINH |
|---|---|---|---|---|
| GO | Cho phép | Cấm | Cho phép | Chờ xác minh |
| GOM | Cấm | Cho phép | Cho phép | Chờ xác minh |
| VAI | Cho phép | Cho phép | Cho phép | Chờ xác minh |
| CHUA_XAC_MINH | Chờ xác minh | Chờ xác minh | Chờ xác minh | Chờ xác minh |

Ma trận này đối xứng: `GO` gặp `GOM` và `GOM` gặp `GO` đều bị cấm. Nếu một chính sách khác có điều kiện theo chiều nghiệp vụ, phải mô tả riêng chiều đó; không tự giả định mọi bảng đều đối xứng.

**Tương thích không có tính bắc cầu.** `GO` đi cùng `VAI` được và `VAI` đi cùng `GOM` được không có nghĩa ba nhóm được đi cùng nhau. Tập có cả `GO` và `GOM` vẫn vi phạm.

“Cho phép” trong ma trận chỉ có nghĩa là **không vi phạm quy tắc trộn tải này**. Nó không thay thế việc kiểm tra đúng chuyến, đúng điểm bàn giao, phân công nhân sự hay các điều kiện dịch vụ khác.

### 3.3. Mỗi quy tắc cần nhiều hơn hai tên nhóm

Một bản ghi quy tắc nên thể hiện được:

- Mã, phiên bản và người có quyền ban hành.
- Phạm vi: toàn chuyến trên cùng chặng, không phải cùng kho hoặc cùng khách hàng.
- Cặp nhóm và kết quả: cho phép, cấm hoặc chờ xác minh.
- Thời điểm bắt đầu, kết thúc hiệu lực và nguyên tắc áp dụng cho chuyến đang chạy.
- Mức chặn: cảnh báo khi lập kế hoạch; chặn khi cấp quyền xếp và xác nhận xuất phát.
- Mã lý do, thông điệp cho người vận hành và bằng chứng phải lưu.
- Chính sách ngoại lệ. Với `R-03`, cặp `GO`–`GOM` không có quyền ghi đè tại khâu xếp.

Khi thay đổi quy tắc giữa ca, không âm thầm tính lại lịch sử rồi sửa kết quả cũ. Quyết định cũ phải giữ phiên bản đã dùng. Quyền xếp chưa thực hiện phải được rà lại theo chính sách hiệu lực đã công bố; chuyến đang có hàng cần một luồng xử lý ảnh hưởng riêng, không bị hệ thống tự ghi nhận là đã dỡ hàng.

## 4. Kiểm soát xuyên suốt từ kế hoạch đến bàn giao

### 4.1. Tách bốn tập dữ liệu

Một nguồn sai lệch phổ biến là dùng chung một danh sách cho cả “dự kiến đi”, “được xếp” và “đã có trên xe”. Cần tách:

| Tập | Nội dung | Tác động tới quyết định |
|---|---|---|
| Dự kiến | Kiện trong kế hoạch, chưa có quyền xếp còn hiệu lực | Dùng phát hiện xung đột sớm; không chứng minh hiện diện |
| Giữ quyền xếp | Kiện có quyền xếp còn hiệu lực cho đúng chuyến và chặng | Được tính khi ngăn hai yêu cầu đồng thời nhận quyền trái nhau |
| Hiện diện đã xác nhận | Kiện có bàn giao xếp hợp lệ, chưa có bàn giao dỡ hợp lệ | Bắt buộc tính vào tập kiểm tra |
| Chưa rõ hiện diện | Có bằng chứng mâu thuẫn, sự kiện chưa đối soát hoặc không rõ đã dỡ | Không được bỏ qua để cho phép nhóm xung đột vào chuyến |

Một kiện có thể có cả quyền xếp và xác nhận hiện diện trong quá trình chuyển tiếp, nhưng khi tính tập phải khử trùng theo mã kiện. Không tăng số kiện chỉ vì kiện xuất hiện ở hai nguồn dữ liệu.

Hết hạn quyền xếp chỉ giải phóng một quyền **chưa thực hiện**. Nếu đã có xác nhận xếp hoặc dấu hiệu hàng đã được xếp nhưng chưa rõ kết quả, không được coi hết hạn là bằng chứng hàng đã rời xe.

### 4.2. Luồng nghiệp vụ đề xuất

1. **Tiếp nhận:** tạo hoặc nhận mã kiện; xác minh nhóm xử lý; lưu nguồn phân loại.
2. **Lập kế hoạch:** đối chiếu các nhóm dự kiến cùng chặng; hiển thị xung đột trước khi chuyển hàng ra điểm bàn giao.
3. **Yêu cầu xếp:** quét đúng mã kiện vào đúng chuyến và chặng; xác định phiên bản phân loại, quy tắc và bảng kê.
4. **Cấp quyền:** kiểm tra với hiện diện đã xác nhận, quyền xếp còn hiệu lực và các trường hợp chưa rõ. Nếu đạt, ghi nhận một quyền xếp có phạm vi và điều kiện hiệu lực cụ thể.
5. **Xác nhận xếp:** chỉ ghi đã xếp khi có bằng chứng bàn giao thực tế hợp lệ. Liên kết xác nhận này với quyền xếp; không dùng ảnh màn hình “được phép” thay cho xác nhận.
6. **Trước xuất phát:** đối chiếu tập hiện diện thực tế với bảng kê đã chốt, xử lý quyền chưa dùng và mọi trường hợp chưa rõ. Không cho xác nhận xuất phát khi còn xung đột hoặc hiện diện chưa được làm rõ theo chính sách này.
7. **Dỡ tại điểm dừng:** xác nhận từng kiện; ghi bên giao, bên nhận, vị trí và thời điểm. Cập nhật tập còn lại trên chuyến từ các kiện thực tế đã dỡ.
8. **Nhận thêm tại trạm:** chạy lại kiểm tra với tập còn lại, không chỉ với danh sách mới nhận tại trạm.
9. **Giao hoặc hoàn:** liên kết từng kiện với lần giao, bằng chứng giao hàng hoặc bàn giao hoàn. Việc chuyển sang chuyến hoàn cũng là một yêu cầu xếp mới cần kiểm tra lại.

Nhật ký quyết định phải giải thích được không chỉ “bị chặn”, mà còn **bị chặn bởi kiện nào, ở phạm vi nào, theo phiên bản nào**. Người vận hành không nên phải đoán từ màu đỏ trên màn hình.

### Sơ đồ kiểm soát một yêu cầu xếp

```mermaid
flowchart TD
    A["Quét kiện vào đúng chuyến và chặng"] --> B{"Nhóm đã xác minh?"}
    B -->|Chưa| C["Chờ phân loại và lưu lý do"]
    B -->|Rồi| D["Đối chiếu hiện diện, quyền còn hiệu lực và trường hợp chưa rõ"]
    D --> E{"Có xung đột hoặc chưa đủ căn cứ?"}
    E -->|Có| F["Chặn cấp quyền và mở việc đối soát phù hợp"]
    E -->|Không| G["Giữ quyền xếp đúng phạm vi và phiên bản"]
    G --> H["Bàn giao xếp thực tế có bằng chứng hợp lệ"]
    H --> I["Ghi hiện diện của đúng kiện một lần"]
    I --> J["Đối chiếu bảng kê trước xuất phát"]
    J --> K["Dỡ và bàn giao từng kiện tại điểm dừng"]
    K --> L{"Bằng chứng dỡ đã hợp lệ?"}
    L -->|Chưa| M["Giữ trong tập kiểm soát và chờ đối soát"]
    L -->|Rồi| N["Kết thúc hiện diện đúng kiện, kế thừa phần còn lại"]
    M --> D
    N --> D
```

Sơ đồ thể hiện luồng bình thường và nhánh chờ xác minh. Mũi tên từ bàn giao xếp sang hiện diện chỉ được đi qua khi quyền và bằng chứng hợp lệ; nếu có báo cáo đã xếp trái quy tắc, dùng luồng sai lệch tại mục 5.2, không bỏ mất dấu hàng. Vòng quay lại bước đối chiếu phục vụ yêu cầu tiếp theo, không tự cấp quyền mới sau mỗi lần dỡ.

### 4.3. Quyết định phải nhất quán khi nhiều người quét

Giả sử hai nhân viên cùng quét vào một chuyến đang rỗng: một người yêu cầu xếp `GO`, người kia yêu cầu xếp `GOM`. Nếu cả hai cùng đọc ảnh chụp “xe rỗng” rồi được chấp nhận riêng, quy tắc đã bị phá vỡ dù từng lần kiểm tra đều trả kết quả xanh.

Yêu cầu nghiệp vụ là: **hai quyết định cấp quyền cạnh tranh trên cùng phạm vi phải được kiểm tra và ghi nhận nhất quán; không được đồng thời tạo hai quyền trái nhau**. Sau khi một quyền được giữ, yêu cầu còn lại phải đánh giá trên trạng thái mới. BA cần nêu kết quả quan sát được này và tiêu chí nghiệm thu; lựa chọn cơ chế triển khai thuộc đội kỹ thuật.

Quyền xếp cũng không được sử dụng sang xe khác, sang chặng khác hoặc sau khi dữ liệu nền làm quyền đó mất hiệu lực. Đổi chuyến trên màn hình không được mang theo một dấu xanh cũ.

## 5. Mô hình trạng thái và bằng chứng

### 5.1. Không gộp mọi thứ vào một trạng thái vận đơn

Cần quản lý riêng ít nhất ba chiều:

| Chiều | Ví dụ giá trị | Lý do phải tách |
|---|---|---|
| Tính hợp lệ để xếp | Chờ phân loại, bị chặn, có quyền xếp, quyền hết hiệu lực | Được phép không có nghĩa đã xếp |
| Hiện diện trên chuyến | Chưa xếp, đã xác nhận xếp, chưa rõ hiện diện, đã xác nhận dỡ | Trực tiếp quyết định tập cần kiểm tra trộn tải |
| Kết quả giao và tiền | Chưa giao, giao một phần, giao đủ; COD chờ đối soát hoặc đã khớp | Giao hàng và thu tiền là hai loại kết quả, không thay thế bằng chứng hiện diện |

Ví dụ, một kiện có thể đã giao thành công với bằng chứng hợp lệ nhưng phần tiền thu đang chờ đối soát. Điều đó không làm kiện “quay lại trên xe”. Ngược lại, bảng kê COD đã khớp không chứng minh kiện đã được giao hoặc đã dỡ khỏi chuyến.

### 5.2. Các chuyển đổi cần được đặc tả

| Sự kiện/yêu cầu | Điều kiện | Kết quả hợp lệ | Không được làm |
|---|---|---|---|
| Đề nghị cấp quyền xếp | Phân loại đã xác minh; đúng phạm vi; không có xung đột | Tạo quyền xếp và lưu quyết định | Ghi ngay “đã xếp” |
| Xác nhận xếp | Quyền còn hợp lệ và có bàn giao thực tế đúng kiện, đúng chuyến | Tạo hiện diện đã xác nhận | Tăng số kiện nhiều lần từ quét trùng |
| Hủy quyền chưa dùng | Không có xác nhận hoặc nghi vấn đã xếp | Giải phóng quyền, giữ lịch sử | Xóa kiện đang hiện diện |
| Xác nhận dỡ | Có hiện diện liên quan và bằng chứng bàn giao hợp lệ | Kết thúc hiện diện của đúng kiện tại điểm dỡ | Dỡ cả vận đơn từ một mã kiện |
| Nhận sự kiện mâu thuẫn | Không thể xác định chuỗi bàn giao nhất quán | Đưa vào đối soát, chặn quyết định có thể xung đột | Gán hiện trạng chỉ theo bản tin đến cuối cùng |
| Sửa nhóm sau khi xếp | Có hồ sơ điều chỉnh được duyệt | Giữ lịch sử cũ, đánh giá ảnh hưởng hiện tại, mở xử lý nếu xuất hiện xung đột | Sửa nhãn và xóa cảnh báo mà không đối chiếu hàng |
| Xác nhận giao một phần | Có kết quả của từng kiện trong lần giao | Hoàn tất kiện có bằng chứng; kiện còn lại giữ hiện trạng tương ứng | Đóng toàn bộ vận đơn hoặc giải phóng tất cả kiện |

Khi phát hiện sự kiện cho thấy kiện đã bị xếp trái quy tắc trong thực tế, hệ thống phải giữ sự kiện và mở xử lý sai lệch. Chỉ trả về lỗi “không hợp lệ” rồi không ghi nhận dấu hiệu hiện diện sẽ khiến báo cáo tiếp tục mô tả sai chiếc xe đang có gì.

### 5.3. Dữ liệu tối thiểu của sự kiện và quyết định

Một nhật ký có thể phục vụ đối soát nếu lưu được:

- Mã sự kiện, loại thao tác, mã thiết bị hoặc nguồn phát sinh, người thao tác.
- Mã kiện, vận đơn, chuyến, điểm bàn giao và chặng hoặc ngữ cảnh chuyển chặng.
- Thời điểm thao tác tại hiện trường và thời điểm hệ thống nhận được bản tin.
- Số thứ tự hoặc tham chiếu sự kiện trước trong cùng phiên bàn giao, nếu quy trình có sử dụng.
- Phiên bản bảng kê, phân loại và quy tắc dùng để quyết định.
- Mã yêu cầu hoặc quyền xếp; kết quả chấp nhận, chặn, trùng hoặc chờ đối soát.
- Các kiện gây xung đột và mã lý do.
- Tham chiếu biên bản bàn giao, xác nhận của bên nhận hoặc bằng chứng giao hàng phù hợp với thao tác.
- Dấu vết điều chỉnh: người duyệt, lý do, bản ghi bị thay thế và bằng chứng bổ sung.

Không phải mọi lần quét đều là một bàn giao. Quét kiểm đếm trong kho, quét đề nghị xếp và quét xác nhận bàn giao là ba mục đích khác nhau. Mỗi loại phải có ý nghĩa rõ trong hợp đồng dữ liệu với ứng dụng kho và ứng dụng giao nhận.

## 6. Xử lý những tình huống làm sai tập hiện diện

### 6.1. Quét trùng và gửi lại bản tin

Có hai dạng cần kiểm soát:

- **Gửi lại cùng sự kiện:** thiết bị gửi lại bản tin vì chưa nhận phản hồi. Cùng mã sự kiện phải trả về kết quả đã ghi nhận, không tạo thêm hiện diện hoặc thêm dòng bàn giao có hiệu lực.
- **Quét lại thành sự kiện mới:** người dùng quét lần nữa nên mã sự kiện khác, nhưng vẫn là cùng kiện, cùng chuyến và cùng lần bàn giao chưa kết thúc. Hệ thống nhận diện hành động nghiệp vụ đã hoàn tất; lưu dấu quét nếu cần nhưng không cộng thêm một kiện.

Khóa nhận diện không chỉ là mã kiện trên toàn hệ thống. Sau khi đã dỡ và bàn giao sang một chuyến khác, kiện cần một lần xếp hợp lệ mới. Nếu chặn mọi lần xếp tiếp theo của cùng mã kiện là “trùng”, hệ thống sẽ không hỗ trợ được trung chuyển hoặc hoàn hàng.

### 6.2. Bản tin đến sai thứ tự

Ví dụ, hệ thống nhận xác nhận dỡ trước khi nhận bản tin xác nhận xếp do thiết bị gửi chậm. Không áp dụng nguyên tắc “bản tin nhận cuối cùng quyết định trạng thái”: nếu làm vậy, khi bản tin xếp đến muộn, kiện có thể bị coi là đang trên xe mặc dù đã bàn giao xuống trạm.

Cũng không chỉ sắp theo đồng hồ thiết bị rồi tin hoàn toàn vào kết quả. Cần đối chiếu chuyến, điểm bàn giao, tham chiếu quyền xếp, chuỗi sự kiện và bằng chứng của bên nhận. Khi chưa đủ để tái dựng một chuỗi hợp lệ, đánh dấu chờ đối soát. Sau khi đủ bằng chứng, cập nhật hiện trạng theo chuỗi nghiệp vụ được xác nhận và lưu quá trình xử lý bản tin muộn.

Trạng thái “chưa rõ hiện diện” phải được đưa vào quyết định xếp tiếp theo. Đây không phải một trạng thái có thể loại khỏi truy vấn để làm danh sách gọn hơn.

### 6.3. Mất kết nối

Chính sách giả lập áp dụng nguyên tắc rõ ràng:

- Thiết bị mất kết nối có thể ghi nhận quan sát và ý định thao tác để đồng bộ sau.
- Thiết bị không được tự cấp quyền xếp mới hoặc xác nhận xuất phát dựa trên bản sao cũ của danh sách hàng.
- Người vận hành giữ kiện đang đề nghị xếp ở bước chờ xác nhận, không dùng kết quả kiểm tra cũ làm quyền mới.
- Quan sát dỡ được ghi ngoại tuyến chưa tự giải phóng tập kiểm tra trên hệ thống trung tâm. Sau khi đồng bộ, sự kiện phải qua kiểm tra chuỗi bàn giao và bằng chứng theo quy trình.
- Nếu có dấu hiệu thao tác vật lý đã xảy ra dù chưa được xác nhận, phải ghi nhận sai lệch và kiểm tra hiện trường. Không được sửa lịch sử thành “chưa từng xếp” để hợp thức hóa bảng kê.

Yêu cầu này có thể làm chậm bàn giao khi mất mạng. Đó là đánh đổi vận hành cần được chủ quy trình chấp nhận, đào tạo và đo lường, thay vì để người dùng tự phát bỏ qua kiểm soát.

### 6.4. Dỡ một phần, giao một phần và hàng hoàn

**Dỡ một phần tại trạm:** nếu vận đơn có hai kiện `GO` nhưng chỉ một kiện đã dỡ, kiện còn lại vẫn làm chặn yêu cầu xếp `GOM`. Dòng tổng hợp “đã đến trạm” hoặc “đã nhận vận đơn” không đủ để giải phóng cả nhóm.

**Giao một phần tại người nhận:** một lần giao gồm ba kiện nhưng chỉ hai kiện có bằng chứng giao thành công thì chỉ hai kiện đó được kết thúc hiện diện theo quy trình giao hàng. Kiện còn lại phải có trạng thái rõ: còn với nhân viên giao, đã bàn giao tại điểm lưu giữ, hoặc chờ xác minh. Không suy ra “đơn đã giao” là cả ba kiện đều đã rời chuyến.

**Chuyển hoàn:** kiện không giao được không biến mất khỏi tập hiện diện khi vận đơn chuyển sang “yêu cầu hoàn”. Cần bằng chứng bàn giao thực tế cho chuyến hoàn, và chuyến hoàn phải kiểm tra nhóm hàng như mọi chuyến khác.

### 6.5. COD không phải bằng chứng dỡ hàng

Ví dụ độc lập: vận đơn `VD-COD-09` có hai kiện, `K-C09A` được giao và `K-C09B` chưa giao. Chính sách của ca giả lập đã phân bổ COD theo kiện: `K-C09A` là **600.000 đồng**, `K-C09B` là **400.000 đồng**; chỉ thu phần của kiện đã giao. Bằng chứng giao hàng hợp lệ của lần giao `LG-09` xác nhận `K-C09A`; nhật ký bàn giao cho biết `K-C09B` vẫn còn trên chuyến.

Nếu nhân viên kê đã thu **550.000 đồng**, số thiếu của lần giao là **50.000 đồng** so với nghĩa vụ 600.000 đồng. Hệ thống cần đồng thời thể hiện:

- `K-C09A` đã giao theo bằng chứng của lần giao `LG-09`.
- `K-C09B` chưa giao và vẫn thuộc tập hiện diện của chuyến.
- COD của phần đã giao đang lệch 50.000 đồng và cần đối soát.
- Phần 400.000 đồng của kiện chưa giao chưa phát sinh nghĩa vụ thu trong lần giao này; không cộng nó vào số thiếu đã thu.

Nếu bên gửi chưa chấp thuận giao một phần hoặc chưa có quy tắc phân bổ COD thì không được tự dùng tỷ lệ số kiện để chia tiền. Đây là điều kiện phải được làm rõ trong nghiệp vụ giao hàng, không phải vấn đề có thể giải quyết bằng ma trận trộn tải.

## 7. Sản phẩm mẫu: kiểm soát một chuyến xuyên chặng

### 7.1. Dữ kiện

Chuyến `CX-08` đi qua **Kho A → Trạm B → Điểm C**. Hai chặng là `A-B` và `B-C`. Chính sách `R-03` có hiệu lực trong toàn bộ tình huống; tất cả phân loại trong bảng đã được xác minh.

| Kiện | Vận đơn | Nhóm | Kế hoạch trên CX-08 |
|---|---|---|---|
| K-G01 | VD-501 | GO | Xếp tại A, dỡ tại B |
| K-G02 | VD-501 | GO | Xếp tại A, dỡ tại B |
| K-V01 | VD-501 | VAI | Xếp tại A, tiếp tục đến C |
| K-S01 | VD-502 | GOM | Nhận thêm tại B, đi đến C |

Ba kiện đầu đã có xác nhận xếp hợp lệ tại A. Khi tới B, không có quyền xếp còn hiệu lực cho kiện khác và không có sai lệch ngoài những sự kiện nêu dưới đây. Việc dỡ tại B là bàn giao trung chuyển, **không phải bằng chứng giao hàng cho người nhận**. Để khép kín ca mẫu, giả định sau khi đi B-C, K-V01 và K-S01 đều được bên nhận tại điểm C xác nhận dỡ hợp lệ; không có hàng nhận thêm hoặc sai lệch khác. Đây vẫn là bàn giao vận chuyển, chưa khẳng định giao thành công cho khách hàng và chưa có dữ kiện COD.

### 7.2. Diễn biến và quyết định

| Bước | Dữ kiện được xác nhận tại thời điểm quyết định | Kết quả cần có |
|---|---|---|
| 1 | Kế hoạch ghi cả K-G01 và K-G02 dỡ tại B, nhưng chưa có xác nhận dỡ | Chặn yêu cầu xếp K-S01; hai kiện GO vẫn phải được tính |
| 2 | Bên nhận tại B đã xác nhận dỡ K-G01, chưa nhận K-G02 | Tiếp tục chặn K-S01; chỉ K-G01 được loại khỏi tập hiện diện |
| 3 | K-G01 bị quét dỡ lần nữa | Không tạo một lần dỡ cho K-G02, không giảm số kiện GO còn lại |
| 4 | Nhận đủ xác nhận dỡ hợp lệ của K-G02; không còn sai lệch chưa rõ | Tập còn lại chỉ có K-V01; có thể cấp quyền xếp K-S01 nếu các điều kiện khác đạt |
| 5 | Có xác nhận xếp thực tế K-S01 theo quyền vừa cấp | Bảng kê chặng B-C phản ánh K-V01 và K-S01; không còn K-G01, K-G02 |
| 6 | Đến C, bên nhận xác nhận dỡ hợp lệ K-V01 và K-S01 | Kết thúc hiện diện của hai kiện tại C; tập hiện diện cuối chuyến rỗng, nhưng chưa tự đóng kết quả giao cho khách hoặc COD |

Ở bước 4, “có thể cấp quyền” chưa có nghĩa K-S01 đã ở trên xe. Bước 5 mới tạo bằng chứng hiện diện. Bảng kê dự kiến và bảng kê thực tế có thể cùng tồn tại nhưng phải được gắn nhãn rõ ràng.

Nếu ở bước 4 chỉ nhận được tin nhắn “đã dỡ xong” nhưng chưa có bằng chứng bàn giao theo chính sách, yêu cầu vẫn chưa đạt. Nhân viên cần hoàn tất xác nhận hoặc mở đối soát; không sửa thủ công số kiện còn lại từ 1 thành 0.

### 7.3. Bộ sản phẩm đầu ra hoàn chỉnh

Bộ đặc tả bàn giao cho kho, điều phối và kiểm thử gồm ma trận R-03 tại mục 3.2, các quyết định dưới đây và tiêu chí AC-01, AC-02, AC-03 tại mục 8.2. Các mã bằng chứng sau là mã minh họa riêng của ca, không phải dữ liệu sản xuất.

| Hồ sơ đầu ra | Nội dung chốt | Bằng chứng hoặc điều kiện liên kết |
|---|---|---|
| Bảng kê thực tế A-B | K-G01, K-G02, K-V01; không có K-S01 | Xác nhận xếp tại A của từng kiện; lưu nguyên lịch sử chặng A-B |
| Quyết định chặn tại B sau khi dỡ K-G01 | Không cấp quyền cho K-S01; kiện cản là K-G02 nhóm GO | Nhật ký yêu cầu ghi CX-08/B-C, R-03 và phân loại đã xác minh; BB-B-G01 chỉ kết thúc hiện diện K-G01 |
| Quyết định cấp quyền PX-08-S01 | K-S01 được giữ quyền trên CX-08/B-C; chưa được tính là đã xếp | BB-B-G02 kết thúc hiện diện K-G02; không còn quyền GO hoặc trường hợp chưa rõ; tập đang có chỉ là K-V01 |
| Bảng kê thực tế B-C | K-V01, K-S01 | BB-B-S01 xác nhận xếp K-S01, tham chiếu PX-08-S01; bên giao và bên nhận xác nhận đúng kiện |
| Bàn giao cuối chuyến tại C | K-V01, K-S01 đã dỡ; tập hiện diện trên CX-08 rỗng | BB-C-V01 và BB-C-S01 hợp lệ; không dùng kết quả này để tự ghi đã giao cho khách hoặc đã thu COD |

Với mỗi mã bằng chứng, hồ sơ thực tế phải chứa đủ người giao, người nhận, địa điểm, thời điểm thao tác và thời điểm tiếp nhận theo mục 5.3; tên mã tự nó không chứng minh bàn giao. Quyết định cấp quyền còn phải lưu phiên bản bảng kê và phân loại đang dùng, không chỉ lưu R-03.

Ba lựa chọn thiết kế quyết định tính đúng của sản phẩm:

1. **Đánh giá theo từng kiện:** BB-B-G01 không giải phóng K-G02 dù cùng VD-501. Nhờ vậy nhánh dỡ một phần vẫn chặn đúng, thay vì dùng trạng thái tổng hợp để xóa cả nhóm GO.
2. **Giữ riêng quyền và hiện diện:** PX-08-S01 chỉ ngăn yêu cầu cạnh tranh; BB-B-S01 mới xác lập hàng đã xếp. Nếu quyền chưa dùng hết hiệu lực, không xuất hiện một lần dỡ giả để cân bằng bảng kê.
3. **Giữ lịch sử theo chặng:** bảng kê A-B không đổi khi có bàn giao tại B hoặc C. Điều này cho phép truy lại trách nhiệm trên từng đoạn mà không mô tả K-S01 là đã đi từ A.

**Nhánh biên cần nghiệm thu:** nếu thiếu BB-B-G02 hoặc chỉ có lời báo đã dỡ, không phát PX-08-S01; giữ K-G02 trong tập kiểm soát và chuyển giám sát đối soát. Sau khi bổ sung bằng chứng hợp lệ mới đánh giá lại bằng một quyết định mới, không sửa quyết định chặn cũ thành cho phép.

### 7.4. Câu hỏi BA phải chốt với các bên

- Ai có quyền xác minh nhóm tại tiếp nhận? Ai được sửa sau khi kiện đã xếp?
- Bằng chứng nào xác lập đã dỡ ở trạm: quét của bên giao, bên nhận hay biên bản hai bên theo quy trình đã duyệt?
- Khi bảng kê thiếu một kiện nhưng có bằng chứng hiện diện, ai chịu trách nhiệm đối soát trước xuất phát?
- Quyền xếp hết hiệu lực khi nào, và thay đổi nào bắt buộc kiểm tra lại?
- Nếu người dùng báo đã thao tác ngoài hệ thống, ai xác minh hiện trạng và ai phê duyệt điều chỉnh?
- Khi chặng đổi điểm dừng, tập kiện kế thừa và những quyền xếp chưa dùng được xử lý ra sao?

Không cần đưa mọi câu trả lời vào một cột trạng thái. Cần ghi thành quy tắc, vai trò, điều kiện và bằng chứng tương ứng để người vận hành biết việc tiếp theo của mình.

## 8. Đặc tả yêu cầu có thể nghiệm thu

### 8.1. Quy tắc nghiệp vụ cốt lõi

| Mã | Yêu cầu |
|---|---|
| BR-01 | Mỗi quyết định xếp dùng nhóm đã xác minh của kiện, đúng phạm vi chuyến/chặng và phiên bản quy tắc áp dụng |
| BR-02 | Không cấp quyền xếp nếu tạo ra cặp GO–GOM với kiện đang hiện diện, đang giữ quyền hoặc chưa rõ hiện diện liên quan |
| BR-03 | Không xác nhận xuất phát nếu còn cặp bị cấm hoặc sai lệch hiện diện chưa được xử lý theo chính sách |
| BR-04 | Chỉ bằng chứng dỡ hợp lệ của đúng kiện mới kết thúc hiện diện; bảng kế hoạch không thực hiện việc này |
| BR-05 | Cùng một hành động bàn giao có hiệu lực không được cộng hoặc trừ nhiều lần vì quét trùng |
| BR-06 | Khi đổi chuyến, chặng hoặc phân loại ảnh hưởng quyền xếp, phải đánh giá lại; kết quả cũ không được mang sang mặc định |
| BR-07 | Bản tin sai thứ tự hoặc mất kết nối không được làm mất dấu kiện; trường hợp chưa chắc chắn phải có luồng đối soát |
| BR-08 | Giao một phần, hoàn hàng và COD được quản lý theo từng kiện/lần giao; không suy diễn hiện diện từ trạng thái tổng hợp hoặc tiền |
| BR-09 | Mọi chặn, cho phép và điều chỉnh đều có mã lý do, phiên bản dữ liệu, người thực hiện và dấu vết bằng chứng |

### 8.2. Các tiêu chí nghiệm thu mẫu

**AC-01 — Chặn cặp không tương thích**

- Cho trước chuyến có một kiện `GO` đã xác nhận xếp và chưa dỡ.
- Khi đề nghị xếp một kiện `GOM` vào chặng mà kiện `GO` vẫn hiện diện.
- Thì không tạo quyền xếp; thông báo chỉ ra mã kiện `GO`, phạm vi xung đột và quy tắc `R-03`; không thay đổi hiện diện của hai kiện.

**AC-02 — Dỡ một phần không giải phóng cả vận đơn**

- Cho trước hai kiện `GO` cùng vận đơn đang trên chuyến.
- Khi chỉ một kiện được xác nhận dỡ tại trạm.
- Thì quyền xếp `GOM` vẫn bị chặn bởi kiện còn lại; trạng thái tổng hợp phải cho thấy dỡ một phần.

**AC-03 — Cùng chuyến nhưng không cùng chặng**

- Cho trước tất cả kiện `GO` đã dỡ hợp lệ tại B, không còn quyền `GO` chưa dùng hoặc sai lệch chưa rõ; chỉ còn `VAI`.
- Khi đề nghị xếp `GOM` cho B-C.
- Thì kiểm tra trộn tải đạt; sau xác nhận xếp thực tế, `GOM` xuất hiện trên B-C nhưng không được chèn ngược vào danh sách thực tế A-B.

**AC-04 — Kiện chưa xác minh**

- Cho trước một kiện có nhãn khai báo nhưng chưa được xác minh nhóm.
- Khi yêu cầu xếp dù xe đang rỗng.
- Thì không cấp quyền; lý do là chờ phân loại, không hiển thị “tương thích vì xe rỗng”.

**AC-05 — Quét trùng hai cấp**

- Cho trước một lần xếp đã hoàn tất.
- Khi gửi lại đúng mã sự kiện, rồi quét thêm thành mã sự kiện mới nhưng cùng hành động bàn giao.
- Thì số kiện hiện diện không tăng; hệ thống phân biệt phản hồi gửi lại và hành động đã hoàn tất; vẫn giữ dấu vết phục vụ đối soát.

**AC-06 — Xếp đồng thời**

- Cho trước chuyến rỗng và hai yêu cầu đồng thời cho `GO` và `GOM` cùng phạm vi.
- Khi hệ thống xử lý các yêu cầu.
- Thì không được tồn tại đồng thời hai quyền xếp có hiệu lực trái nhau; yêu cầu không được cấp quyền nhận lý do theo trạng thái đã cập nhật.

**AC-07 — Bản tin dỡ đến trước bản tin xếp**

- Cho trước hệ thống nhận bản tin dỡ nhưng thiếu bản tin xếp liên quan.
- Khi bản tin xếp đến muộn.
- Thì không lấy thứ tự nhận để ghi đè hiện trạng. Hệ thống đối chiếu chuỗi và bằng chứng; khi chuỗi được xác nhận đầy đủ, hiện trạng cuối là đã dỡ. Nếu chưa đủ bằng chứng, giữ chờ đối soát và không giải phóng nhóm xung đột.

**AC-08 — Ngoại tuyến**

- Cho trước thiết bị chỉ có danh sách cũ và mất kết nối.
- Khi quét yêu cầu xếp mới hoặc ghi quan sát dỡ.
- Thì ứng dụng không hiển thị quyền xếp cuối cùng; quan sát dỡ chưa giải phóng tập kiểm tra trung tâm. Sau đồng bộ phải có kết quả đối soát trước khi quyết định phụ thuộc vào lần dỡ đó được chấp nhận.

**AC-09 — Thay đổi phân loại sau khi có hàng**

- Cho trước chuyến có `GO` và một kiện được phân loại `VAI`.
- Khi điều chỉnh được duyệt xác nhận kiện thứ hai thực ra thuộc `GOM`.
- Thì lưu lịch sử phân loại, đánh dấu xung đột hiện tại và chặn xếp thêm hoặc xuất phát theo quy trình; không giả lập sự kiện dỡ để làm tập hàng hợp lệ.

**AC-10 — Giao một phần và lệch COD**

- Cho trước dữ kiện độc lập của `VD-COD-09` tại mục 6.5.
- Khi xác nhận bằng chứng giao `K-C09A` và bảng kê thu 550.000 đồng.
- Thì chỉ `K-C09A` hoàn tất giao; `K-C09B` vẫn hiện diện; chênh lệch của phần đã giao là thiếu 50.000 đồng; không biến 400.000 đồng chưa đến lượt thu thành khoản thất thu của lần giao.

**AC-11 — Thao tác thực tế trái quy tắc**

- Cho trước một báo cáo kèm bằng chứng cho thấy `GOM` đã được xếp khi còn `GO` trên xe.
- Khi hệ thống tiếp nhận báo cáo.
- Thì giữ bằng chứng, mở sai lệch, thể hiện hiện diện chưa được giải quyết và chặn bước phụ thuộc; không chỉ từ chối bản tin rồi tiếp tục hiển thị xe hợp lệ.

**AC-12 — Đổi chuyến và hàng hoàn**

- Cho trước kiện có quyền xếp ở chuyến thứ nhất hoặc có yêu cầu hoàn.
- Khi chuyển kiện sang chuyến thứ hai.
- Thì phải có kiểm tra và bàn giao đúng chuyến thứ hai; quyền cũ và trạng thái “yêu cầu hoàn” không thay thế lần xếp mới.

## 9. Trách nhiệm, màn hình và chỉ số theo dõi

### 9.1. Ai phải làm gì khi bị chặn?

| Vai trò | Trách nhiệm chính trong tình huống |
|---|---|
| Nhân viên tiếp nhận | Xác minh nhóm, xử lý thiếu thông tin trước bàn giao xếp |
| Nhân viên kho bàn giao | Quét đúng thao tác, đúng kiện; không dùng quét kiểm đếm thay bàn giao |
| Bên nhận trên chuyến hoặc tại trạm | Xác nhận tập kiện thực nhận, ghi nhận thiếu và dỡ một phần |
| Điều phối | Điều chỉnh kế hoạch hoặc chọn chuyến khác theo chính sách; không bỏ qua cặp cấm |
| Người phụ trách quy tắc | Ban hành phiên bản, thời điểm hiệu lực, điều kiện áp dụng khi thay đổi |
| Giám sát đối soát | Xử lý hiện diện chưa rõ dựa trên bằng chứng, phê duyệt điều chỉnh có lịch sử |
| Đối soát COD | Xác nhận nghĩa vụ thu, số thực thu và chênh lệch theo lần giao |

Một thông báo hữu ích nên nêu: “Không cấp quyền xếp K-S01 lên CX-08, chặng B-C. K-G02 nhóm GO chưa có xác nhận dỡ hợp lệ tại B. Quy tắc R-03 cấm GO–GOM. Cần hoàn tất bàn giao dỡ hoặc điều chỉnh kế hoạch.” Không chỉ viết “Hàng không tương thích”.

Các góc nhìn quan trọng gồm danh sách dự kiến, quyền xếp còn hiệu lực, tập hiện diện, danh sách chưa rõ và lịch sử quyết định. Người dùng phải nhận ra được dữ liệu nào đã xác nhận và dữ liệu nào mới là dự kiến.

### 9.2. Chỉ số không khuyến khích né kiểm soát

- Số yêu cầu bị chặn theo nguyên nhân: cặp cấm, chưa phân loại, chưa rõ hiện diện, dữ liệu sai phạm vi.
- Số xung đột phát hiện ở kế hoạch so với sau khi hàng đã được xếp thực tế.
- Thời gian từ mở đến đóng đối soát hiện diện, tách theo trạm và nguồn dữ liệu.
- Số thao tác vật lý không khớp bảng kê; số điều chỉnh phải dùng bằng chứng bổ sung.
- Số quyền hết hiệu lực chưa được giải quyết và số sự kiện ngoại tuyến đang chờ đối soát.
- Tỷ lệ dòng bàn giao trùng được nhận diện, không tính bản tin gửi lại thành các kiện phát sinh.

Không đặt mục tiêu duy nhất là “giảm số lần bị chặn”. Số chặn giảm có thể do kế hoạch tốt hơn nhưng cũng có thể do người dùng bỏ quét. Cần đọc cùng độ đầy đủ của bàn giao và số sai lệch phát hiện thực tế.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Kiểm tra nhãn nhóm ở cấp đơn rồi cho cả đơn đi cùng | Một đơn có nhiều kiện, nhiều nhóm và có thể tách chuyến; bỏ sót cặp bị cấm | Tra nhóm đã xác minh từng mã kiện trong đúng chuyến/chặng. Sai: VD-501 đã dỡ một kiện nên giải phóng hết → Đúng: còn K-G02 thì vẫn chặn GOM |
| Dùng bảng kế hoạch dỡ để coi xe đã rỗng | Nhầm ý định với bàn giao thực tế; quyền mới có thể xung đột với hàng chưa dỡ | Chỉ kết thúc hiện diện của kiện có bằng chứng dỡ hợp lệ; kế thừa kiện còn lại sang chặng sau |
| Mỗi lần quét lại đều thêm hoặc bớt một kiện | Không phân biệt bản tin gửi lại và hành động bàn giao mới; số lượng và trách nhiệm bị sai | Gửi lại cùng mã sự kiện trả kết quả cũ; sự kiện mới nhưng cùng lần bàn giao đã hoàn tất không tác động hiện diện lần hai |
| Bản tin nhận cuối ghi đè toàn bộ trạng thái | Nhầm thứ tự nhận với chuỗi di chuyển; xếp đến muộn làm kiện đã dỡ xuất hiện lại | Đối chiếu quyền, chuyến, điểm bàn giao và chuỗi bằng chứng; thiếu liên kết thì chờ đối soát, không giải phóng điều kiện xung đột |
| Mất mạng vẫn dùng dấu xanh cũ để xếp chuyến mới | Bản sao danh sách đã lỗi thời hoặc quyền thuộc phạm vi khác; hai nhóm cấm có thể cùng được chấp nhận | Chỉ lưu quan sát ngoại tuyến và giữ yêu cầu chờ; khi đồng bộ phải kiểm tra lại tập hiện tại, không tái dùng quyền sai chuyến/chặng |
| COD khớp thì tự đóng giao hàng và giải phóng cả vận đơn | Trộn kết quả tiền với bằng chứng hàng hóa; kiện chưa giao bị mất khỏi kiểm soát | Cập nhật giao theo từng kiện và POD của lần giao; đối soát tiền riêng. Sai: thu đủ tiền nghĩa là đã dỡ hết → Đúng: kiện còn trên chuyến vẫn chặn nhóm xung đột |

## Bài thực hành

Bốn bài dưới đây độc lập; không cộng dồn mã kiện, hiện diện hoặc số tiền giữa các bài. Tất cả chỉ dùng các mặt hàng thông thường và chính sách giả lập R-03 của bài học.

### Bài 1. Tra ma trận đúng phạm vi

**Đầu vào:** CX-P1 chuẩn bị đi P-Q, đang có P1-G1 nhóm GO và P1-V1 nhóm VAI đã xác nhận xếp, chưa dỡ. Không có quyền khác hoặc hiện diện chưa rõ. Ba yêu cầu riêng biệt là P1-S1 nhóm GOM đã xác minh, P1-V2 nhóm VAI đã xác minh và P1-U1 chưa xác minh nhóm. Đánh giá từng yêu cầu trên cùng tập ban đầu, không gộp ba yêu cầu vào một lượt xếp.

**Đầu ra:** lập bảng ba dòng nêu có cấp quyền hay không, căn cứ nhóm/kiện hoặc dữ liệu gây chặn, và tập hiện diện ngay sau quyết định khi chưa có xác nhận xếp mới. Giải thích tại sao cho phép theo ma trận vẫn chưa phải đã xếp.

### Bài 2. Tái dựng bản tin đến muộn

**Đầu vào:** CX-P2 tại trạm Q, đánh giá cho chặng Q-R. Hệ thống nhận bản tin dỡ DS-1 của P2-G1 nhóm GO trước bản tin xếp LS-1 mà nó tham chiếu. DS-1 có xác nhận bên nhận tại Q nhưng còn thiếu LS-1 để khép chuỗi. Sau đó LS-1 đến, có quyền xếp hợp lệ và bằng chứng tại điểm trước Q; giám sát xác nhận LS-1 → DS-1 là chuỗi hợp lệ. Cuối cùng thiết bị gửi lại LS-1 với đúng mã sự kiện. Không có kiện, quyền hoặc sai lệch nào khác. P2-S1 nhóm GOM đã xác minh đang chờ xin quyền; giả sử không thực hiện xếp vật lý trong bài.

**Đầu ra:** lập ba dòng theo ba mốc nhận bản tin: hiện trạng P2-G1, quyết định cho P2-S1 nếu yêu cầu tại mốc đó và lý do. Nêu hồ sơ phải giữ để chứng minh vì sao LS-1 gửi lại không làm P2-G1 hiện diện trở lại.

### Bài 3. Dỡ một phần và quan sát ngoại tuyến

Đây là ca độc lập với các ví dụ trước; không cộng dồn số kiện hoặc COD.

Chuyến `CX-BT` đang tại Trạm M, chuẩn bị đi chặng `M-N`. Áp dụng đúng ma trận `R-03` và chính sách ngoại tuyến của bài học. Các kiện đều đã xác minh nhóm. Tại thời điểm bắt đầu bài tập:

- `BT-G1` và `BT-G2` thuộc `GO`, đã xác nhận xếp lên chuyến từ điểm trước, dự kiến dỡ tại M.
- `BT-V1` thuộc `VAI`, tiếp tục đi M-N.
- Chưa có quyền xếp còn hiệu lực khác.
- `BT-S1` thuộc `GOM`, đang chờ được xếp tại M.

Các sự kiện lần lượt được hệ thống nhận như sau:

| Bước | Sự kiện và bằng chứng |
|---|---|
| A | Xác nhận dỡ hợp lệ BT-G1 tại M; bên nhận đã xác nhận đúng kiện |
| B | Gửi lại cùng mã sự kiện của bước A |
| C | Đề nghị xếp BT-S1; chưa có bằng chứng dỡ BT-G2 |
| D | Nhận quan sát ngoại tuyến cho biết BT-G2 đã dỡ; bản tin thiếu xác nhận của bên nhận nên chưa đủ điều kiện kết thúc hiện diện |
| E | Quét lại yêu cầu xếp BT-S1 |
| F | Bổ sung xác nhận của bên nhận, giám sát đối chiếu chuỗi bàn giao BT-G2 và xác nhận dỡ hợp lệ tại M; không còn sai lệch nào khác |
| G | Đề nghị xếp BT-S1 lần mới, sau đó bàn giao xếp thực tế được xác nhận hợp lệ |

Hãy trả lời:

1. Tại C và E, BT-S1 có được cấp quyền xếp không? Mã kiện nào và tình trạng nào quyết định kết quả?
2. Bước B có làm giảm thêm số kiện trên chuyến không?
3. Sau F và sau G, phân biệt tập hiện diện với kiện đang chờ xếp.
4. Lưu những bằng chứng và phiên bản nào để giải thích vì sao E bị chặn nhưng G được chấp nhận?
5. Nếu chỉ đổi trạng thái vận đơn chứa BT-G1, BT-G2 thành “đã đến M”, hệ thống có đủ căn cứ cho BT-S1 lên chuyến không?

### Bài 4. Đặc tả tổng hợp giao một phần, COD và hoàn

**Đầu vào:** trên CX-P4, vận đơn VD-P4 gồm P4-G1 và P4-G2, đều nhóm GO đã xác minh. Bên gửi đã chấp thuận giao một phần và phân bổ COD: P4-G1 là 700.000 đồng, P4-G2 là 300.000 đồng; chỉ thu phần đã giao. Lần giao LG-P4 có POD hợp lệ cho P4-G1; nhân viên kê thực thu 650.000 đồng. P4-G2 chưa giao, vẫn do nhân viên NV-P4 giữ trên CX-P4 và đã có yêu cầu hoàn. Chuyến hoàn CX-P4R đang có P4-S9 nhóm GOM đã xác nhận xếp, chưa dỡ; không có quyền hoặc sai lệch khác.

**Đầu ra:** lập bảng riêng cho kết quả giao, kiện còn hiện diện, nghĩa vụ COD của LG-P4 và chênh lệch. Quyết định có cấp quyền xếp P4-G2 lên CX-P4R hay không, nêu kiện cản và trách nhiệm tiếp theo. Viết ba tiêu chí Cho trước–Khi–Thì cho: cập nhật giao một phần; đối soát COD; kiểm tra bàn giao hoàn. Không tự phân bổ lại tiền hoặc tự ghi kiện đã chuyển chuyến.

## Đáp án gợi ý

<details>
<summary>Đáp án Bài thực hành 1–4</summary>

### Bài 1

| Yêu cầu | Kết quả cấp quyền | Căn cứ | Hiện diện sau quyết định |
|---|---|---|---|
| P1-S1 | Chặn | GOM xung đột P1-G1 nhóm GO theo R-03 | P1-G1, P1-V1 |
| P1-V2 | Có thể cấp nếu các điều kiện phạm vi khác đạt | VAI tương thích với GO và VAI đã có; phân loại đã xác minh | Vẫn P1-G1, P1-V1; P1-V2 chỉ giữ quyền |
| P1-U1 | Chờ xác minh, không cấp quyền | Chưa xác minh nhóm nên chưa đủ dữ liệu quyết định | P1-G1, P1-V1 |

Quyền là chấp thuận cho một lần bàn giao có điều kiện, không phải bằng chứng kiện đã lên chuyến. Vì vậy cả ba dòng đều chưa làm thay đổi tập hiện diện.

### Bài 2

| Mốc | P2-G1 | Kết quả cho P2-S1 | Giải thích |
|---|---|---|---|
| Nhận DS-1, thiếu LS-1 | Chưa rõ hiện diện, chờ đối soát | Chưa cấp quyền | Chưa khép chuỗi nên chưa được dùng DS-1 để giải phóng nhóm GO |
| Nhận LS-1 và giám sát xác nhận chuỗi | Đã dỡ hợp lệ tại Q | Có thể cấp quyền mới | Chuỗi chứng minh P2-G1 đã rời chuyến, không còn quyền hoặc sai lệch liên quan |
| Gửi lại LS-1 | Vẫn đã dỡ tại Q | Vẫn có thể đánh giá cấp quyền mới trên tập rỗng | LS-1 là bản tin đã xử lý, không phải lần xếp vật lý mới |

Giữ LS-1, DS-1, quyền xếp gốc, liên kết chuỗi, bằng chứng bên nhận, quyết định đối soát, hai thời điểm và kết quả nhận diện bản tin gửi lại. Cần giữ cả quyết định chặn trước đó; không sửa lịch sử thành luôn được phép. Không có xác nhận xếp P2-S1 nên nó chưa hiện diện.

### Bài 3

1. **C bị chặn:** BT-G2 vẫn là kiện `GO` đã xác nhận xếp và chưa dỡ hợp lệ. **E vẫn bị chặn:** quan sát ngoại tuyến ở D chưa đủ bằng chứng; không được dùng bản tin này để giải phóng điều kiện xung đột. BT-G2 phải tiếp tục được tính trong tập kiểm soát, với cờ chờ đối soát tương ứng.
2. **B không giảm thêm kiện.** Đây là gửi lại cùng sự kiện; kết quả bàn giao của BT-G1 chỉ có hiệu lực một lần.
3. **Sau F:** còn BT-V1 trên chuyến; BT-S1 vẫn đang chờ xếp, chưa phải hiện diện. **Sau G:** BT-V1 và BT-S1 hiện diện; BT-G1 và BT-G2 đã dỡ tại M. Việc cấp quyền và xác nhận xếp tại G là hai kết quả có liên kết, không phải một trạng thái duy nhất.
4. Cần giữ sự kiện dỡ BT-G1, dấu gửi lại, các yêu cầu bị chặn tại C và E, quan sát ngoại tuyến BT-G2, xác nhận bổ sung của bên nhận, quyết định đối soát tại F, quyền và xác nhận xếp tại G. Mỗi quyết định cần tham chiếu phân loại, quy tắc R-03, phiên bản bảng kê, phạm vi CX-BT/M-N, người thực hiện và thời điểm thao tác/tiếp nhận thích hợp.
5. **Không đủ.** “Đã đến M” mô tả vị trí hoặc mốc hành trình, không chứng minh từng kiện đã được dỡ và bàn giao. Phải kiểm tra bằng chứng của BT-G2, không suy từ trạng thái tổng hợp.

### Bài 4

| Chiều kết quả | Đầu ra đúng |
|---|---|
| Giao hàng | P4-G1 đã giao theo POD của LG-P4; P4-G2 chưa giao; VD-P4 mới giao một phần |
| Hiện diện và trách nhiệm | P4-G1 kết thúc hiện diện theo bằng chứng giao; P4-G2 vẫn trên CX-P4 do NV-P4 giữ đến khi có bàn giao hợp lệ |
| COD tại LG-P4 | Nghĩa vụ 700.000 đồng, thực thu kê khai 650.000 đồng, thiếu 50.000 đồng chờ đối soát |
| Phần chưa đến lượt thu | 300.000 đồng của P4-G2 không được cộng vào số thiếu của LG-P4 |
| Quyền xếp hoàn | Chặn P4-G2 vào CX-P4R vì P4-S9 nhóm GOM còn hiện diện; điều phối phải đổi kế hoạch theo R-03, không ghi đã chuyển chuyến |

Ba tiêu chí có thể nghiệm thu:

1. **Giao một phần:** Cho trước hai kiện của VD-P4, khi tiếp nhận POD hợp lệ chỉ cho P4-G1, thì chỉ kiện này hoàn tất giao; P4-G2 vẫn gắn CX-P4/NV-P4. Vì POD chỉ chứng minh kết quả của đúng tập kiện trong lần giao.
2. **COD:** Cho trước nghĩa vụ 700.000 đồng và kê khai 650.000 đồng của LG-P4, khi đối soát, thì ghi thiếu 50.000 đồng, giữ POD và không kéo nghĩa vụ 300.000 đồng chưa phát sinh vào lần giao. Tiền lệch không đảo ngược giao đã xác nhận.
3. **Bàn giao hoàn:** Cho trước P4-S9 nhóm GOM chưa dỡ trên CX-P4R, khi xin quyền xếp P4-G2 nhóm GO, thì không tạo quyền, nêu P4-S9/R-03 và giữ trách nhiệm hiện tại của NV-P4. Trạng thái yêu cầu hoàn không thay thế kiểm tra và bằng chứng bàn giao.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao GO đi cùng VAI và VAI đi cùng GOM không đủ để cho cả ba nhóm đi chung chặng?
2. Điều kiện nào cho phép cùng mã chuyến lần lượt chở GO rồi GOM mà không vi phạm R-03?
3. Vì sao quyền xếp hết hạn không đủ để kết luận kiện không còn trên xe?
4. Vì sao không thể coi mọi lần xếp lại của cùng mã kiện trên toàn mạng lưới là quét trùng?
5. Khi đổi phiên bản quy tắc giữa ca, có nên cập nhật lại kết quả các quyết định lịch sử không? Vì sao?
6. Số yêu cầu bị chặn giảm có đủ chứng minh kiểm soát tốt hơn không? Cần xem thêm điều gì?

<details>
<summary>Đáp án Câu hỏi tự kiểm tra 1–6</summary>

1. Không đủ vì tương thích theo cặp không có tính bắc cầu. Tập ba nhóm vẫn chứa cặp GO–GOM bị cấm; VAI không trung hòa điều kiện xung đột.
2. Chỉ khi mọi kiện GO đã dỡ hợp lệ trước khi xếp GOM, không còn quyền GO chưa dùng hoặc hiện diện chưa rõ liên quan. Hai nhóm khi đó không cùng hiện diện trên một chặng; lịch sử chặng cũ vẫn giữ nguyên.
3. Hết hạn chỉ giải phóng quyền chưa thực hiện. Nếu có xác nhận xếp hoặc dấu hiệu đã xếp, phải xác minh và có bằng chứng dỡ để kết thúc hiện diện; đồng hồ hết hạn không mô tả vị trí vật lý.
4. Một kiện có thể được xếp hợp lệ nhiều lần qua trung chuyển hoặc hoàn. Nhận diện trùng cần gắn với sự kiện và lần bàn giao/chuyến cụ thể, nếu chỉ dùng mã kiện toàn cục sẽ chặn nhầm hành trình tiếp theo.
5. Không sửa kết quả lịch sử chỉ vì có phiên bản mới; cần giữ phiên bản từng quyết định để giải thích trách nhiệm. Quyền chưa dùng và ảnh hưởng hiện tại được rà soát bằng luồng thay đổi có hiệu lực rõ, không giả lập đã dỡ hàng.
6. Không đủ vì có thể người dùng bỏ quét nên không sinh yêu cầu bị chặn. Đọc cùng độ đầy đủ bàn giao, xung đột phát hiện sau xếp, sai lệch hiện diện và thời gian đối soát để tránh thưởng cho việc né kiểm soát.

</details>

## Checklist nghiệm thu

- [ ] Mỗi kiện có nhóm xử lý đã xác minh, phiên bản, nguồn và người xác minh; kiện chưa rõ bị chặn cấp quyền.
- [ ] Từng quyết định ghi đúng chuyến/chặng, phiên bản ma trận và phân loại; không dùng nhãn cấp đơn thay cho các kiện.
- [ ] Tập kiểm tra gồm hiện diện, quyền còn hiệu lực và trường hợp chưa rõ; cùng kiện không bị tính nhiều lần.
- [ ] Hai yêu cầu GO/GOM đồng thời không thể cùng giữ quyền trái nhau trên một phạm vi.
- [ ] Xác nhận dỡ một kiện không giải phóng các kiện còn lại của vận đơn; chặng sau kế thừa đúng tập còn lại.
- [ ] Cả gửi lại mã sự kiện và quét lại cùng lần bàn giao đều không làm cộng/trừ hiện diện lần hai.
- [ ] Bản tin đến muộn có đối chiếu chuỗi và bằng chứng; khi chưa đủ căn cứ, quyết định phụ thuộc vẫn chờ đối soát.
- [ ] Thiết bị mất mạng không cấp quyền xếp mới từ dữ liệu cũ; quan sát dỡ ngoại tuyến chỉ có hiệu lực sau xác minh theo chính sách.
- [ ] POD và COD được kiểm tra riêng theo kiện/lần giao; giao một phần không đóng toàn vận đơn, số thiếu không gồm nghĩa vụ chưa phát sinh.
- [ ] Yêu cầu hoàn hoặc quyền hết hạn không tự xóa hiện diện; bàn giao chuyến hoàn kiểm tra lại và giữ rõ bên đang chịu trách nhiệm.
- [ ] Điều chỉnh phân loại, thay quy tắc hoặc phát hiện xếp trái chính sách đều giữ lịch sử, bằng chứng và người xử lý; không tạo dỡ giả.
- [ ] Ca xuyên chặng tái dựng được bảng kê thực tế A-B, B-C và kết thúc tại C, đồng thời không tự khẳng định giao cho khách hoặc COD.

## Kết luận

Kiểm soát trộn tải không chỉ là tra một ô trong ma trận. Chất lượng kiểm soát phụ thuộc vào việc xác định đúng **kiện nào đang cùng hiện diện trên chặng nào**, theo **phân loại và quy tắc nào**, với **bằng chứng bàn giao nào**.

Một đặc tả tốt vừa ngăn cấp quyền trái chính sách, vừa không che giấu hàng đã bị xử lý sai trong thực tế. Quét trùng không làm thay đổi số kiện; bản tin đến muộn không tự ghi đè hiện trạng; mất mạng không sinh quyền xếp từ dữ liệu cũ; giao một phần và lệch COD không làm biến mất các kiện chưa được bàn giao. Đó là nền tảng để kho, điều phối và giao nhận cùng sử dụng một bức tranh hàng hóa có thể đối soát.

## Tài liệu tham khảo

Các nguồn dưới đây hỗ trợ định nghĩa sự kiện, dấu vết bàn giao và dữ liệu truy xuất để BA kiểm chứng tập hiện diện. Chúng không ban hành ma trận GO–GOM, quyền xếp hoặc chính sách ngoại tuyến giả lập của An Việt; không được diễn giải thành hướng dẫn trộn tải kỹ thuật.

1. [GS1 — EPCIS Standard, Release 2.0](https://ref.gs1.org/standards/epcis/)
   Tra mô hình sự kiện để mô tả đối tượng, thời điểm, địa điểm và ngữ cảnh nghiệp vụ khi thiết kế nhật ký xếp/dỡ và truy lại hiện diện.
2. [GS1 — Core Business Vocabulary Standard, Release 2.0](https://ref.gs1.org/standards/cbv/)
   Tra nghĩa các bước nghiệp vụ như loading, unloading, shipping và receiving để phân biệt quét, xếp/dỡ và bàn giao trong đặc tả liên hệ thống.
3. [GS1 — Global Traceability Standard, Release 2.0](https://ref.gs1.org/standards/global-traceability/)
   Tra các sự kiện truy xuất trọng yếu và dữ liệu cần lưu giữa các bên để rà soát khả năng giải trình trách nhiệm qua từng lần bàn giao.
