# Luồng hàng từ người gửi đến người nhận và các nhánh phát sinh

> **Trọng tâm bài học:** Mô tả luồng hàng từ yêu cầu đến giao hoặc hoàn bằng kiện thực tế, lần bàn giao và bằng chứng tương ứng, kể cả khi một vận đơn có kết quả hỗn hợp. **Nguyên tắc cốt lõi:** Chỉ chuyển trạng thái trong đúng phạm vi được bằng chứng xác nhận; không đồng nhất hàng đã giao, tiền đã thu và tiền đã đối soát.

## Mục tiêu học tập

- Phân biệt đơn hàng, kiện hàng, vận đơn và lần giao để xác định đúng phạm vi của một sự kiện.
- Mô tả luồng chính cùng nhánh nhận thiếu, giao lại và hoàn, nêu được bên xử lý và điều kiện đi tiếp.
- Xây dựng quy tắc chuyển trạng thái từ nhật ký quét, bằng chứng giao hàng và xác nhận bàn giao.
- Kiểm chứng kết quả giao một phần khi có sự kiện gửi lại, đến sai thứ tự hoặc phát sinh trong lúc mất kết nối.
- Tính và giải thích số COD thực thu, số đã nộp cùng chênh lệch cần xác minh mà không sửa sai kết quả hàng.

Trong phân tích nghiệp vụ logistics, “đơn đã đi” không phải một trạng thái đủ rõ để vận hành. Cần biết kiện nào đang ở đâu, bên nào đã nhận trách nhiệm giữ hàng, chứng từ nào xác nhận việc đó và khoản tiền nào thực sự đã phát sinh. Một đơn có thể vừa có phần giao thành công, vừa có phần đang giao lại hoặc đang hoàn.

Bài này xây dựng cách đọc một luồng vận hành từ nhận yêu cầu đến kết thúc giao nhận. Các mã, số tiền, mốc thời gian và quy tắc dưới đây là dữ liệu minh họa cho một dịch vụ giả định, không phải quy định chung bắt buộc đối với mọi doanh nghiệp.

## 1. Phạm vi của một luồng logistics đầu-cuối

Luồng cơ bản bắt đầu khi đơn vị cung cấp dịch vụ tiếp nhận yêu cầu xử lý hàng và kết thúc khi từng phần hàng đã có kết quả được xác nhận: giao, trả lại, hoặc một kết quả ngoại lệ được người có thẩm quyền giải quyết. Việc đối soát chứng từ và tiền có thể kéo dài sau khi hàng không còn nằm trên mạng vận chuyển.

Cần phân biệt ba ranh giới:

- **Yêu cầu đã được tiếp nhận:** hệ thống có dữ liệu, nhưng đơn vị vận chuyển có thể chưa giữ hàng.
- **Hàng đã được nhận thực tế:** có bằng chứng nhận đúng đối tượng, số lượng và tình trạng hàng theo quy trình.
- **Nghiệp vụ đã kết thúc:** không còn phần hàng hoặc nghĩa vụ liên quan bị bỏ ngỏ trong phạm vi được tuyên bố kết thúc.

Nếu người bán chỉ tạo nhãn rồi hủy yêu cầu trước khi bàn giao, không thể ghi nhận như đã lấy hàng rồi hoàn. Nếu người nhận đã nhận hàng nhưng tiền COD chưa được nộp về, không thể gọi toàn bộ dịch vụ là đã đối soát xong.

Đầu ra hữu ích của phân tích không chỉ là một sơ đồ tuyến tính. Nó phải thể hiện điều kiện đi vào từng bước, bằng chứng để đi ra, nhánh phát sinh và bên tiếp tục chịu trách nhiệm khi luồng chính bị ngắt.

## 2. Bốn đối tượng không được gộp làm một

| Đối tượng | Câu hỏi mà đối tượng trả lời | Ví dụ trong bài |
|---|---|---|
| Đơn hàng | Người mua yêu cầu mua gì, số lượng và giá trị thương mại bao nhiêu? | `DH-001` gồm hai dòng hàng |
| Kiện hàng | Đơn vị vật lý nào được đóng gói, quét mã, bàn giao và theo dõi? | `K-01`, `K-02` |
| Vận đơn | Hồ sơ vận chuyển nào chứa yêu cầu dịch vụ, các bên, phạm vi hàng và mã theo dõi? | `VD-001` liên kết hai kiện trong dịch vụ minh họa |
| Lần giao | Một lần thực hiện giao cụ thể cho những kiện nào, bởi ai, với kết quả gì? | `LG-01` của `K-01`; `LG-02`, `LG-03` của `K-02` |

Quan hệ giữa các đối tượng phải được doanh nghiệp xác nhận. Có hệ thống dùng một vận đơn cho mỗi kiện; có dịch vụ cho phép một vận đơn gồm nhiều kiện. Không được mặc định “một đơn = một vận đơn = một kiện = một lần giao”.

Trong ví dụ này:

- Một đơn `DH-001` được đóng thành hai kiện.
- Một vận đơn `VD-001` quản lý hai kiện đó.
- Mỗi lần giao thuộc một kiện; kiện giao lại có lần giao mới.
- Trạng thái đơn được tổng hợp từ kết quả các dòng hàng và kiện, không sao chép nguyên trạng thái quét của kiện cuối cùng.

