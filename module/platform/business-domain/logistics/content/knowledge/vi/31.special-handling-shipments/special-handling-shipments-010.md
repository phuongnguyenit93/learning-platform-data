# Thực hành xử lý kiện cần giữ lạnh bị chờ tại điểm giao quá thời gian cho phép

> **Trọng tâm bài học:** Một kiện đã đến điểm giao không đồng nghĩa với việc đã giao thành công. Khi thời gian chờ chạm ngưỡng điều khoản dịch vụ, hệ thống phải ngăn việc tiếp tục ghi nhận giao thông thường, giữ rõ ai đang giữ kiện và lưu nguyên bằng chứng.
>
> **Nguyên tắc cốt lõi:** Quyết định phải dựa trên bằng chứng của từng kiện, mốc thời gian được xác minh và đúng phiên bản điều khoản. Việc người nhận xuất hiện sau đó không tự xóa vi phạm đã phát sinh.

## Mục tiêu học tập

- Phân biệt kết quả ở cấp đơn hàng, kiện hàng, vận đơn và lần giao khi chỉ một kiện có POD hợp lệ.
- Tính mốc dừng từ thời điểm đến điểm giao được xác minh và kiểm chứng trường hợp đúng tại mốc giới hạn.
- Lập hồ sơ dừng có điều khoản, bằng chứng gốc và bên đang giữ kiện mà không suy diễn chất lượng vật phẩm.
- Xử lý quét trùng, cập nhật sai thứ tự và mất kết nối mà không đặt lại thời hạn hoặc sửa đè lịch sử.
- Đối chiếu COD có biên nhận với bảng kê và viết tiêu chí nghiệm thu cho nhánh chênh lệch, thiếu xác minh.

Bài này tập trung vào phân tích nghiệp vụ logistics: xác định mốc bắt đầu chờ, quyết định dừng đối với từng kiện, trách nhiệm bàn giao, xử lý sự kiện đến muộn và đối soát COD. Không bàn lại phương pháp BA cơ bản và không hướng dẫn kỹ thuật làm lạnh, đóng gói, bảo quản hay đánh giá chất lượng vật phẩm.

## 1. Bối cảnh thực hành và ranh giới quyết định

Tình huống sử dụng **hàng trang trí hư cấu, trơ, không có thành phần sinh học**: bộ khối trưng bày Tia Lam. Nhà sản xuất hư cấu khai báo một điều khoản dịch vụ có nhãn “cần giữ lạnh” trong hợp đồng. Các thời hạn dưới đây chỉ là số liệu giả định để học cách xử lý vi phạm; không phải khuyến nghị vận chuyển, ngưỡng an toàn hay điều kiện phù hợp cho hàng hóa thật.

Phạm vi bài học chỉ gồm:

- Ghi nhận việc chờ tại điểm giao theo điều khoản đã được khai báo.
- Dừng thao tác giao thông thường khi chạm ngưỡng hợp đồng.
- Lập hồ sơ vi phạm, duy trì dấu vết lưu giữ kiện và chuyển người có thẩm quyền quyết định.
- Phản ánh đúng phần đã giao, phần chưa giao và khoản tiền có bằng chứng đã thu.

Bài không sử dụng vật phẩm lâm sàng, sinh học hoặc nguy hiểm. Không suy ra tình trạng chất lượng từ thời gian chờ. Không đưa ra cách tiếp tục sử dụng, cách phục hồi điều kiện, đổi nhãn hay che giấu vi phạm.

### Hồ sơ lô giao giả định

| Đối tượng | Mã và dữ kiện |
|---|---|
| Đơn hàng | `DH-410`: một yêu cầu mua hai bộ khối trang trí |
| Kiện hàng | `K-410-A` và `K-410-B`, mỗi kiện chứa một bộ |
| Vận đơn | `VD-410`, liên kết hai kiện trong phạm vi tình huống này |
| Lần giao | `LG-410-01`, chuyến tiếp cận điểm giao đang được xét |
| Người đang giữ kiện | Nhân viên giao `NV-07`, đã nhận cả hai kiện bằng bảng kê xuất tuyến |
| Điều khoản áp dụng | `DK-TL-v3`, phiên bản đã được xác nhận trước khi xuất tuyến |
| Chính sách giao một phần | Được phép, ghi POD và COD riêng cho từng kiện |
| COD | 150.000 đồng/kiện; tổng dự kiến nếu giao đủ hai kiện là 300.000 đồng |
| Điểm giao | `DG-12`, cùng một điểm trong lần giao này |

**Phân biệt bốn khái niệm trước khi xử lý:**

- **Đơn hàng** thể hiện yêu cầu thương mại. Giao một kiện không làm cả đơn hàng thành “đã giao đủ”.
- **Kiện hàng** là đơn vị vật lý được quét, giữ và bàn giao. Điều kiện dừng trong bài được áp dụng ở cấp kiện.
- **Vận đơn** là hồ sơ tổ chức vận chuyển và truy vết. Không dùng một nhãn “đã giao” ở vận đơn để phủ lên hai kiện có kết quả khác nhau.
- **Lần giao** là một lần thực hiện giao tại điểm nhận. Mở màn hình mới, quét lại hoặc tạo một lần giao khác không làm biến mất vi phạm của lần trước.

Quan hệ một đơn, một vận đơn, hai kiện ở đây chỉ là cấu hình của ví dụ. Khi đặc tả hệ thống thật, BA phải xác nhận quan hệ thực tế thay vì biến cấu hình ví dụ thành quy tắc chung.

## 2. Chuyển điều khoản thành quy tắc thời gian có thể kiểm chứng

Điều khoản `DK-TL-v3` trong bài được diễn đạt chính xác như sau:

> Mỗi kiện bắt đầu tính chờ khi có sự kiện đến điểm giao hợp lệ của lần giao. Việc bàn giao thông thường phải hoàn tất trước mốc bắt đầu cộng 12 phút. Nếu tại mốc đó chưa có bằng chứng hoàn tất hợp lệ, kiện phải chuyển sang dừng xử lý giao và mở hồ sơ vi phạm.

**12 phút là giới hạn tùy ý của hợp đồng hư cấu**, không phải hướng dẫn bảo quản. Tại đúng mốc 12 phút, quyền hoàn tất giao thông thường đã hết. Quy định “trước mốc” được chọn rõ để không còn tranh luận giữa dấu `<` và `<=` khi nghiệm thu.

Với sự kiện đến điểm giao có thời điểm hợp lệ là 09:00:00:

```text
Mốc bắt đầu chờ = 09:00:00
Mốc dừng        = 09:12:00
Hoàn tất lúc 09:11:59: còn nằm trước mốc, nếu mọi điều kiện khác hợp lệ.
Hoàn tất lúc 09:12:00: không đủ điều kiện giao thông thường.
Hoàn tất lúc 09:13:00: không đủ điều kiện giao thông thường.
```

Thời gian trong bài cùng ngày, cùng múi giờ `Asia/Ho_Chi_Minh` và có độ chính xác đến giây. Ví dụ hoàn tất lúc 09:11:59 chỉ minh họa phép so sánh, không phải khuyến nghị chờ sát mốc để giao.

### Những điểm phải chốt trong hợp đồng dữ liệu

| Câu hỏi nghiệp vụ | Quy tắc đã chọn cho bài |
|---|---|
| Bắt đầu từ lúc gọi điện hay lúc thực sự đến? | Từ sự kiện đến điểm giao đã được xác thực; cuộc gọi không thay thế sự kiện này |
| Có dùng lúc máy chủ nhận bản tin không? | Không mặc định. Tách thời điểm sự kiện xảy ra khỏi thời điểm nhận bản tin |
| Cả hai kiện có bắt đầu cùng lúc không? | Có trong tình huống này vì cùng được đưa đến điểm giao trong cùng lần giao |
| Quét lại mã có tính lại từ đầu không? | Không; bản quét lặp không tạo một khoảng chờ mới |
| Gọi cho khách hay khách hẹn chờ có tạm dừng đồng hồ không? | Không theo `DK-TL-v3` |
| Mất kết nối có kéo dài thời hạn không? | Không; đó là ngoại lệ truyền dữ liệu, không phải ngoại lệ hợp đồng |
| Ai được sửa mốc bắt đầu? | Không sửa đè. Điều chỉnh hợp lệ phải qua hồ sơ hiệu chỉnh, nêu lý do, bằng chứng và người duyệt |
| Thay phiên bản điều khoản giữa lần giao? | Không áp ngược phiên bản mới để xóa vi phạm đang xét |

Một bộ đếm hiển thị trên ứng dụng chỉ hỗ trợ người dùng. Nguồn quyết định phải là mốc hợp lệ và phiên bản điều khoản đã lưu. Nếu ứng dụng khởi động lại, quyền giao không được khôi phục chỉ vì bộ đếm trên màn hình trở về số không.

### Thời điểm xảy ra và thời điểm ghi nhận

Mỗi sự kiện có ít nhất hai mốc:

- `occurred_at`: thời điểm sự kiện được cho là đã xảy ra.
- `received_at`: thời điểm hệ thống nhận được sự kiện.

Trong luồng trực tuyến bình thường, hệ thống đã xác thực sự kiện đến lúc 09:00:00 và nhận lúc 09:00:03, nên dùng 09:00:00 làm mốc hợp đồng. Với dữ liệu ngoại tuyến, thời gian trên thiết bị chỉ là một thành phần bằng chứng. Nếu đồng hồ thiết bị không đáng tin hoặc mốc thời gian mâu thuẫn, trạng thái phải thể hiện **chưa xác minh thời gian**, đồng thời ngăn hoàn tất giao thông thường. Không tự chọn mốc có lợi hơn để làm kiện trông như chưa quá hạn.

Thiếu bằng chứng thời gian chưa đủ để kết luận chắc chắn “đã vi phạm 12 phút”. Đây là lý do dừng do chưa đủ điều kiện xác minh, khác với lý do dừng vì đã xác định chạm ngưỡng. Hai lý do cần mã riêng để báo cáo và giải quyết đúng trách nhiệm.

## 3. Mô hình bằng chứng và trách nhiệm giữ kiện

Một dòng trạng thái “giao thất bại” không đủ để xử lý tranh chấp. Hồ sơ phải trả lời được: kiện nào, ở đâu, ai giữ, điều khoản nào bị chạm ngưỡng và bằng chứng gốc nào dẫn đến quyết định.

### Dữ liệu tối thiểu

| Nhóm dữ liệu | Nội dung cần có | Mục đích nghiệp vụ |
|---|---|---|
| Định danh | Mã đơn, vận đơn, kiện, lần giao, điểm giao | Tránh ghép POD hoặc COD của kiện khác |
| Sự kiện | `event_id`, loại sự kiện, nguồn gửi, người thực hiện | Phát hiện gửi lại và truy nguyên thao tác |
| Thời gian | `occurred_at`, `received_at`, múi giờ, mức xác minh thời gian | Xử lý dữ liệu đến muộn mà không sửa lịch sử |
| Điều khoản | Mã và phiên bản điều khoản, mốc bắt đầu, mốc dừng | Tái lập được phép tính dẫn tới dừng |
| Bằng chứng đến điểm | Tham chiếu quét đến, xác nhận điểm và nguồn kiểm chứng được phép | Xác lập mốc bắt đầu chờ |
| Bằng chứng giao | POD gắn đúng kiện, người nhận, thời điểm và tham chiếu xác nhận theo hợp đồng | Phân biệt đã giao thật với bấm nhầm trạng thái |
| Vi phạm | Mã hồ sơ, lý do, thời điểm quyết định, người hoặc hệ thống ra quyết định | Giữ rõ vi phạm dù có kết quả xử lý về sau |
| Lưu giữ, bàn giao | Bên đang giữ, nơi ghi nhận hiện tại, bàn giao đi/đến, xác nhận hai phía nếu có | Không để kiện mất trách nhiệm khi dừng giao |
| COD | Nghĩa vụ theo kiện, khoản thu, biên nhận, bảng kê và chênh lệch | Không dùng tổng tiền dự kiến thay cho tiền đã thu |
| Hiệu chỉnh | Giá trị trước/sau, lý do, người duyệt, tham chiếu bằng chứng | Điều chỉnh có kiểm soát, không sửa đè nhật ký gốc |

“Dừng giao” là quyết định về quyền thực hiện nghiệp vụ, **không phải một lần bàn giao vật lý**. Khi `K-410-B` bị dừng, `NV-07` vẫn là bên giữ kiện cho đến khi có biên nhận bàn giao tiếp theo. Việc mở yêu cầu hoàn không có nghĩa kho đã nhận hoàn; chỉ sự kiện kho thực nhận và kiểm đếm mới chuyển trách nhiệm giữ kiện sang kho.

Hồ sơ vi phạm có thể liên kết với phiếu xử lý nội bộ và yêu cầu quyết định từ chủ hàng theo thẩm quyền đã quy định. Một quyết định hành chính về sau không được xóa sự kiện quá hạn, biến lời khai thành POD hay tự kết luận hàng đạt chất lượng. Bài này dừng ở hồ sơ, quyết định ngừng giao và truy vết bằng chứng; không chỉ dẫn cách xử lý vật phẩm.

Chỉ thu thập dữ liệu người nhận cần cho xác nhận giao theo chính sách đã thống nhất. Phân quyền xem POD, thời hạn lưu và quyền xuất bằng chứng phải được chốt; không đưa dữ liệu liên hệ đầy đủ vào bảng điều hành mà người dùng không cần thấy.