Khi chỉ có mã vận đơn ở một sự kiện quét, cần biết sự kiện có phạm vi toàn vận đơn hay chỉ một kiện. Không suy rằng tất cả kiện đã đến bưu cục chỉ vì một kiện có bản quét tại đó. Nếu thao tác quét bao chứa hoặc bảng kê được dùng thay cho quét từng kiện, phải có danh sách thành viên tại thời điểm đóng bao/bàn giao và quy tắc áp dụng sự kiện cho thành viên.

## 3. Luồng chính từ người gửi đến người nhận

```mermaid
flowchart TD
    A["Tiếp nhận yêu cầu"] --> B["Xác nhận điều kiện dịch vụ"]
    B --> C["Nhận hàng thực tế"]
    C --> D["Xử lý tại điểm nhận hoặc kho"]
    D --> E["Chia chọn và bàn giao tuyến"]
    E --> F["Vận chuyển và trung chuyển"]
    F --> G["Tiếp nhận tại điểm phát"]
    G --> H["Tạo lần giao và giao người nhận"]
    H --> I["Xác nhận kết quả cùng chứng từ"]
    I --> J["Đối soát tiền và đóng phần việc"]
    H --> K["Giao chưa thành công"]
    K --> L["Giao lại hoặc xin quyết định hoàn"]
    L --> H
    L --> M["Hoàn về và xác nhận nhận hoàn"]
    M --> J
```

Đây là sơ đồ nghiệp vụ khái quát, không bắt buộc mọi kiện phải qua từng loại cơ sở. Luồng đi thẳng có thể bỏ trung chuyển; luồng hoàn tất đơn tại kho có thêm lấy hàng, đóng gói và kiểm đếm trước khi bàn giao cho vận chuyển. Đối với dịch vụ nhận tại điểm, bước giao cho người nhận được thay bằng xác minh người đến nhận và bàn giao tại điểm.

### 3.1. Tiếp nhận yêu cầu và xác nhận khả năng phục vụ

Dữ liệu tối thiểu tùy dịch vụ, nhưng thường cần làm rõ bên gửi, bên nhận, địa chỉ hoặc điểm nhận, thông tin hàng, số kiện dự kiến, dịch vụ yêu cầu và chỉ dẫn thu tiền. Các thông tin này chưa chứng minh hàng đã được tiếp nhận vật lý.

Kết quả của bước này phải phân biệt được:

- Yêu cầu hợp lệ và chờ lấy/nhận hàng.
- Yêu cầu cần bổ sung thông tin.
- Yêu cầu bị từ chối theo điều kiện dịch vụ đã thỏa thuận.
- Yêu cầu bị hủy trước khi nhận hàng.

Quy tắc kiểm tra trọng lượng, kích thước, hàng hóa và vùng phục vụ phải có nguồn nghiệp vụ cụ thể. Bài này không đặt một ngưỡng giả làm chuẩn ngành.

### 3.2. Nhận hàng thực tế từ người gửi

Bằng chứng nhận hàng cần cho biết ai giao, ai nhận, kiện nào, ở đâu, lúc nào và có chênh lệch gì. Nếu người gửi khai hai kiện nhưng nhân viên chỉ nhận một kiện, trạng thái phải phản ánh nhận một phần hoặc chênh lệch đang xử lý, không tự nhận đủ theo số lượng trên yêu cầu.

Một bản quét nhãn có thể chỉ xác nhận mã đã được đọc. Quy trình phải quy định thao tác nào đồng thời có giá trị xác nhận nhận giữ hàng. Tránh lấy mọi loại quét làm bằng chứng chuyển trách nhiệm.

### 3.3. Xử lý tại kho hoặc điểm nhận

Tùy mô hình, bước này bao gồm kiểm đếm, đo thông số phục vụ vận chuyển, đối chiếu chứng từ, xác nhận tình trạng bao bì và phân loại đi tiếp hay giữ xử lý. Nếu phát hiện nhãn không khớp hàng hoặc bao bì hư hỏng, phải có trạng thái ngoại lệ, bên giải quyết và điều kiện cho phép tiếp tục.

Không dùng trạng thái “đã nhập kho” để thay thế cho toàn bộ các kết quả kiểm tra. Một kiện có thể đã được nhận vào khu vực kiểm soát nhưng chưa đủ điều kiện xuất tuyến.

### 3.4. Chia chọn, bàn giao tuyến và trung chuyển

Đầu ra phải xác định kiện được ghép vào chuyến hoặc bảng kê nào, bên giao và bên nhận có thống nhất số lượng không. Khi có nhiều lần bàn giao, mỗi lần là một đoạn trách nhiệm độc lập cần truy vết.

Ví dụ: điểm nhận bàn giao 20 kiện, đơn vị tuyến xác nhận 19 kiện. Không sửa bảng kê thành 19 để “khớp số”. Cần giữ số khai giao, số xác nhận nhận, danh sách chênh lệch và việc ai giữ trách nhiệm điều tra kiện chưa xác nhận.

### 3.5. Nhận tại điểm phát và tổ chức lần giao

Việc kiện đến điểm phát không có nghĩa nhân viên giao đã nhận kiện. Cần tách sự kiện tiếp nhận tại điểm phát và sự kiện cấp phát cho nhân viên/chuyến giao.