## 4. Thiết kế trạng thái và điểm chặn

Nên tách ba trục để không trộn kết quả giao với tình trạng điều khoản hoặc tiền:

1. **Kết quả giao của kiện:** chưa giao, đã giao, kết thúc lần giao chưa giao được.
2. **Điều kiện xử lý:** được phép giao thông thường, dừng do chạm ngưỡng, dừng do thiếu xác minh.
3. **Đối soát tiền:** chưa phát sinh thu, đã ghi nhận thu, có chênh lệch, đã đối soát.

Ví dụ `K-410-B` có thể đồng thời là “chưa giao”, “dừng do chạm ngưỡng” và “chưa phát sinh thu”. Không gắn nhãn “hủy đơn” chỉ để biểu diễn ba điều này.

### Sơ đồ quyết định theo kiện

```mermaid
flowchart TD
    A["Tiếp nhận sự kiện đến điểm giao"] --> B{"Mốc thời gian đã xác minh?"}
    B -->|Chưa| C["Dừng do thiếu xác minh thời gian"]
    B -->|Có| D["Chờ theo mốc gốc đã xác nhận của từng kiện"]
    D --> E{"POD hợp lệ trước mốc dừng?"}
    D -->|Quét đến lặp| D
    E -->|Có| F["Ghi đã giao kiện và khoản thu có chứng từ"]
    E -->|Chưa có và chưa chạm mốc| D
    E -->|Chưa có và đã chạm mốc| G["Dừng giao và mở hồ sơ vi phạm"]
    G --> H["Giữ nguyên bên giữ kiện đến khi có bàn giao thật"]
    G -->|POD muộn khai trước mốc| I["Chờ xác minh và quyết định hiệu chỉnh"]
    C --> I
    H --> J["Tổng hợp giao một phần và đối chiếu COD riêng"]
    F --> J
```

Nhánh chờ xác minh không phải quyền tiếp tục giao. Sơ đồ mô tả quyết định nghiệp vụ, không mô tả điều kiện vật lý của vật phẩm; việc tổng hợp COD không thay thế biên nhận bàn giao kiện.

### Quy tắc chuyển trạng thái chính

| Trạng thái trước | Sự kiện/điều kiện | Kết quả cho phép | Bằng chứng hoặc điểm chặn |
|---|---|---|---|
| Đang thực hiện lần giao | Đến điểm giao được xác thực | Bắt đầu chờ cho các kiện còn chưa giao | Lưu mốc bắt đầu và phiên bản điều khoản |
| Đang chờ, trước mốc dừng | Bàn giao hợp lệ một kiện | Kiện đó đã giao; kiện còn lại tiếp tục chờ | POD riêng và phân bổ COD đúng kiện |
| Đang chờ | Quét đến gửi lại | Giữ nguyên mốc và trạng thái | Trả kết quả đã xử lý; không phát sinh đồng hồ mới |
| Đang chờ, chưa có hoàn tất hợp lệ | Đến mốc dừng | Dừng giao thông thường, tạo hồ sơ vi phạm | Một hồ sơ cho kiện và lần giao tương ứng |
| Đã dừng | Nhân viên bấm “đã giao” nhưng thiếu POD | Không chuyển sang đã giao | Giữ yêu cầu bị từ chối cùng lý do |
| Đã dừng | Bằng chứng mới cho rằng đã bàn giao trước mốc | Chờ xác minh và quyết định hiệu chỉnh có kiểm soát | Không tự xóa hồ sơ dừng hoặc tự nhận là đã giao |
| Đã dừng, nhân viên còn giữ kiện | Bàn giao vật lý cho bên được chỉ định | Cập nhật bên giữ theo biên nhận | Không đồng nhất với đã hoàn tất hoàn hàng |

Điểm chặn phải hoạt động ở nơi tiếp nhận lệnh nghiệp vụ, không chỉ ở nút bấm trên điện thoại. Nếu ứng dụng chưa nhận thông báo dừng vì mất mạng, lệnh hoàn tất gửi về sau vẫn phải được kiểm tra theo mốc thời gian, bằng chứng và trạng thái hiện hành.

Khi bộ xử lý thời hạn chạy chậm, hệ thống có thể ghi nhận hồ sơ lúc 09:12:05 nhưng phải lưu mốc có hiệu lực 09:12:00, thời điểm phát hiện 09:12:05 và nguyên nhân trễ nếu cần. Trễ xử lý không tạo thêm năm giây quyền giao. Một lệnh hoàn tất đến trong khoảng đó vẫn phải kiểm tra mốc hợp đồng.

### Tránh hai quyết định đồng thời

Có thể xảy ra việc bộ xử lý thời hạn và yêu cầu hoàn tất giao tới gần nhau. Yêu cầu nghiệp vụ không phải “bản tin nào tới trước thì thắng”, mà là:

- Chỉ công nhận hoàn tất khi có POD hợp lệ và thời điểm được xác minh nằm trước mốc dừng.
- Không cho hai kết quả cuối mâu thuẫn cùng có hiệu lực cho một kiện trong một lần giao.
- Nếu dữ liệu đến muộn làm thay đổi hiểu biết về sự kiện trước mốc, mở hồ sơ xác minh; không tự ghi đè theo thứ tự nhận bản tin.
- Lưu cả kết quả chấp nhận/từ chối lệnh và tham chiếu quy tắc đã dùng, để giải thích được quyết định khi đối soát.

## 5. Sản phẩm mẫu: dừng một kiện, không phủ nhận kiện đã giao

Tất cả giờ dưới đây thuộc cùng ngày. Sự kiện đến và POD của kiện A đã được xác thực. Kiện B chưa từng được bàn giao cho người nhận trong tình huống này.

| Giờ xảy ra | Giờ hệ thống nhận | Mã sự kiện | Dữ kiện |
|---|---|---|---|
| 09:00:00 | 09:00:03 | `ARR-01` | `NV-07` đến `DG-12` với cả hai kiện; mốc bắt đầu hợp lệ |
| 09:00:00 | 09:02:00 | `ARR-01` gửi lại | Gửi lại đúng sự kiện cũ; không phải lần đến mới |
| 09:08:00 | 09:08:04 | `POD-A-01` | Người nhận nhận `K-410-A`; POD hợp lệ; biên nhận thu 150.000 đồng |
| 09:09:00 | 09:20:00 | `NET-01` | Thiết bị ghi nhận mất kết nối; sự kiện được gửi khi kết nối lại |
| 09:12:00 | 09:12:00 | `STOP-B-01` | Bộ xử lý trung tâm dừng `K-410-B` vì chưa có hoàn tất hợp lệ |
| 09:13:00 | 09:20:05 | `REQ-B-01` | Nhân viên bấm nhầm “đã giao B” khi ngoại tuyến; không có POD B |
| 09:14:00 | 09:20:10 | `END-01` | Nhân viên ghi kết thúc chờ; vẫn giữ B, chưa giao B |
| 09:21:00 | 09:21:00 | `COD-BC-01` | Bảng kê nhân viên khai 170.000 đồng cho lần giao này |

### Đọc đúng chuỗi sự kiện

**Tại 09:08:** chỉ A đã giao. Đồng hồ của B không kết thúc và không được khởi động lại theo thời điểm giao A. Đơn hàng mới hoàn tất một phần; vận đơn phản ánh một kiện đã giao, một kiện còn chờ.

**Tại 09:12:** B chuyển sang dừng giao thông thường và mở hồ sơ vi phạm. A không bị chuyển ngược thành chưa giao vì B quá hạn. Người giữ B vẫn là `NV-07`.

**Tại 09:20:05:** yêu cầu `REQ-B-01` không làm B thành đã giao. Nó vừa thiếu POD, vừa mang thời điểm sau mốc dừng. Hệ thống lưu yêu cầu bị từ chối, không xóa nó và không biến nó thành bằng chứng đã bàn giao. Việc hệ thống nhận yêu cầu trước khi nhận `END-01` không làm đảo thứ tự thực tế.

**Tại 09:21:** số COD có bằng chứng đã thu là 150.000 đồng. Bảng kê khai 170.000 đồng gây chênh lệch khai báo `170.000 - 150.000 = +20.000 đồng`. Đây chưa phải kết luận nhân viên thừa tiền, người nhận trả thừa hay đã có tiền nộp quỹ. Cần kiểm tra chứng từ và tiền nộp thực tế trong luồng đối soát riêng.

### Kết quả mong đợi sau khi tiếp nhận đủ sự kiện

| Cấp quản lý | Kết quả phải thể hiện |
|---|---|
| Kiện A | Đã giao hợp lệ; POD và khoản thu 150.000 đồng liên kết đúng kiện |
| Kiện B | Chưa giao; dừng do chạm ngưỡng; có hồ sơ vi phạm; `NV-07` còn giữ |
| Lần giao | Kết thúc với kết quả giao một phần và một kiện bị dừng |
| Vận đơn | Một kiện đã giao, một kiện chưa giao và bị dừng; không “đã giao đủ” |
| Đơn hàng | Chưa hoàn tất đủ yêu cầu thương mại; không tự hủy toàn bộ đơn |
| COD | Nghĩa vụ đã phát sinh từ phần giao là 150.000 đồng; khoản khai chênh 20.000 đồng chờ đối soát |

Khoản 150.000 đồng gắn với B là COD dự kiến khi giao thành công, chưa phát sinh thu trong lần này. Không ghi khoản đó là khách đang nợ chỉ vì tổng đơn là 300.000 đồng. Bảng kê khai 170.000 đồng cũng không phải căn cứ sửa giá trị COD của kiện từ 150.000 đồng thành 170.000 đồng.

### Vì sao chọn thiết kế này?

1. **Ra quyết định theo kiện:** hai kiện dùng chung vận đơn nhưng có POD khác nhau. Vì vậy đầu ra phải giữ A đã giao và B chưa giao thay vì gom thành một kết quả thất bại hoặc thành công cho toàn bộ.
2. **Tách sự kiện, quyết định và quyền thao tác:** `REQ-B-01` vẫn được lưu nhưng không được công nhận là bàn giao. Nhánh ngoại tuyến tới muộn vì thế không thể xóa `STOP-B-01` hoặc tạo thêm khoản thu B.
3. **Tách trách nhiệm vật lý khỏi nhãn dừng:** `NV-07` còn giữ B sau khi kết thúc chờ. Chỉ biên nhận bàn giao tiếp theo mới đổi bên giữ, nên hồ sơ không làm kiện mất người chịu trách nhiệm.
4. **Đối chiếu tiền theo nguồn chứng từ:** +20.000 đồng là chênh lệch giữa bảng kê và biên nhận, không phải kết luận về tiền nộp. Thiết kế này giữ ngoại lệ tiền riêng và không làm sai POD A để ép tổng số khớp nhau.

Sản phẩm đầu ra hoàn chỉnh của ca là bảng kết quả sáu cấp ở trên, hồ sơ dừng B gắn `ARR-01`/`STOP-B-01`, yêu cầu bị từ chối `REQ-B-01` và ngoại lệ COD +20.000 đồng. Nhánh biên POD tới muộn khai trước mốc được xử lý ở mục tiếp theo, không tự áp kết luận của ca bấm nhầm B cho nhánh đó.

## 6. Những ngoại lệ BA phải đưa vào đặc tả

### Quét trùng không chỉ có một hình thức

Nếu cùng `event_id` và cùng nội dung được gửi lại, hệ thống trả kết quả cũ, không tạo lại hồ sơ chờ, thu tiền hay vi phạm. Nếu cùng mã sự kiện nhưng nội dung khác, giữ dấu vết xung đột và yêu cầu kiểm tra, không chọn ngẫu nhiên một nội dung.

Nếu thiết bị tạo mã sự kiện mới cho một thao tác quét đến lặp lại, chỉ kiểm tra `event_id` là chưa đủ. Cần quy tắc nghiệp vụ theo kiện, lần giao, điểm giao và khoảng chờ hiện hành. Một bản quét đến mới không tự tạo lần đến mới hoặc xóa mốc đã xác nhận. Bản ghi vẫn được lưu nhưng không tác động lại đồng hồ nếu không có một chuyển tiếp hợp lệ đã được xác nhận.

### Cập nhật sai thứ tự không được viết lại lịch sử

Tách nhật ký sự kiện gốc khỏi trạng thái tổng hợp đang hiển thị. Khi nhận sự kiện cũ, đánh giá nó trong ngữ cảnh của lần giao tương ứng, không chỉ so nhãn trạng thái cuối. Ví dụ một bản quét đến của lần giao trước gửi muộn không thể kéo kiện từ “đang chờ quyết định” trở lại “đang chờ giao”.

Một POD gửi muộn nhưng tuyên bố thời điểm trước mốc dừng là trường hợp cần xác minh, không tương đương với yêu cầu bấm nhầm sau mốc. Nếu bằng chứng được duyệt cho thấy đã bàn giao đúng hạn, hệ thống ghi quyết định hiệu chỉnh có tham chiếu hồ sơ gốc. Báo cáo phân biệt hồ sơ dừng được tạo ban đầu, kết quả xác minh và kết quả nghiệp vụ đã hiệu chỉnh; không xóa để làm tỷ lệ quá hạn đẹp hơn.

Nếu phát hiện một lần bàn giao thực tế xảy ra sau mốc, phải ghi nhận sự thật như sự cố cần giải quyết, không bỏ bằng chứng vì hệ thống đã chặn và cũng không chuyển thành giao đúng điều kiện. Dòng thời gian vật lý và kết quả tuân thủ hợp đồng là hai điều khác nhau.