Mỗi lần giao cần một định danh riêng, có tập kiện hoặc đối tượng giao rõ ràng, chỉ dẫn liên hệ, số tiền được thu và kết quả. Khi giao lại, tạo lần giao mới để giữ lịch sử, không ghi đè lý do thất bại của lần trước.

### 3.6. Xác nhận giao và kết thúc phần việc

Giao thành công cần thỏa điều kiện bằng chứng giao hàng theo dịch vụ: đúng kiện, đúng người hoặc người nhận thay được phép, đúng địa điểm/điều kiện nhận và các chứng cứ bắt buộc. Ảnh, chữ ký hoặc mã xác nhận là các loại bằng chứng có thể được quy trình lựa chọn; không mặc định phải thu tất cả trong mọi trường hợp.

Nếu có COD, kết quả giao và kết quả tiền là hai mặt liên quan nhưng không đồng nhất. “Đã thu” khác “đã nộp”, “đã nộp” khác “đã đối soát và chuyển cho chủ hàng”. Không phát sinh tiền thực thu chỉ bằng cách đổi trạng thái giao thành công.

## 4. Các nhánh phát sinh cần có chủ thể xử lý

| Điểm phát sinh | Nhánh cần thể hiện | Bằng chứng hoặc quyết định cần giữ | Điều kiện đi tiếp |
|---|---|---|---|
| Trước khi nhận hàng | Hủy hoặc sửa yêu cầu | Yêu cầu thay đổi và trạng thái bàn giao thực tế | Xác nhận chưa nhận hàng hoặc xử lý thay đổi có kiểm soát |
| Nhận hàng | Nhận thiếu, nhận thừa, nhãn không khớp | Danh sách kiện thực nhận và chênh lệch | Xác minh, bổ sung hoặc từ chối phần không hợp lệ |
| Trong kho | Hàng cần giữ xử lý | Biên bản, lý do và vị trí giữ | Người có thẩm quyền cho phép tiếp tục hoặc xử lý khác |
| Trung chuyển | Sai tuyến, thiếu kiện, hư hỏng | Nhật ký quét và các lần bàn giao | Xác định hướng xử lý, bên chịu trách nhiệm và đích đến |
| Điểm phát | Địa chỉ thiếu, người nhận chưa sẵn sàng | Kết quả xác minh và lý do chưa phát | Bổ sung thông tin, hẹn lại hoặc xin quyết định khác |
| Lần giao | Giao một phần hoặc giao không thành công | Kiện thực giao, kiện còn lại, lý do và POD tương ứng | Đóng lần giao hiện tại; quyết định cho phần chưa giao |
| Sau quyết định hoàn | Hoàn thất bại hoặc chủ hàng chưa nhận hoàn | Các lần hoàn và bằng chứng liên hệ/bàn giao | Tiếp tục xử lý theo thẩm quyền, không đóng như đã hoàn |
| Khi thu hoặc nộp COD | Thiếu tiền, nhầm tham chiếu, trùng bản ghi | Phiếu thu, bảng kê, khoản nộp và phân bổ | Đối chiếu, điều chỉnh có dấu vết hoặc giải quyết chênh lệch |

### 4.1. Giao một phần không phải giao thành công toàn bộ

Quy trình phải xác nhận dịch vụ có cho phép giao tách hay không, phần nào được giao, giá trị COD được phân bổ thế nào và phần chưa giao đi đâu. Nếu không có quyền giao tách hoặc chưa có quy tắc thu tiền cho phần giao, nhân viên không được tự chia số tiền theo số kiện.

Có hai kiện không có nghĩa mỗi kiện mang một nửa COD. Việc phân bổ phải dựa trên dòng hàng, phí, điều chỉnh và thỏa thuận thu tiền của đơn cụ thể.

### 4.2. Giao không thành công khác quyết định hoàn

Một lần giao thất bại là một kết quả tác nghiệp. Quyết định hoàn là quyết định về bước xử lý tiếp theo. Hai việc có thể xảy ra cách nhau nhiều bước xác minh.

Không đặt quy tắc “cứ thất bại lần đầu là hoàn” nếu doanh nghiệp chưa xác nhận. Cần lưu lý do thất bại, số lần đã thực hiện theo định nghĩa được thống nhất, điều kiện giao lại và ai có quyền cho hoàn. Một lần gọi điện không thành công cũng không đương nhiên là một lần giao thực tế.

### 4.3. Luồng hoàn là một luồng hàng cần theo dõi đầy đủ

“Đã yêu cầu hoàn”, “đang vận chuyển hoàn” và “đã bàn giao lại cho người gửi” là ba tình huống khác nhau. Luồng hoàn vẫn có kiện, tuyến đi, chứng từ và các lần bàn giao. Chỉ ghi nhận nhận hoàn khi có bằng chứng đáp ứng điều kiện dịch vụ.

Nếu kiện bị mất hoặc hư hỏng cần xử lý bồi hoàn, không giả lập một lần giao thành công hoặc nhận hoàn để làm sạch danh sách. Kết quả xử lý ngoại lệ cần có căn cứ phê duyệt riêng.

## 5. Đọc luồng hàng qua sự kiện, chứng từ và trách nhiệm

Một sự kiện cần đủ thông tin để trả lời: **điều gì đã xảy ra, với đối tượng nào, do ai ghi nhận, ở đâu và căn cứ nào cho phép chuyển trạng thái?**

Bộ thông tin nghiệp vụ hữu ích gồm:

| Trường thông tin | Ý nghĩa trong phân tích |
|---|---|
| Mã sự kiện và nguồn phát | Nhận diện lần ghi nhận; hỗ trợ phát hiện bản gửi lại |
| Mã đơn, vận đơn, kiện, lần giao nếu có | Xác định phạm vi thực sự chịu tác động |
| Loại sự kiện | Nhận hàng, bàn giao, phát, giao thất bại, xác nhận POD, thu COD hoặc loại khác |
| Thời điểm xảy ra và thời điểm hệ thống nhận | Phân biệt diễn biến thực tế với độ trễ đồng bộ |
| Bên giao, bên nhận hoặc người thao tác | Truy vết trách nhiệm, không chỉ hiển thị vị trí |
| Tham chiếu bảng kê, POD hoặc phiếu tiền | Kiểm tra căn cứ của kết quả |
| Kết quả kiểm tra và lý do ngoại lệ | Giải thích việc chấp nhận, giữ xử lý hoặc từ chối chuyển trạng thái |

### 5.1. Quét trùng và gửi lại khi mất kết nối

Nhân viên có thể thao tác ở nơi mất mạng rồi thiết bị gửi lại cùng sự kiện khi kết nối phục hồi. Cần phân biệt:

- **Cùng sự kiện được gửi lại:** không được cộng thêm một lần nhận hàng, một lần giao hoặc một khoản thu.
- **Hai sự kiện nghiệp vụ khác nhau nhưng cùng loại:** có thể là hai lần giao hợp lệ; không được xóa một bản chỉ vì nội dung gần giống.

Khóa chống trùng nên dựa trên định danh sự kiện đã thống nhất với nguồn phát. Nếu nguồn không cung cấp định danh đáng tin cậy, phải có quy tắc đối chiếu riêng và cơ chế xử lý bản nghi trùng. Không coi “cùng mã kiện, cùng phút” là căn cứ chắc chắn để loại bỏ.

### 5.2. Sự kiện đến sai thứ tự

Giả sử hệ thống đã nhận POD của một kiện, sau đó mới nhận bản quét xuất điểm phát được thiết bị lưu từ trước. Bản quét đến muộn có thể bổ sung lịch sử, nhưng không được kéo trạng thái hiện tại từ đã giao về đang đi giao.

Không chỉ sắp xếp theo thời điểm máy chủ nhận dữ liệu. Cũng không chỉ tin đồng hồ thiết bị, vì thời gian có thể sai. Cần xét loại sự kiện, phạm vi đối tượng, quan hệ nhân quả, trình tự nguồn nếu có và bằng chứng bàn giao/POD. Trường hợp không đủ căn cứ phải giữ ngoại lệ để xác minh.

### 5.3. Sửa sai mà không làm mất lịch sử

Nếu người thao tác chọn nhầm kiện hoặc số tiền, việc sửa cần có tham chiếu đến sự kiện gốc, lý do, thẩm quyền và ảnh hưởng được điều chỉnh. Không âm thầm thay nội dung sự kiện gốc rồi làm mất căn cứ giải thích chênh lệch.

Một xác nhận giao bị tranh chấp không nên tự động bị hạ thành “đang giao” chỉ vì có yêu cầu khiếu nại. Cần tách tình trạng xử lý khiếu nại với kết quả giao đang được ghi nhận, rồi điều chỉnh kết quả theo quyết định có căn cứ.

## 6. Ví dụ hoàn chỉnh: hai kiện, một phần giao và một phần hoàn

### 6.1. Dữ kiện và quy tắc đã được thống nhất

Đơn `DH-001`, vận đơn `VD-001`, gồm:

| Kiện | Nội dung | Giá trị COD được phân bổ |
|---|---|---:|
| `K-01` | Hai sản phẩm A, mỗi sản phẩm 200.000 đồng | 400.000 đồng |
| `K-02` | Một sản phẩm B, giá 200.000 đồng | 200.000 đồng |
| **Tổng** | Ba sản phẩm | **600.000 đồng** |

Phí vận chuyển trong tình huống được người gửi thanh toán riêng, không nằm trong COD. Dịch vụ cho phép giao tách theo từng kiện và chỉ thu COD của phần được giao. Mỗi kiện có lần giao và POD riêng. Tiền đã thu phải được đối chiếu qua bảng kê nộp tiền; việc chuyển tiền cho người gửi là bước tài chính tiếp theo.

`K-02` có một lần giao không thành công do người nhận vắng mặt. Ở lần giao tiếp theo, người nhận từ chối nhận sản phẩm B; người gửi chấp thuận hoàn kiện này. Không có số lần giao tối đa mặc định được suy ra từ ví dụ.

### 6.2. Nhật ký nghiệp vụ rút gọn

Các thời điểm dưới đây thuộc cùng ngày minh họa, trừ các dòng có ghi ngày tiếp theo.