### Ngoại tuyến không phải quyền kéo dài chờ

Ứng dụng có thể giữ bản ghi cục bộ và gửi lại khi kết nối, nhưng không được trình bày sự kiện chưa đồng bộ như kết quả đã được trung tâm chấp nhận. Trên giao diện phải phân biệt “đã lưu trên thiết bị”, “đã tiếp nhận”, “đã chấp nhận” và “cần xác minh”.

Nếu mốc bắt đầu đã được xác thực trước khi mất mạng như ca mẫu, thời hạn không thay đổi. Nếu toàn bộ mốc đến điểm giao chỉ có trên thiết bị và chưa xác thực, không tự suy ra đúng hạn hay quá hạn từ một đồng hồ chưa đáng tin. Tạo ngoại lệ thiếu xác minh và ngăn tiếp tục hoàn tất giao thông thường cho đến khi có quyết định hợp lệ.

### COD và trạng thái giao không sửa hộ nhau

- Có biên nhận tiền không tự chứng minh kiện đã được bàn giao; vẫn cần POD đúng kiện.
- Có POD không tự chứng minh đã thu đủ hoặc đã nộp tiền cho đơn vị vận chuyển.
- Chênh lệch bảng kê không làm mất hiệu lực POD đã xác nhận.
- Không thu thêm phần B để làm tổng tiền khớp 300.000 đồng trong khi B chưa giao.
- Nếu thực tế phát sinh tiền thu không đúng nghĩa vụ, ghi nhận đúng sự thật vào ngoại lệ tiền và xử lý theo thẩm quyền; không xóa khoản thu hoặc tự phân bổ sang kiện chưa giao.

BA cần làm rõ các số: COD dự kiến toàn vận đơn, nghĩa vụ của phần đã giao, khoản thu có chứng từ, số nhân viên khai, số tiền thực nộp và số đã đối soát. Mỗi số có nguồn riêng. Trong bài chỉ có ba số đã biết: dự kiến 300.000 đồng, nghĩa vụ/biên nhận phần đã giao 150.000 đồng, bảng kê khai 170.000 đồng; chưa có dữ liệu nộp quỹ.

### Mở lần giao khác không đóng hồ sơ vi phạm

Yêu cầu giao lại, chuyển người giữ hoặc hoàn hàng là các bước sau cần quyết định hợp lệ và chứng từ tương ứng. Không mở `LG-410-02` chỉ để bắt đầu lại 12 phút và đưa B về luồng bình thường. Nếu có quyết định bước tiếp theo, hồ sơ phải liên kết được với vi phạm của `LG-410-01` và lịch sử lưu giữ kiện.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Thấy vận đơn có một POD rồi ghi “giao đủ” | Dùng kết quả của A cho cả B làm mất kiện chưa giao và tăng sai nghĩa vụ COD | Tổng hợp từ kết quả từng kiện: A đã giao, B dừng chưa giao; vận đơn giao một phần |
| Nhận quét đến lặp rồi đặt lại 12 phút | Nhầm bản tin truyền lại với lần đến mới, làm mất dấu chạm ngưỡng | Giữ mốc gốc của kiện/lần giao; `ARR-01` gửi lại vẫn cho mốc dừng 09:12:00; mã mới nhưng cùng thao tác cũng không mặc nhiên tạo khoảng chờ |
| Lấy bản tin nhận sau cùng làm trạng thái đúng | Lẫn `received_at` với thứ tự thực tế khiến lệnh ngoại tuyến đảo kết quả dừng | Giữ cả hai mốc thời gian, kiểm liên kết lần giao và bằng chứng; `REQ-B-01` tới muộn vẫn bị từ chối |
| Chấp nhận POD đúng 09:12:00 là giao thông thường đúng hạn | Dịch sai “trước mốc” thành “không sau mốc”, tạo quyền giao ngoài điều khoản | Kiểm `thời điểm hoàn tất < mốc dừng`; nếu đã có bàn giao thật tại mốc, giữ sự thật và ghi sự cố không đúng điều kiện |
| Tạo yêu cầu hoàn rồi chuyển bên giữ thành kho | Đồng nhất một quyết định hành chính với bàn giao vật lý, làm hở trách nhiệm giữ B | Giữ `NV-07` cho đến biên nhận kho thực nhận; yêu cầu hoàn chỉ là đầu việc chờ xử lý |
| Sửa tiền thu thành 170.000 đồng hoặc thu cả B để khớp bảng kê | Dùng số khai thay chứng từ, làm sai tiền thu của A và tạo nghĩa vụ chưa phát sinh cho B | Giữ biên nhận 150.000 đồng, mở chênh +20.000 đồng; xác minh tiền thực nộp riêng, không tự phân bổ sang B |
| Kết luận “hỏng” hoặc “vẫn đạt” chỉ từ thời gian chờ | Suy diễn chất lượng vật phẩm ngoài bằng chứng và phạm vi BA của bài | Chỉ ghi dừng theo điều khoản hoặc thiếu xác minh; không thêm hướng dẫn phục hồi, bảo quản hay kết luận chất lượng |

## Bài thực hành

Các bài là những nhánh giải độc lập: hoàn thành bài trước không bổ sung sự kiện hoặc phê duyệt cho bài sau. Cả bốn bài chỉ dùng hàng trang trí Tia Lam hư cấu, trơ, không sinh học và giới hạn hợp đồng tùy ý; không suy ra điều kiện vận chuyển cho hàng thật.

### Bài 1. Lập quyết định từ ca giao một phần

Sử dụng duy nhất dữ kiện ở các mục 1, 2 và 5. Không giả định thêm khách đã nhận B, nhân viên đã nộp quỹ hoặc đã có phê duyệt giao lại.

1. Tính mốc dừng của A và B trước khi có giao một phần. Chỉ ra sự kiện nào có thể làm thay đổi kết quả của từng kiện và sự kiện nào không được đặt lại mốc.
2. Lập một dòng quyết định cho B gồm: mã kiện, lần giao, điều khoản, mốc bắt đầu, mốc dừng, bằng chứng dẫn tới dừng, người đang giữ và trạng thái hiện tại.
3. Viết kết quả ở cấp đơn hàng, vận đơn và lần giao sau khi đã nhận `END-01`. Giải thích vì sao không dùng “giao thất bại toàn bộ”.
4. Tính chênh lệch của `COD-BC-01`. Nêu dữ liệu đã biết và dữ liệu còn thiếu để kết luận đối soát tiền.
5. Viết ba tiêu chí nghiệm thu: quét đến gửi lại; lệnh giao B ngoại tuyến tới muộn; bảng kê COD khác biên nhận.
6. Nêu hai hành vi hệ thống phải chặn và hai bằng chứng phải giữ dù lệnh bị từ chối.