| Sự kiện | Đối tượng | Diễn biến và căn cứ | Kết quả cần ghi nhận |
|---|---|---|---|
| `EV-01`, 08:00 | `K-01`, `K-02` | Người gửi bàn giao đủ hai kiện; điểm nhận xác nhận bảng kê `BK-01` | Cả hai kiện đã được nhận thực tế |
| `EV-02`, 10:00 | `K-01`, `K-02` | Tuyến nhận đủ hai kiện theo bảng kê đi `BK-02` | Chuyển trách nhiệm giữ hàng theo quy tắc bàn giao |
| `EV-03`, 14:00 | `K-01`, `K-02` | Điểm phát xác nhận nhận đủ hai kiện | Đã đến điểm phát; chưa đồng nghĩa đã giao người nhận |
| `EV-04`, 15:00 | `K-01`, `LG-01` | Tạo và cấp phát lần giao; thiết bị tạm mất mạng | Có một lần giao đang thực hiện |
| `EV-05`, 15:30 | `K-01`, `LG-01` | Giao đúng kiện, POD `POD-01` hợp lệ; ghi nhận khoản thu `THU-01` là 400.000 đồng | `K-01` đã giao; có khoản thu thực tế 400.000 đồng |
| `EV-06`, 16:00 | `K-02`, `LG-02` | Người nhận vắng mặt; chưa giao, chưa thu tiền | Lần giao thất bại; kiện chờ quyết định giao lại |
| Gửi lại `EV-05`, máy chủ nhận 17:00 | `K-01`, `LG-01` | Cùng định danh sự kiện do đồng bộ lại | Không tạo thêm POD, lần giao hoặc khoản thu |
| `EV-04` đến muộn, máy chủ nhận 17:05 | `K-01`, `LG-01` | Sự kiện cấp phát xảy ra trước POD nhưng nhận sau | Bổ sung lịch sử, không hạ trạng thái đã giao |
| `EV-07`, ngày tiếp theo | `K-02`, `LG-03` | Người nhận từ chối; người gửi chấp thuận yêu cầu hoàn `YC-HOAN-01` | Kết thúc lần giao; mở luồng hoàn, không ghi đã hoàn |
| `EV-08`, sau đó | `K-02` | Người gửi ký nhận kiện hoàn theo `BK-HOAN-01` | `K-02` đã nhận hoàn, không có COD thực thu |
| `EV-09`, theo kỳ nộp | `THU-01` | Bảng kê nộp tiền `BK-TIEN-01` đối chiếu đúng 400.000 đồng | Tiền thu đã được đối chiếu ở bước nộp; chưa suy ra đã chuyển chủ hàng |

### 6.3. Sản phẩm đầu ra: bảng kết quả và quy tắc nghiệm thu

Bảng tổng hợp cuối tình huống:

| Phạm vi | Kết quả hàng | Kết quả COD |
|---|---|---|
| `K-01` | Đã giao, tham chiếu `LG-01` và `POD-01` | Thực thu 400.000 đồng; khoản thu đã được đối chiếu nộp |
| `K-02` | Đã nhận hoàn, có hai lần giao không thành công và chứng từ hoàn | Thực thu 0 đồng; không tạo khoản tiền phải nộp từ kiện này |
| `VD-001` | Kết quả hỗn hợp: một kiện giao, một kiện hoàn | Tổng thực thu 400.000 đồng, không phải 600.000 đồng |
| `DH-001` | Phần hàng A đã giao; phần hàng B hoàn về, xử lý thương mại theo thỏa thuận | Phần COD kế hoạch 200.000 đồng chưa từng được thu, không coi là tiền thất thoát |

Quy tắc nghiệm thu có thể diễn đạt như sau:

1. **Giao tách:** Với một vận đơn có hai kiện được phép giao tách, khi chỉ `K-01` có POD hợp lệ, hệ thống ghi nhận `K-01` đã giao và vận đơn giao một phần; không đánh dấu `K-02` đã giao.
2. **Thu đúng phần giao:** Với phân bổ COD 400.000/200.000 đồng và không có phí thu thêm, khi `K-01` được giao, số tiền yêu cầu thu cho lần giao đó là 400.000 đồng, không phải toàn bộ 600.000 đồng.
3. **Không nhân đôi khoản thu:** Khi `EV-05` được gửi lại với cùng định danh hợp lệ, tổng thực thu vẫn là 400.000 đồng và `THU-01` chỉ tồn tại một lần trong đối soát.
4. **Chịu được đồng bộ chậm:** Khi sự kiện cấp phát của `LG-01` đến sau POD nhưng được xác định thuộc cùng diễn biến trước đó, lịch sử được bổ sung và kết quả đã giao không bị hạ xuống.
5. **Hoàn có căn cứ:** Khi chỉ có `YC-HOAN-01`, kiện mang trạng thái đang xử lý hoàn phù hợp; chỉ sau xác nhận `BK-HOAN-01` mới ghi đã nhận hoàn.
6. **Tiền độc lập với kết quả hàng:** Khi nộp tiền thiếu so với khoản thu đã xác nhận, tạo chênh lệch đối soát để xử lý; không tự xóa POD hoặc đổi kiện đã giao thành giao thất bại.

Ba điểm thiết kế quan trọng:

- **Tổng hợp từ đơn vị nhỏ nhất có bằng chứng:** trạng thái kiện là đầu vào để tính kết quả vận đơn và phần hàng của đơn. Nhờ vậy, một bản quét hoặc POD không phủ sai toàn bộ đơn.
- **Giữ định danh lần giao và sự kiện:** phân biệt giao lại thật với truyền lại dữ liệu. Nhờ vậy, thống kê lần giao và tiền thu không bị tăng giả khi mất mạng.
- **Tách hàng, chứng từ và tiền:** kiểm tra được cả trường hợp hàng đã giao nhưng tiền chưa nộp, hoặc hàng đã hoàn nhưng chứng từ nhận hoàn còn thiếu. Một nhãn “hoàn tất” duy nhất không thể diễn tả các nghĩa vụ này.

### 6.4. Nhánh biên: nộp 390.000 đồng thay vì 400.000 đồng

Đây là biến thể độc lập của bước nộp tiền, không cộng dồn với kết quả đối chiếu đủ ở `EV-09`.

Nếu `THU-01` có căn cứ thực thu 400.000 đồng nhưng bảng kê nộp chỉ ghi 390.000 đồng được phân bổ cho khoản thu đó, chênh lệch tại bước nộp là:

```text
400.000 đồng thực thu được xác nhận
- 390.000 đồng nộp được phân bổ và đối chiếu
= 10.000 đồng chưa được giải trình ở bước nộp
```

Trước khi kết luận thiếu tiền, cần xác minh khoản nộp khác chưa được phân bổ, sai mã tham chiếu, bản ghi trùng hoặc điều chỉnh được duyệt. Nếu vẫn lệch, giữ hồ sơ chênh lệch, chủ thể xử lý và thời hạn theo quy trình đã thỏa thuận. Không ghi tự động 10.000 đồng thành phí hay sửa số thực thu để bảng kê khớp.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả | Cách sửa trong mô hình nghiệp vụ |
|---|---|---|
| Một kiện giao xong thì đánh dấu cả đơn đã giao | Che khuất kiện còn đi hoặc đang hoàn | Tổng hợp theo phạm vi dòng hàng/kiện và giữ kết quả hỗn hợp |
| Dùng một trạng thái cho cả hàng và tiền | Không biết hàng vướng hay tiền vướng | Tách trạng thái giao nhận, chứng từ và đối soát |
| Coi mọi bản quét là đã nhận trách nhiệm | Không xác định được điểm chênh lệch bàn giao | Quy định loại xác nhận, bên giao/nhận và căn cứ chuyển trách nhiệm |
| Lấy sự kiện nhận sau cùng làm trạng thái hiện tại | Đồng bộ muộn làm lùi trạng thái hoặc mất kết quả giao | Kiểm tra quan hệ sự kiện và điều kiện chuyển trạng thái |
| Đếm bản gửi lại như một lần giao mới | Số lần giao và khoản thu bị tăng giả | Tách định danh sự kiện với định danh lần giao |
| Đánh dấu đã hoàn ngay khi có yêu cầu hoàn | Mất theo dõi kiện vẫn đang nằm trên mạng | Theo dõi yêu cầu, vận chuyển hoàn và nhận hoàn riêng |
| Chia đều COD theo số kiện | Thu sai tiền khi giá trị các kiện khác nhau | Chốt phân bổ dựa trên dòng hàng và chính sách thu cụ thể |

## Bài thực hành

### Bài 1: Nhận hàng chưa đủ

Yêu cầu `VD-010` khai ba kiện `K-A`, `K-B`, `K-C`. Người gửi chỉ bàn giao `K-A`, `K-B`; `K-C` chưa đóng xong. Nhân viên quét mã vận đơn một lần tại điểm nhận.

Hãy xác định thông tin nào cần bổ sung trước khi ghi nhận nhận hàng, trạng thái theo từng kiện và cách hiển thị tổng hợp để không tuyên bố đã nhận đủ ba kiện.

### Bài 2: Lịch sử đồng bộ chậm

Với `K-D`, hệ thống nhận POD hợp lệ của `LG-D1` lúc 16:00. Lúc 16:10, thiết bị gửi sự kiện cấp phát cùng lần giao, có thời điểm xảy ra là 14:00. Lúc 16:12, thiết bị gửi lại POD với cùng định danh sự kiện ban đầu.

Hãy chỉ ra lịch sử phải giữ, kết quả hiện tại và những chỉ tiêu không được tăng. Nêu trường hợp nào cần giữ ngoại lệ để xác minh thay vì tự áp dụng sự kiện.

### Bài 3: Một phần giao, một phần hoàn

Đơn có hai kiện: `K-E` được phân bổ COD 250.000 đồng và `K-F` là 150.000 đồng; không thu phí thêm. Dịch vụ cho phép giao tách. `K-E` giao thành công và thu đủ; `K-F` bị từ chối và mới có yêu cầu hoàn, chưa có người gửi xác nhận nhận lại.

Lập bảng kết quả theo kiện và vận đơn; xác định tổng thực thu, căn cứ còn thiếu và điều kiện để đóng phần hoàn. Không dùng một nhãn “đã giao” hoặc “đã hoàn” cho cả vận đơn.

### Bài 4: Thiết kế chốt luồng khi COD chưa khớp

Một vận đơn `VD-020` có hai kiện `K-G`, `K-H`, được phép giao tách. `K-G` có COD 120.000 đồng, đã giao với POD hợp lệ và khoản thu `THU-G` xác nhận đủ 120.000 đồng. `K-H` có COD 80.000 đồng, đã được người gửi xác nhận nhận hoàn và không thu COD. Nhân viên nộp 115.000 đồng theo bảng kê `BK-G`, phân bổ toàn bộ cho `THU-G`; hiện không có khoản nộp khác hay điều chỉnh được duyệt. Thiết bị gửi lại đúng sự kiện `THU-G` với cùng định danh sau khi có mạng.