**Đầu ra:** hai bảng riêng: bảng bằng chứng theo thứ tự xảy ra và bảng quyết định đang có hiệu lực, kèm phép tính COD và ba tiêu chí nghiệm thu. Một bảng giúp tái dựng sự việc; bảng còn lại giúp vận hành biết được phép làm gì tiếp theo.

### Bài 2. POD tới muộn cần xác minh (Thẻ X)

**Đầu vào độc lập:** cùng bối cảnh thời hạn 09:12:00 theo `DK-TL-v3`, một kiện đã có hồ sơ dừng vì chưa có POD được chấp nhận tại mốc. POD mới gửi đến lúc 09:20:00, khai đã bàn giao lúc 09:11:30; mức xác minh thời gian và tính hợp lệ POD chưa có kết luận. Không gán cho nhánh này dữ kiện “bấm nhầm, không có POD” của Bài 1.

**Đầu ra:** nêu hai quyết định tự động không được thực hiện, vai trò nhận đầu việc xác minh và ít nhất ba nội dung bằng chứng cần đối chiếu trước khi hiệu chỉnh.

### Bài 3. Bàn giao đúng tại mốc dừng (Thẻ Y)

**Đầu vào độc lập:** sự kiện đến của một kiện đã được xác minh lúc 09:00:00; `DK-TL-v3` yêu cầu hoàn tất trước 09:12:00. Hệ thống nhận một sự kiện “hoàn tất giao” có thời điểm chính xác 09:12:00 và POD đầy đủ. Không có ngoại lệ gia hạn.

**Đầu ra:** kết luận riêng về tuân thủ điều khoản, giải thích phép so sánh và liệt kê hai nhóm dữ liệu phải giữ nếu bàn giao vật lý đã xảy ra thật. Không đưa ra cách xử lý vật phẩm.

### Bài 4. Thiết kế điểm chặn khi thiếu xác minh (Thẻ Z)

**Đầu vào độc lập:** toàn bộ sự kiện đến điểm giao của một kiện chỉ có trên thiết bị ngoại tuyến; đồng hồ thiết bị bị phát hiện sai và chưa thể xác minh thời điểm đến. `NV-07` đang giữ kiện, chưa có POD hợp lệ hoặc biên nhận bàn giao tiếp theo; điều khoản áp dụng vẫn là `DK-TL-v3` với giới hạn tùy ý 12 phút.

**Đầu ra:** xác định điều gì chưa thể kết luận, trạng thái dừng phù hợp và thao tác bị chặn. Viết ba tiêu chí Given–When–Then cho: tiếp nhận mốc chưa xác minh, gửi lại cùng sự kiện, và nhận yêu cầu hoàn tất khi việc xác minh chưa kết thúc. Nêu những trường còn thiếu của hồ sơ dừng, không tự điền giờ có lợi cho kiện.

### Đáp án gợi ý

<details>
<summary>Bài 1: quyết định từ bằng chứng và đối chiếu COD</summary>

**Câu 1:** cả hai kiện có mốc ban đầu 09:12:00. POD A lúc 09:08:00 hoàn tất giao A trước mốc. B chưa giao nên bị dừng tại 09:12:00. `ARR-01` gửi lại, mất kết nối và việc giao A không đặt lại đồng hồ B.

**Câu 2:** dòng quyết định tối thiểu là:

```text
Kiện: K-410-B | Lần giao: LG-410-01 | Điều khoản: DK-TL-v3
Bắt đầu: 09:00:00 | Mốc dừng có hiệu lực: 09:12:00
Căn cứ: ARR-01 hợp lệ; chưa có POD B hợp lệ; STOP-B-01
Trạng thái giao: chưa giao | Điều kiện: dừng do chạm ngưỡng
Bên đang giữ: NV-07 | Tiếp theo: hồ sơ vi phạm chờ quyết định theo thẩm quyền
```

`REQ-B-01` phải được liên kết như một yêu cầu bị từ chối, không phải căn cứ ghi đã giao. `END-01` chứng minh nhân viên kết thúc chờ và còn giữ B, không chứng minh đã bàn giao cho kho.

**Câu 3:** đơn hàng chưa hoàn tất đủ; vận đơn có một kiện đã giao, một kiện dừng chưa giao; lần giao kết thúc với kết quả giao một phần. “Giao thất bại toàn bộ” sai vì đã có POD A hợp lệ và khoản thu tương ứng.

**Câu 4:** chênh lệch số khai so với biên nhận là **+20.000 đồng**. Biết nghĩa vụ phần đã giao và biên nhận đều là 150.000 đồng, số khai là 170.000 đồng. Chưa biết số thực nộp, chứng từ giải thích khoản chênh và quyết định xử lý đối soát. Không thể kết luận đã đối soát xong.

**Câu 5:** tiêu chí phải kiểm được cả trạng thái và tác dụng phụ. Ví dụ: gửi lại `ARR-01` không đổi mốc 09:12:00, không nhân đôi đồng hồ; tiếp nhận `REQ-B-01` không tạo POD hoặc COD B; nhận bảng kê 170.000 đồng không tự sửa khoản thu 150.000 đồng.

**Câu 6:** phải chặn tự đưa B về quyền giao thông thường và tự ghi giao đủ cả vận đơn. Phải giữ yêu cầu `REQ-B-01` cùng lý do bị từ chối, đồng thời giữ các mốc thời gian gốc và tham chiếu điều khoản. Nhật ký đến điểm, POD A và hồ sơ dừng B cũng không được sửa đè.

</details>

<details>
<summary>Bài 2: xử lý POD tới muộn ở Thẻ X</summary>

Không tự chuyển sang giao thành công hoặc xóa hồ sơ dừng chỉ vì `occurred_at` khai là trước mốc. Tạo đầu việc cho vai trò được phân quyền xác minh POD, thời gian và liên kết kiện/lần giao; chỉ hiệu chỉnh sau kết luận có bằng chứng. Không tự kết luận POD giả chỉ vì gửi muộn.

Ít nhất phải đối chiếu: tính hợp lệ của POD, độ tin cậy của mốc 09:11:30 và liên kết đúng kiện/lần giao. Giữ giờ nhận 09:20:00 cùng hồ sơ dừng ban đầu, vì hiệu chỉnh có kiểm soát phải giải thích được bằng chứng mới nào làm thay đổi kết quả chứ không sửa mất quyết định cũ.

</details>

<details>
<summary>Bài 3: phân biệt tuân thủ điều khoản và bàn giao thật ở Thẻ Y</summary>

Không phải giao thông thường đúng điều kiện vì hợp đồng yêu cầu hoàn tất **trước** 09:12:00; `09:12:00 < 09:12:00` là sai. Nếu đã có bàn giao vật lý, vẫn lưu POD và sự thật bàn giao, đồng thời ghi sự cố tại ngưỡng để xử lý; không che sự kiện thật hoặc đổi giờ để thành đúng hạn.