Thiết kế một bảng kết quả cuối theo từng kiện, vận đơn và khoản thu. Tính chênh lệch ở bước nộp; chỉ ra việc nào được đóng và việc nào phải giữ mở. Viết hai tiêu chí nghiệm thu dạng Given–When–Then: một cho bản gửi lại và một cho chênh lệch tiền. Nêu chủ thể cần xác minh trước khi kết luận trách nhiệm thiếu tiền.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **Nhận hàng chưa đủ:** Cần bằng chứng xác nhận danh sách thực nhận và chênh lệch, không chỉ một bản quét vận đơn. `K-A`, `K-B` có thể được xác nhận nhận thực tế theo quy trình; `K-C` còn chờ bàn giao. Tổng hợp thể hiện nhận hai trên ba kiện dự kiến và vấn đề cần xử lý. Không được tạo lịch sử nhập kho cho `K-C` khi chưa có hàng, vì yêu cầu dự kiến không chứng minh việc bàn giao thực tế.

2. **Lịch sử đồng bộ chậm:** Giữ POD và sự kiện cấp phát theo quan hệ nghiệp vụ của `LG-D1`; không hạ kết quả đã giao khi nhận bản cấp phát muộn. Bản gửi lại cùng định danh không làm tăng số POD, số lần giao hay số tiền, vì đây là truyền lại cùng sự kiện chứ không phải một nghiệp vụ mới. Nếu mã kiện/lần giao không khớp, đồng hồ nguồn không đáng tin hoặc có bằng chứng mâu thuẫn, giữ sự kiện ngoại lệ để xác minh thay vì coi đó là lịch sử hợp lệ mặc nhiên.

3. **Một phần giao, một phần hoàn:** Bảng kết quả phải có dòng `K-E`: đã giao, POD tương ứng, thực thu 250.000 đồng; dòng `K-F`: đang xử lý hoàn, chưa có bằng chứng nhận hoàn, thực thu 0 đồng; dòng vận đơn: kết quả hỗn hợp, một kiện giao và một kiện còn trên luồng hoàn, tổng thực thu 250.000 đồng. Cần tiếp tục theo dõi bàn giao hoàn và bằng chứng người gửi nhận lại `K-F`, vì yêu cầu hoàn chưa chứng minh hàng đã về. Kết quả nộp và chuyển tiền của 250.000 đồng phải được theo dõi riêng.

4. **Thiết kế chốt luồng khi COD chưa khớp:** Bảng dưới đây tách phần hàng có thể kết thúc với nghĩa vụ tiền còn mở.

   | Phạm vi | Kết quả cần lưu | Khả năng đóng |
   |---|---|---|
   | `K-G` | Đã giao, POD hợp lệ, thực thu 120.000 đồng | Đóng phần giao nhận theo bằng chứng; không tuyên bố đối soát tiền hoàn tất |
   | `K-H` | Đã nhận hoàn, COD thực thu 0 đồng | Đóng phần hoàn theo xác nhận của người gửi |
   | `VD-020` | Một kiện giao, một kiện hoàn; tổng COD thực thu 120.000 đồng | Không dùng nhãn đã giao toàn bộ; chỉ đóng phạm vi hàng đã đủ căn cứ |
   | `THU-G`/`BK-G` | Thực thu 120.000 đồng, đã nộp phân bổ 115.000 đồng, lệch 5.000 đồng | Giữ mở hồ sơ chênh lệch đối soát |

   Chênh lệch là `120.000 − 115.000 = 5.000 đồng`; 80.000 đồng của kiện hoàn chưa từng được thu nên không cộng vào khoản thiếu. **Given** `THU-G` đã được ghi nhận một lần, **When** nhận lại cùng định danh sự kiện từ thiết bị, **Then** tổng thực thu vẫn là 120.000 đồng, không tạo khoản thu hay lần giao mới. **Given** bằng chứng thực thu 120.000 đồng và khoản nộp phân bổ 115.000 đồng, **When** kiểm tra đối soát, **Then** mở chênh lệch 5.000 đồng, giữ POD và kết quả hàng, không tự tạo phí để cân bằng. Bộ phận đối soát phối hợp người nộp và bên xác nhận nhận tiền để kiểm tra chứng từ, tham chiếu, phân bổ và điều chỉnh; chỉ kết luận trách nhiệm sau xác minh theo thẩm quyền, vì lệch sổ chưa tự chứng minh ai gây thiếu tiền.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao yêu cầu vận chuyển hợp lệ hoặc nhãn đã tạo chưa đủ để ghi kiện đã được nhận thực tế?
2. Khi một vận đơn có nhiều kiện, cần xác minh gì trước khi áp dụng bản quét vận đơn cho tất cả kiện?
3. Điểm khác nhau giữa một lần giao mới và việc thiết bị gửi lại kết quả của lần giao cũ là gì?
4. Một POD hợp lệ có chứng minh tiền COD đã nộp và đã chuyển cho người gửi không? Vì sao?
5. Khi một sự kiện cấp phát đến sau POD, vì sao không thể quyết định chỉ bằng thời gian máy chủ nhận hoặc đồng hồ thiết bị?