Hai nhóm cần giữ là: (1) POD, thời điểm thực tế, bên giao/nhận và liên kết kiện/lần giao; (2) phiên bản điều khoản, mốc dừng, kết quả kiểm không đúng điều kiện và hồ sơ sự cố. Tách hai nhóm giúp báo cáo không phủ nhận sự thật vật lý nhưng cũng không gọi đó là giao đúng điều kiện.

</details>

<details>
<summary>Bài 4: điểm chặn và tiêu chí nghiệm thu cho Thẻ Z</summary>

Chưa đủ căn cứ kết luận chính xác đã vượt ngưỡng 12 phút. Ghi ngoại lệ chưa xác minh thời gian và chặn hoàn tất giao thông thường; không tự gia hạn hoặc mặc định đúng hạn. Bên giữ vẫn là `NV-07` vì chưa có bàn giao vật lý tiếp theo.

- **Given** chỉ có mốc đến từ đồng hồ không đáng tin, **When** tiếp nhận sự kiện, **Then** lưu thời gian khai cùng cờ chưa xác minh, tạo hồ sơ thiếu xác minh và không xác nhận một giờ dừng tuyệt đối hoặc vi phạm 12 phút. Chưa có mốc tin cậy nên không được suy ra kết luận thời hạn.
- **Given** hồ sơ thiếu xác minh đã tồn tại, **When** cùng sự kiện được gửi lại với nội dung không đổi, **Then** trả kết quả cũ, không nhân đôi hồ sơ và không đặt lại thời hạn. Gửi lại chỉ thay đường truyền, không bổ sung bằng chứng thời gian.
- **Given** việc xác minh còn mở, **When** có yêu cầu hoàn tất giao, **Then** không chấp nhận hoàn tất thông thường, lưu yêu cầu và lý do chặn; không tạo POD hoặc khoản thu giả. Thiếu bằng chứng không được biến thành quyền tiếp tục giao.

Hồ sơ ghi điều khoản `DK-TL-v3`, lý do thiếu xác minh, bên giữ và tham chiếu sự kiện gốc; để rõ “chưa xác minh” cho mốc bắt đầu và mốc dừng có hiệu lực. Cần bổ sung căn cứ xác minh thời gian và quyết định của vai trò được phân quyền trước khi xác định kết quả thời hạn; không tự điền 09:00:00 từ một nhánh khác.

</details>

## 7. Từ kết quả thực hành sang đặc tả có thể nghiệm thu

Một bản đặc tả cho luồng này phải đủ để vận hành, phát triển và đối soát cùng hiểu một kết quả. Không cần mô tả công nghệ làm lạnh; chỉ mô tả tác động của ứng dụng giao nhận, nhật ký quét, đồng bộ và quyết định thời hạn lên hoạt động thực tế.

### Tập tiêu chí nghiệm thu cốt lõi

| Mã | Bối cảnh và hành động | Kết quả cần kiểm |
|---|---|---|
| `AC-01` | Đến điểm giao hợp lệ lúc 09:00:00 theo `DK-TL-v3` | Ghi mốc dừng 09:12:00 cho từng kiện chưa giao; lưu phiên bản điều khoản |
| `AC-02` | Nhận lại `ARR-01` với nội dung không đổi | Không thêm khoảng chờ, không đổi mốc, không nhân đôi tác vụ dừng |
| `AC-03` | A có POD hợp lệ lúc 09:08:00 và thu 150.000 đồng | A đã giao; B vẫn chờ; nghĩa vụ phần đã giao là 150.000 đồng |
| `AC-04` | Đến 09:12:00, B chưa có hoàn tất hợp lệ | B bị dừng; có đúng một hồ sơ vi phạm nghiệp vụ cho kiện/lần giao/lý do này; A không bị đảo kết quả |
| `AC-05` | Tác vụ dừng chạy trễ hoặc chạy lại nhiều lần | Không kéo dài quyền giao; không nhân đôi hồ sơ vi phạm; phân biệt mốc có hiệu lực với lúc xử lý |
| `AC-06` | `REQ-B-01` tới sau khi kết nối lại, không có POD B | Không công nhận B đã giao; lưu yêu cầu, thời gian gốc và lý do từ chối; không tạo khoản thu B |
| `AC-07` | `END-01` tới sau yêu cầu bấm nhầm | Không ghi “bản tin cuối thắng”; giữ B chưa giao, bị dừng và do `NV-07` giữ |
| `AC-08` | Nhận bảng kê khai 170.000 đồng khi biên nhận là 150.000 đồng | Mở chênh lệch +20.000 đồng; không sửa POD, nghĩa vụ COD hoặc tự xác nhận nộp quỹ |
| `AC-09` | Nhận POD muộn khai thời điểm trước mốc nhưng chưa xác minh | Có hồ sơ chờ xác minh; không tự công nhận đúng hạn hoặc xóa quyết định dừng |
| `AC-10` | Người dùng cố mở lần giao khác để xóa giới hạn cũ | Không tự trả B về luồng giao; yêu cầu quyết định đúng thẩm quyền và giữ liên kết vi phạm cũ |

Ngoài kết quả trên màn hình, phải kiểm số hồ sơ vi phạm, số khoản thu, người giữ kiện, nhật ký quyết định và thông tin tổng hợp ở đơn/vận đơn. Một màn hình hiển thị đúng nhưng sổ COD bị nhân đôi vẫn là không đạt.

### Hồ sơ dừng có thể bàn giao cho vận hành

Phiếu dừng nên đưa được cho người tiếp nhận mà không cần họ suy từ ghi chú tự do:

- Kiện, vận đơn, đơn hàng, lần giao và điểm giao liên quan.
- Mốc bắt đầu, mốc dừng, thời điểm phát hiện và độ tin cậy của nguồn thời gian.
- Điều khoản cùng phiên bản áp dụng; lý do “chạm ngưỡng” hoặc “thiếu xác minh” được tách rõ.
- POD đã có cho phần giao, phần chưa có POD và danh sách sự kiện đang chờ xác minh.
- Người đang giữ kiện; lần bàn giao vật lý gần nhất; bên nhận đầu việc tiếp theo.
- COD của phần đã giao, tiền có chứng từ, số khai và chênh lệch chưa giải quyết.
- Trạng thái quyết định và người có thẩm quyền xử lý; tham chiếu mọi hiệu chỉnh về sau.

Thông báo nội bộ nên trung tính, chẳng hạn: “K-410-B dừng giao theo DK-TL-v3 từ 09:12:00; chưa có POD hợp lệ; NV-07 đang giữ; hồ sơ VP-410-B chờ quyết định.” Không viết “hàng hỏng” khi chưa có căn cứ, cũng không viết “vẫn đạt” chỉ vì người nhận đồng ý nhận muộn.

**Điểm cốt lõi:** giới hạn chờ phải biến thành một quyền nghiệp vụ có điểm dừng rõ ràng. Khi quá ngưỡng, điều cần bảo vệ là sự thật của từng kiện, trách nhiệm giữ hàng và tính minh bạch của bằng chứng. Không dùng thao tác quét lại, thứ tự đồng bộ hay việc khớp tổng COD để làm mất dấu vi phạm.

## Câu hỏi tự kiểm tra

1. Vì sao một vận đơn có POD hợp lệ vẫn có thể chưa được ghi nhận “đã giao đủ”?
2. `occurred_at` và `received_at` trả lời hai câu hỏi khác nhau nào? Chỉ giữ giờ nhận bản tin gây rủi ro gì?
3. “Dừng giao” khác “đã bàn giao lại cho kho” ở điểm nào về trách nhiệm giữ kiện?
4. Nếu hai bản tin cùng `event_id` nhưng nội dung khác nhau, có thể coi bản tin thứ hai là một lần gửi lại thông thường không? Vì sao?
5. Có được dùng phiên bản điều khoản mới ban hành để xóa vi phạm của lần giao đang xét không?
6. Vì sao POD hợp lệ và biên nhận COD vẫn chưa đủ để khẳng định nhân viên đã nộp tiền, đối soát xong?

<details>
<summary>Đáp án sáu câu hỏi tự kiểm tra</summary>

1. POD chỉ chứng minh phạm vi kiện được xác nhận, không tự phủ lên toàn bộ vận đơn. Phải tổng hợp từ từng kiện và chính sách giao một phần; trong ca mẫu A đã giao nhưng B vẫn chưa giao.
2. `occurred_at` mô tả thời điểm được khai là sự kiện xảy ra, còn `received_at` là lúc hệ thống nhận bản tin. Chỉ giữ giờ nhận sẽ khiến sự kiện ngoại tuyến trông như xảy ra muộn hơn thực tế; thời điểm khai cũng phải được xác minh chứ không mặc nhiên tin cậy.
3. Dừng giao thu hồi quyền hoàn tất nghiệp vụ thông thường, không chuyển quyền giữ kiện về mặt vật lý. Bên đang giữ chỉ thay đổi theo biên nhận bàn giao thực tế, nên yêu cầu hoàn chưa đủ để ghi kho đã nhận.
4. Không. Cùng mã nhưng khác nội dung là xung đột dữ liệu cần giữ cả dấu vết và xác minh, không phải bản sao có thể bỏ qua hoặc dùng để sửa đè. Nếu tự nhận bản sau, một mốc thời gian hay POD có thể bị thay mà không có quyết định hiệu chỉnh.
5. Không được áp ngược phiên bản mới để làm biến mất vi phạm cũ. Phải lưu phiên bản đã áp dụng lúc thực hiện cùng mọi quyết định hiệu chỉnh hợp lệ, vì cần tái lập được căn cứ dừng của lần giao đó.
6. POD chứng minh bàn giao trong phạm vi xác nhận, biên nhận COD chứng minh khoản thu được ghi nhận; cả hai không phải chứng từ nộp quỹ. Muốn xác nhận đã đối soát còn phải có số thực nộp, chứng từ và kết quả xử lý chênh lệch theo thẩm quyền.

</details>

## Checklist nghiệm thu

- [ ] Mỗi quyết định chỉ rõ mã kiện, lần giao, vận đơn và đơn hàng liên quan; không dùng POD A cho B.
- [ ] Mốc bắt đầu có nguồn xác minh và phiên bản điều khoản; quy tắc “trước mốc” được kiểm cả tại đúng 09:12:00.
- [ ] Hồ sơ phân biệt dừng do chạm ngưỡng với dừng do thiếu xác minh; không kết luận quá hạn khi mốc chưa đáng tin.
- [ ] Quét đến gửi lại không đổi mốc, không tạo thêm khoảng chờ, khoản thu hoặc hồ sơ vi phạm nghiệp vụ.
- [ ] Cùng mã sự kiện nhưng khác nội dung được giữ như xung đột; không tự nhận bản sau để sửa bản trước.
- [ ] Lệnh hoàn tất ngoại tuyến tới muộn được kiểm bằng chứng và thời điểm; từ chối vẫn lưu yêu cầu cùng lý do.
- [ ] Kết quả tổng hợp giữ A đã giao, B chưa giao; không hiển thị đơn hoặc vận đơn đã giao đủ.
- [ ] Bên giữ B vẫn là `NV-07` cho đến biên nhận bàn giao thật; yêu cầu hoàn hoặc kết thúc chờ không chuyển trách nhiệm sang kho.
- [ ] COD dự kiến, nghĩa vụ phần đã giao, khoản thu có biên nhận, số khai và số thực nộp được đối chiếu riêng; +20.000 đồng vẫn là chênh lệch chờ xử lý.
- [ ] POD muộn khai trước mốc đi qua xác minh; hiệu chỉnh lưu người duyệt, lý do, giá trị trước/sau và hồ sơ gốc.
- [ ] Quyền xem và xuất POD chỉ cung cấp dữ liệu người nhận cần thiết; nhật ký quyết định không bị sửa đè để làm đẹp báo cáo.
- [ ] Hồ sơ chỉ kết luận quyền nghiệp vụ và tình trạng bằng chứng; không suy ra chất lượng, hướng dẫn bảo quản hoặc dùng lần giao mới để xóa vi phạm.

## Tài liệu tham khảo

- [GS1 EPCIS Standard](https://ref.gs1.org/standards/epcis/): Tra cứu mô hình sự kiện truy vết, thời điểm xảy ra/ghi nhận và bối cảnh điểm đọc để thiết kế nhật ký bàn giao có thể đối chiếu.
- [GS1 Core Business Vocabulary, Release 2.0](https://ref.gs1.org/standards/cbv/2.0.0/): Tra cứu từ vựng bước nghiệp vụ và trạng thái; dùng khi thống nhất ý nghĩa sự kiện giữa các bên, không tự đồng nhất mã trạng thái nội bộ với chuẩn.
- [IETF RFC 3339: Date and Time on the Internet: Timestamps](https://www.rfc-editor.org/rfc/rfc3339): Tra cứu định dạng dấu thời gian và độ lệch UTC để tránh diễn giải khác nhau khi đồng bộ sự kiện giao nhận.

Các nguồn hỗ trợ cấu trúc bằng chứng và cách biểu diễn dữ liệu, không quy định giới hạn 12 phút, tiền COD hoặc kết luận chất lượng trong bài. `DK-TL-v3` và mọi con số của ca Tia Lam vẫn là giả định học tập riêng, không phải tiêu chuẩn vận chuyển hàng thật.