<details>
<summary>Đáp án gợi ý cho 5 câu hỏi tự kiểm tra</summary>

1. Yêu cầu hoặc nhãn mới xác nhận thông tin dự kiến. Cần bằng chứng bàn giao với kiện, số lượng, bên giao/nhận và chênh lệch thực tế; nếu không, mô hình sẽ ghi giữ hàng mà chưa có hàng.
2. Phải xác minh phạm vi của loại quét, danh sách kiện liên quan tại thời điểm quét và quy tắc nhận thay qua bao/bảng kê nếu có. Một mã chung không tự chứng minh từng kiện thành viên đã được kiểm nhận.
3. Lần giao mới có định danh và diễn biến tác nghiệp riêng. Bản gửi lại giữ cùng định danh sự kiện của nghiệp vụ đã xảy ra; không làm tăng số lần giao, POD hay tiền thu, vì mất mạng chỉ thay đổi cách truyền dữ liệu.
4. Không. POD chứng minh kết quả giao theo điều kiện dịch vụ; khoản thu, nộp và chuyển tiền cần chứng từ và đối soát riêng. Tách các căn cứ mới phát hiện được trường hợp hàng đã giao nhưng nghĩa vụ tiền chưa hoàn thành.
5. Thứ tự nhận có thể bị đảo do mất mạng, còn đồng hồ thiết bị có thể sai. Cần kiểm tra cùng đối tượng/lần giao, quan hệ nhân quả và bằng chứng; chỉ thêm sự kiện vào lịch sử khi đủ căn cứ, không làm lùi kết quả đã giao chỉ vì bản đến muộn.

</details>

## Checklist nghiệm thu

- [ ] Mỗi bước nêu rõ đầu vào, kết quả và căn cứ cho phép đi tiếp.
- [ ] Đơn hàng, kiện hàng, vận đơn và lần giao có định danh cùng phạm vi được phân biệt.
- [ ] Nhận hàng thực tế dựa trên danh sách thực nhận, không sao chép số lượng dự kiến.
- [ ] Mỗi điểm bàn giao xác định được bên giao, bên nhận và chênh lệch đang xử lý.
- [ ] Giao một phần chỉ đóng đúng phần hàng có POD hợp lệ và giữ phần còn lại trong luồng phù hợp.
- [ ] Yêu cầu hoàn, vận chuyển hoàn và xác nhận nhận hoàn không bị gộp thành một trạng thái.
- [ ] Bản gửi lại cùng sự kiện không làm tăng số lần giao, POD hay khoản thu.
- [ ] Sự kiện đến sai thứ tự được kiểm tra quan hệ nghiệp vụ và không tự làm lùi kết quả hợp lệ.
- [ ] COD thực thu, tiền nộp và tiền chuyển chủ hàng được đối chiếu theo chứng từ riêng.
- [ ] Chênh lệch tiền có hồ sơ, bên xác minh và quyết định có dấu vết, không được xóa bằng cách sửa kết quả hàng.

## Ghi nhớ khi mô tả luồng hàng

Một luồng logistics dùng được phải giúp người vận hành trả lời bốn câu: **kiện nào**, **ai đang giữ hoặc xử lý**, **bằng chứng nào xác nhận bước vừa xảy ra**, và **phần hàng/tiền nào còn mở**. Hãy bắt đầu từ đối tượng và sự kiện thực tế, rồi mới tổng hợp lên vận đơn hoặc đơn hàng.

Luồng chính chỉ là một khả năng. Chất lượng mô hình thể hiện rõ nhất khi hàng đi một phần, quét bị lặp, dữ liệu đến muộn, giao thất bại hoặc tiền không khớp. Các trường hợp đó cần đường xử lý có chủ thể và căn cứ, không phải một trạng thái chung “lỗi” để người dùng tự đoán bước tiếp theo.

## Tài liệu tham khảo

Các nguồn dưới đây hỗ trợ cách định danh và truy vết luồng hàng; chúng không thay thế quy tắc dịch vụ, phân bổ COD hoặc thẩm quyền bàn giao đã được doanh nghiệp xác nhận trong từng tình huống.

- [UNECE — White Paper on Integrated Track and Trace for Multimodal Transportation](https://unece.org/info/Trade/CEFACT/pub/364129): Tra cứu cách tiếp cận theo dõi liên thông hàng hóa qua nhiều bên và nhiều chặng vận chuyển, phù hợp việc xác định các điểm bàn giao trong luồng đầu-cuối.
- [GS1 — EPCIS Standard](https://ref.gs1.org/standards/epcis/): Tra cứu mô hình chia sẻ dữ liệu sự kiện để phân biệt điều đã xảy ra, đối tượng, địa điểm và thời điểm; hỗ trợ phân tích nhật ký quét, không tự áp đặt một máy trạng thái dịch vụ duy nhất.
- [GS1 — Logistic Label Guideline](https://www.gs1.org/docs/tl/GS1_Logistic_Label_Guideline.pdf): Tra cứu nhãn và định danh đơn vị logistics để liên kết kiện hoặc đơn vị xử lý vật lý với thông tin nhận, bàn giao và truy vết; không đồng nhất mã đơn vị logistics với mã đơn hàng hay lần giao.
