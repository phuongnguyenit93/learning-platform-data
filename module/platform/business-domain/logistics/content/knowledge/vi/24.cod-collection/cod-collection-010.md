# Thực hành xử lý giao một phần kèm yêu cầu giảm số tiền thu hộ

> **Trọng tâm bài học:** Phân tích một lần giao một phần bằng cách nối danh sách kiện thực giao, phê duyệt giảm COD, bằng chứng giao hàng và bảng kê thu hộ. **Nguyên tắc cốt lõi:** Chỉ thay đổi chỉ dẫn thu khi có ủy quyền hợp lệ; luôn tách số được phép thu, số thực thu và số thực nộp để không che mất hàng còn giữ hoặc tiền chênh lệch.

## Mục tiêu học tập

- Phân biệt đơn hàng, vận đơn, kiện hàng và lần giao trong cùng một hồ sơ giao một phần.
- Tính số COD mới từ tiền hàng, ưu đãi, trả trước và quy tắc phí của đúng phần hàng được nhận.
- Xác định người có quyền phê duyệt, phạm vi phê duyệt và thời điểm thay đổi COD được phép thực thi.
- Lập bộ chứng từ giữ được COD ban đầu, COD được duyệt, số thực thu, số thực nộp và trách nhiệm giữ từng kiện.
- Viết tiêu chí nghiệm thu cho quét trùng, sự kiện đến sai thứ tự, lệnh phiên bản cũ, mất kết nối và chênh thiếu khi nộp COD.

## Bối cảnh và phạm vi

Một khách hàng đồng ý nhận hai trong ba kiện nhưng đề nghị nhân viên giao hàng thu ít hơn số COD trên ứng dụng. Nhân viên cần biết mình được giao kiện nào, được thu bao nhiêu và phải giữ lại kiện nào. Bộ phận đối soát cần biết khoản giảm là phần hàng không giao, ưu đãi mới hay một khoản thiếu tiền. Nếu chỉ sửa một ô “COD” rồi đánh dấu “giao thành công”, ba câu hỏi này sẽ không còn trả lời được bằng chứng từ.

Bài thực hành này tập trung vào phân tích nghiệp vụ logistics: nối yêu cầu của người nhận với quyền phê duyệt của chủ hàng, trạng thái kiện hàng, bằng chứng giao hàng và bảng kê thu hộ. Không mặc định mọi dịch vụ vận chuyển đều cho phép giao một phần hoặc mở kiện kiểm hàng. Toàn bộ mã, số tiền và quy định dưới đây là dữ liệu giả lập phục vụ học tập, không phải chính sách chung của một hãng vận chuyển.

Bài chỉ xét hàng hóa thông thường, lô hàng có chủ thể giao nhận hợp lệ và việc thu hộ được ủy quyền rõ ràng. Không xét hàng hạn chế, thu ngoài sổ hoặc thay đổi chứng từ để che lệch tiền.

### Bốn đối tượng không được đánh đồng

| Đối tượng | Vai trò trong tình huống |
|---|---|
| Đơn hàng `DH-4826` | Giao dịch bán hàng của chủ hàng; chứa hàng bán, ưu đãi và tiền trả trước |
| Vận đơn `VD-4826` | Hồ sơ thực hiện dịch vụ vận chuyển và chỉ dẫn thu hộ; trong bài này gom ba kiện của một đơn |
| Kiện `K-01`, `K-02`, `K-03` | Đơn vị vật lý được quét, giao và bàn giao lại; mỗi kiện có mã riêng |
| Lần giao `LG-01` | Một lần nhân viên đến giao vận đơn; chứa kết quả nhận/từ chối và chứng cứ của lần đó |

Quan hệ “một đơn, một vận đơn, ba kiện” chỉ là giả định của bài. Không biến nó thành ràng buộc chung: trong vận hành thực tế, một đơn có thể tách nhiều vận đơn, một vận đơn có thể được giao nhiều lần. Một kiện không được coi là đã về chủ hàng chỉ vì khách từ chối nhận ở `LG-01`.

## Hồ sơ tình huống và quy định đã thống nhất

### Chỉ dẫn dịch vụ áp dụng cho bài tập

Chủ hàng `CH-218` và đơn vị vận chuyển đã thống nhất các quy định sau trước khi phát sinh lần giao:

1. Vận đơn này được phép giao một phần **theo nguyên kiện**. Khách có thể nhận hoặc từ chối từng kiện nhưng không tách lấy một sản phẩm trong `K-01` tại cửa nhà.
2. Nhân viên không tự quyết định giảm COD. Người nhận được đề nghị; nhân viên được lập yêu cầu; tài khoản có quyền của `CH-218` phê duyệt qua kênh đã xác thực của hệ thống.
3. Phê duyệt phải chỉ rõ vận đơn, lần giao, danh sách kiện được giao, kiện không giao, lý do, số tiền và thời hạn hiệu lực. Một tin nhắn hoặc ảnh chụp do khách đưa chưa đáp ứng điều kiện này.
4. Ưu đãi và tiền trả trước được phân bổ sẵn theo kiện. Khi một kiện không được giao, không chuyển phần ưu đãi hoặc trả trước của kiện đó sang các kiện được nhận trong lần giao này.
5. Phí giao thu từ người nhận là `30.000 đồng` nếu lần giao có ít nhất một kiện được nhận. Không phân bổ phí này theo tỷ lệ giá trị hàng. Phí hoàn, nếu có, do chủ hàng xử lý riêng, không tự cộng vào COD lần này.
6. Tiền trả trước gắn với kiện bị từ chối được chủ hàng xử lý riêng với người mua. Đơn vị vận chuyển không lấy tiền COD để hoàn khoản đó tại cửa nhà.
7. Trước khi giao hàng và nhận tiền theo mức mới, thiết bị phải đồng bộ được phê duyệt còn hiệu lực và kiểm tra phiên bản COD hiện hành. Nếu chưa xác minh được, tạm dừng; không dùng ước tính để hoàn tất giao hàng.
8. Nhân viên được ghi nhận bằng chứng và số tiền thực nhận khi việc thu đã xảy ra. Không xóa sự kiện chỉ vì gửi lên máy chủ chậm hoặc vì cần chờ kiểm tra một chứng cứ khác.
9. Sau khi đã thu tiền, một thay đổi mới không được ghi đè số đã thu. Nếu phát sinh sửa sai hợp lệ, phải có nghiệp vụ điều chỉnh riêng, người phê duyệt và dấu vết đối chiếu.

Đây là các đầu vào nghiệp vụ của bài tập. Trong một dự án khác, nếu hợp đồng cấm giao một phần hoặc không xác định được số tiền cho từng phần hàng, BA phải ghi nhận thiếu điều kiện và dừng nhánh giảm COD, không tự tạo ra quyền cho nhân viên giao hàng.

### Hàng hóa và số tiền ban đầu

Đơn vị tiền: đồng Việt Nam. Các phép tính của bài dùng số nguyên đồng, không phát sinh phần lẻ hoặc vấn đề làm tròn.

| Kiện | Hàng trong kiện | Tiền hàng trước giảm | Ưu đãi phân bổ | Tiền hàng sau giảm | Trả trước phân bổ | Phần tiền hàng còn phải thu |
|---|---|---:|---:|---:|---:|---:|
| `K-01` | Hai bộ hộp đựng đồ, mỗi bộ `240.000` | 480.000 | 48.000 | 432.000 | 96.000 | 336.000 |
| `K-02` | Một giá để đồ | 320.000 | 32.000 | 288.000 | 64.000 | 224.000 |
| `K-03` | Một thảm bàn | 200.000 | 20.000 | 180.000 | 40.000 | 140.000 |
| **Tổng** | | **1.000.000** | **100.000** | **900.000** | **200.000** | **700.000** |

Số COD ban đầu của `VD-4826`, phiên bản `v1`:

```text
Tiền hàng còn phải thu = 900.000 - 200.000 = 700.000
Phí giao thu từ người nhận                   = 30.000
COD ban đầu                                 = 730.000
```

`730.000` không phải giá trị toàn bộ hàng hóa, cũng không phải số tiền nhân viên chắc chắn đã thu. Đây là chỉ dẫn thu tiền ban đầu khi giao đủ ba kiện theo phương án đã đăng ký.

### Diễn biến được cung cấp

| Mốc | Dữ kiện của tình huống |
|---|---|
| 09:00 | Nhân viên `NV-17` nhận ba kiện từ kho; bảng kê xuất giao và nhật ký quét xác nhận đủ `K-01`, `K-02`, `K-03`; thiết bị có COD `v1 = 730.000` |
| 10:00 | Bắt đầu lần giao `LG-01` của `VD-4826` |
| 10:04 | Người nhận đồng ý nhận `K-01`, `K-03`, từ chối `K-02` do tình trạng bên ngoài kiện; nhân viên ghi nhận lý do và bằng chứng phù hợp, chưa kết luận trách nhiệm gây hư hỏng. Yêu cầu `YC-4826-01` đã được gửi và máy chủ xác nhận tiếp nhận |
| 10:05 | Mất kết nối. Thiết bị giữ bản yêu cầu `YC-4826-01` đề xuất giao hai kiện và giảm COD xuống `506.000`, chưa có phê duyệt trên thiết bị |
| 10:07 | Người có quyền của chủ hàng phê duyệt đúng phương án đó trên cổng chủ hàng, mã `PD-4826-01`; máy chủ tạo COD `v2 = 506.000`, hiệu lực đến 10:30 nếu chưa được sử dụng hoặc thay thế |
| 10:08 | Người nhận đưa thêm ảnh chụp nói rằng chủ hàng đồng ý chỉ thu `450.000`; không có phê duyệt tương ứng trong hệ thống |
| 10:11 | Thiết bị có mạng, nhận `PD-4826-01`; truy vấn xác nhận `v2` còn hiệu lực, chưa bị thay thế và gắn đúng `LG-01` |
| 10:12 | Người nhận trả đủ `506.000` tiền mặt và nhận `K-01`, `K-03`. Nhân viên tạo hồ sơ giao một phần và bản ghi thu tiền liên kết với nhau. `K-02` vẫn do `NV-17` giữ để đưa về điểm hoàn |
| Sau 10:12 | Mạng gián đoạn khi gửi chứng từ. Bản ghi thu tiền đến máy chủ lúc 10:14, hồ sơ giao một phần và bằng chứng đến lúc 10:15 |
| 10:16 | Hệ thống nhận lại cùng bản ghi thu tiền và thêm một lượt quét `K-01` bị lặp |
| 10:17 | Một lệnh cũ dùng COD `v1 = 730.000` từ hàng đợi gửi đến máy chủ |
| 10:45 | Kho quét nhận `K-02` từ `NV-17`, có biên nhận bàn giao; chưa có bằng chứng chủ hàng nhận lại kiện |
| 16:30 | Bảng kê nộp COD của bài này chỉ gồm khoản thu `506.000` trên. Kho kiểm đếm thực nhận `500.000`, chênh thiếu `6.000` chưa rõ nguyên nhân |

Không được bổ sung giả định rằng khách đã nhận `K-02`, chủ hàng đã giảm xuống `450.000`, nhân viên đã nộp đủ tiền hoặc kho đã hoàn tất trả hàng cho chủ hàng. Đây đều là những kết luận chưa có bằng chứng.

## Luồng quyết định tại điểm giao và đối soát

```mermaid
flowchart TD
    A["Nhân viên giữ ba kiện; COD v1"] --> B["Ghi đề nghị nhận K-01, K-03; từ chối K-02"]
    B --> C{"Phê duyệt đúng quyền, còn hạn và đúng phiên bản?"}
    C -- "Chưa xác minh" --> D["Giữ kiện; chờ xác minh; chưa thu theo mức mới"]
    D --> C
    C -- "Có" --> E["Thu 506.000; giao hai kiện; lập bằng chứng"]
    E --> F["Gửi bản ghi thu và hồ sơ cùng LG-01"]
    F --> G{"Đủ chứng từ và khớp liên kết?"}
    G -- "Chưa" --> H["Giữ sự kiện thực tế; chờ đối chiếu; không thu lại"]
    H --> G
    G -- "Có" --> I["Chấp nhận giao một phần; một khoản thu 506.000"]
    I --> J["Kho nhận K-02 bằng biên nhận; chưa kết thúc hoàn"]
    I --> K["Kho nhận 500.000; mở chênh lệch thiếu 6.000"]
```

Luồng hàng và luồng tiền rẽ riêng sau khi giao; hai bàn giao tại kho không thay bằng chứng cho nhau. Nhánh chờ đối chiếu không phủ nhận việc thu tiền đã thực sự xảy ra.

## Sản phẩm mẫu: phương án giao một phần có kiểm soát

Kịch bản đầu-cuối sử dụng nguyên hồ sơ `DH-4826`, `VD-4826` và `LG-01` ở trên: từ đề nghị nhận hai kiện đến giao có bằng chứng, nhập kiện hoàn và kiểm đếm tiền cuối ngày. Sản phẩm hoàn chỉnh gồm bốn phần yêu cầu dưới đây; có thể tự lập trước rồi mở phần đáp án mẫu để đối chiếu. Không cần thiết kế kiến trúc phần mềm.

### Yêu cầu mẫu 1: Chốt phương án vận hành

1. Tại 10:05, nhân viên được và chưa được làm gì?
2. Ảnh chụp yêu cầu thu `450.000` có làm thay đổi chỉ dẫn thu hộ không? Ai phải xác minh hoặc phê duyệt nếu người nhận vẫn yêu cầu mức đó?
3. Tại 10:11, phải kiểm tra những điều kiện nào trước khi nhân viên thu `506.000` và giao hai kiện?
4. Nếu khách chỉ muốn lấy một trong hai bộ hộp ở `K-01`, nhánh xử lý nào thay đổi?

### Yêu cầu mẫu 2: Lập bảng tiền

Tính và giải thích riêng:

- Tiền hàng sau giảm của phần giao, tiền trả trước áp dụng cho phần giao và tiền hàng còn phải thu.
- COD mới, phần COD được loại khỏi chỉ dẫn thu, phần tiền trả trước chờ chủ hàng xử lý.
- Khoản thiếu khi nộp COD. Khoản này có được dùng làm lý do giảm COD của khách không?

Kiểm tra tổng bằng ít nhất hai phương trình. Đừng dùng công thức `730.000 × 2/3` chỉ vì giao hai trong ba kiện.

### Yêu cầu mẫu 3: Trạng thái và bằng chứng

Lập ảnh chụp nghiệp vụ ở ba thời điểm: sau 10:05, sau khi máy chủ chấp nhận đủ hồ sơ lúc 10:15 và sau 16:30. Với mỗi thời điểm, ghi:

- Kết quả của lần giao và vận đơn.
- Trạng thái, người đang giữ từng kiện.
- Chỉ dẫn COD, số thực thu, số đã nộp, số còn phải làm rõ.
- Bằng chứng nào đã có và bằng chứng nào còn thiếu.

### Yêu cầu mẫu 4: Quy tắc và nghiệm thu

Viết tiêu chí nghiệm thu cho ít nhất các trường hợp: không có quyền giảm COD, phê duyệt hết hạn, quét trùng, sự kiện thu tiền đến trước bằng chứng giao hàng, lệnh COD cũ đến muộn, mất kết nối trước phê duyệt, mất kết nối sau khi thu và chênh thiếu khi nộp tiền.

Một kết quả đạt phải để người vận hành nhìn vào và biết có tiếp tục giao được không; người đối soát phải truy ra được vì sao thu `506.000` thay vì `730.000`, mà không phải suy từ một dòng ghi chú “khách nhận thiếu”.

<details>
<summary>Xem sản phẩm đầu ra hoàn chỉnh: đáp án yêu cầu mẫu 1–4</summary>

### Đáp án yêu cầu mẫu 1: Quyết định tại điểm giao

**Tại 10:05:** yêu cầu `YC-4826-01` mới là đề xuất. Nhân viên giữ đủ ba kiện, ghi nhận lựa chọn nhận/từ chối và chờ kết nối để kiểm tra phê duyệt. Không thu `506.000` rồi hy vọng chủ hàng đồng ý sau; không thu `730.000` và hứa tự trả lại chênh lệch. Nếu không thể chờ theo thời gian xử lý được quy định, ghi kết quả chưa hoàn tất của lần giao và thực hiện quy trình tiếp theo đã được phép, không tự đánh dấu đã giao hai kiện.

**Ảnh chụp tại 10:08:** không thay thế `PD-4826-01`. Nhân viên hướng dẫn yêu cầu được cập nhật qua kênh chủ hàng đã xác thực. Nếu chủ hàng muốn giảm thêm, cần một phê duyệt mới có nội dung tiền, phạm vi, phiên bản và thời hạn rõ ràng. Trong dữ kiện hiện tại, `450.000` chưa phải mức được phép thu. Không diễn giải ảnh chụp thành chứng từ hợp lệ và không sửa thời điểm phê duyệt.

**Tại 10:11:** đối chiếu đúng vận đơn, đúng lần giao, đúng chủ hàng có quyền; `K-01`, `K-03` vẫn còn trong quyền giữ của nhân viên và chưa được giao ở một lần khác; `K-02` không nằm trong phần được giao. Kiểm tra phiên bản `v2`, số tiền `506.000`, hiệu lực, phí và không có lệnh thay thế. Người nhận phải đồng ý đúng phương án này. Nếu họ chỉ chấp nhận trả `450.000`, chưa đủ điều kiện hoàn tất theo `v2`.

**Nếu muốn tách một sản phẩm trong `K-01`:** quy định của bài chỉ cho giao theo nguyên kiện nên phương án đó không hợp lệ. Không tự mở kiện, chia lại tiền hoặc tạo bằng chứng đã giao nguyên `K-01`. Nếu doanh nghiệp muốn hỗ trợ tách sản phẩm, cần một quy trình riêng xác định lại mã đơn vị giao, kiểm đếm, đóng gói, tiền và trách nhiệm trước khi áp dụng; không coi đó là thao tác nhỏ trong lần giao hiện tại.

### Đáp án yêu cầu mẫu 2: Bảng tiền được phê duyệt

| Khoản | Phần nhận `K-01` + `K-03` | Phần không nhận `K-02` | Tổng đối chiếu |
|---|---:|---:|---:|
| Tiền hàng trước giảm | 680.000 | 320.000 | 1.000.000 |
| Ưu đãi đã phân bổ | 68.000 | 32.000 | 100.000 |
| Tiền hàng sau giảm | 612.000 | 288.000 | 900.000 |
| Tiền trả trước đã phân bổ | 136.000 | 64.000 | 200.000 |
| Tiền hàng còn phải thu | 476.000 | 224.000 | 700.000 |

Phần được giao:

```text
Tiền hàng sau giảm = 432.000 + 180.000 = 612.000
Trả trước áp dụng = 96.000 + 40.000    = 136.000
Còn thu tiền hàng = 612.000 - 136.000  = 476.000
COD v2            = 476.000 + 30.000  = 506.000
```

Phần `K-02` không giao làm giảm chỉ dẫn thu của đơn vị vận chuyển `224.000`, không phải `320.000` hoặc `288.000`. Số `64.000` đã trả trước gắn với `K-02` vẫn thuộc việc xử lý của chủ hàng; nó không phải tiền nhân viên vừa thu và cũng không phải khoản được phép lấy từ túi tiền COD để hoàn cho khách.

Các phương trình kiểm tra:

```text
COD ban đầu = COD mới + phần không còn thu trong phương án này
730.000     = 506.000 + 224.000

Tiền hàng sau giảm = phần được giao + phần không được giao
900.000             = 612.000 + 288.000

Trả trước của đơn = trả trước áp dụng phần giao + trả trước phần không giao
200.000           = 136.000 + 64.000
```

Phương trình thứ nhất đúng vì phí giao `30.000` được giữ nguyên theo quy định của bài. Nếu chính sách phí khác, phải tính lại từ điều kiện đó, không bê nguyên phương trình chênh lệch tiền hàng sang mọi hợp đồng.

Khoản giảm `224.000` phản ánh **thay đổi phạm vi hàng được giao**. Nó không phải một ưu đãi thương mại mới. Nếu muốn thu `450.000`, còn có khoản giảm thêm `56.000` so với `v2`; cần căn cứ và người chịu khoản giảm đó. Không được phân loại ngầm `56.000` là “hàng hoàn” vì `K-02` đã được tính trong khoản giảm `224.000`.

#### Đối chiếu tiền nộp cuối ngày

```text
Khách đã trả, được chứng từ thu xác nhận       = 506.000
Kho thực nhận theo biên bản kiểm đếm          = 500.000
Chênh thiếu cần xác minh                      =   6.000

506.000 = 500.000 đã nộp + 6.000 đang chờ xử lý
```

Khoản thiếu `6.000` nằm giữa người giữ tiền và điểm nhận tiền, chưa phải bằng chứng khách trả thiếu. Nó không làm đổi COD đã phê duyệt hoặc số tiền đã thu có chứng từ. Bảng kê phải giữ số phải nộp, số thực nhận và chênh lệch riêng; mở vụ việc đối soát có người phụ trách, hạn xử lý và bằng chứng kiểm đếm. Khi chưa xác minh xong, không tự kết luận lỗi của cá nhân, không tự thu bù từ khách và không ghi “đã đối soát đủ”.

### Đáp án yêu cầu mẫu 3: Trạng thái, người giữ và bằng chứng

Tên trạng thái sau là nhãn đề xuất cho bài tập. Điểm quan trọng không phải tên kỹ thuật, mà là điều kiện vào trạng thái và việc có thể làm tiếp theo.

#### Ba ảnh chụp nghiệp vụ

| Đối tượng | Sau 10:05 | Sau 10:15 | Sau 16:30 |
|---|---|---|---|
| `LG-01` | Chưa hoàn tất; chờ xác minh phương án giảm COD | Hoàn tất giao một phần: nhận `K-01`, `K-03`; từ chối `K-02` | Giữ nguyên kết quả, không viết lại theo số tiền nộp kho |
| `VD-4826` | Đang giao; có yêu cầu thay đổi chờ xử lý | Đã giao một phần; còn luồng hoàn của `K-02` | Vẫn chưa được coi là kết thúc toàn bộ luồng hàng nếu chưa có xác nhận trả chủ hàng |
| `K-01`, `K-03` | `NV-17` đang giữ; chưa giao | Đã giao người nhận, có bằng chứng gắn `LG-01` | Giữ nguyên |
| `K-02` | `NV-17` đang giữ, người nhận đề nghị từ chối | Từ chối nhận; chờ bàn giao về điểm hoàn, `NV-17` vẫn giữ | Kho giữ từ 10:45 theo biên nhận; chưa được gắn “chủ hàng đã nhận lại” |
| COD hiện hành | Thiết bị còn `v1`; yêu cầu `506.000` chưa được phép thực thi | `v2 = 506.000`, đã sử dụng cho lần giao | Giữ lịch sử `v1`, `v2`; không đổi thành `500.000` |
| Thu từ khách | Chưa thu | Đã thu `506.000` | Đã thu `506.000` |
| Nộp về kho | Chưa nộp | Chưa nộp | Thực nhận `500.000`; thiếu `6.000` đang xác minh |

Khoản tiền đang được nhân viên giữ sau 10:15 không nên hiển thị là đã về tài khoản chủ hàng. Bài tập chưa cung cấp việc chuyển trả tiền cho chủ hàng, phí khấu trừ hoặc kỳ thanh toán nên không suy thêm trạng thái “đã thanh toán cho chủ hàng”.

#### Các chuyển trạng thái quan trọng

```text
Phương án COD:
Đang áp dụng v1
  → Có yêu cầu thay đổi, chưa được thực thi
  → Phê duyệt v2 còn hiệu lực, thiết bị đã xác minh
  → v2 được sử dụng cùng hồ sơ giao một phần và thu tiền

Kiện K-02:
Nhân viên đang giữ để giao
  → Người nhận từ chối; nhân viên giữ để chuyển hoàn
  → Kho nhận bàn giao
  → Chờ chặng hoàn tiếp theo
  → Chủ hàng nhận lại [chỉ khi có bằng chứng tương ứng]

Tiền COD:
Chưa thu
  → Có bản ghi tiền thực nhận
  → Chứng từ hợp lệ sau kiểm tra đầy đủ liên kết
  → Nộp kho có chênh lệch
  → Đóng chênh lệch [chỉ sau xử lý có căn cứ]
```

Không ràng buộc “giao một phần = thu một phần”. Trong bài này, khách chỉ nhận một phần hàng nhưng trả **đủ COD được duyệt cho phần đó**. Nếu khách trả `500.000` thay vì `506.000` tại cửa nhà, đó là ca khác: chưa đáp ứng điều kiện thu đủ, phải theo nhánh xử lý thiếu tiền tại điểm giao, không được nhập đủ rồi chờ bù vào cuối ngày.

#### Bộ chứng từ tối thiểu để giải thích được kết quả

##### Yêu cầu và phê duyệt giảm COD

| Nhóm dữ liệu | Nội dung cần giữ | Câu hỏi được trả lời |
|---|---|---|
| Định danh | `YC-4826-01`, `PD-4826-01`, `VD-4826`, `LG-01` | Phê duyệt này thuộc lần giao nào? |
| Người thao tác | Người lập yêu cầu, chủ hàng, người có quyền phê duyệt, thời điểm xác thực | Ai được phép quyết định? |
| Phạm vi hàng | Nhận `K-01`, `K-03`; không nhận `K-02`; số lượng theo nguyên kiện | Cho phép giao phần nào? |
| Tiền | `v1 = 730.000`, `v2 = 506.000`, chênh `224.000`; phí giữ `30.000` | Vì sao số thu thay đổi? |
| Căn cứ tính | Phiên bản phân bổ tiền hàng, ưu đãi, trả trước và quy định phí được dùng | Có tính lại được không? |
| Hiệu lực | Hạn 10:30, phiên bản bị thay thế, tình trạng đã sử dụng/thu hồi | Còn được dùng khi thực hiện không? |
| Lý do và liên kết | Khách từ chối `K-02` vì tình trạng bên ngoài kiện; liên kết bằng chứng | Giảm do hàng không giao hay do ưu đãi mới? |

Không chỉ lưu “người gửi đã đồng ý”. Cần truy được người có quyền, nội dung cụ thể và phiên bản được áp dụng. Không dùng lại phê duyệt của `LG-01` cho một lần giao khác hoặc một tập kiện khác.

##### Nhật ký quét và bằng chứng giao một phần

Nhật ký quét phải cho biết mã sự kiện, mã kiện, vận đơn, lần giao nếu có, loại thao tác, người thực hiện, thời điểm xảy ra trên thiết bị, thời điểm máy chủ nhận và kết quả xử lý. Hai mốc thời gian giúp phân biệt việc xảy ra muộn với việc chỉ được gửi lên muộn.

Hồ sơ giao một phần cần thể hiện rõ:

- Danh sách kiện thực giao `K-01`, `K-03` và kiện từ chối `K-02`, không chỉ một cờ “partial”.
- Sự đồng ý nhận đúng phần hàng và số tiền thực trả `506.000` bằng loại bằng chứng doanh nghiệp chấp nhận, ví dụ ký nhận hoặc xác thực mã nhận hàng theo quy trình đã quy định.
- Liên kết `PD-4826-01`, phiên bản COD `v2`, bản ghi thu tiền và biên nhận tương ứng.
- Lý do không giao `K-02`, bằng chứng tình trạng bên ngoài khi cần, người đang giữ kiện và nhiệm vụ chuyển hoàn.
- Thời điểm thực tế của lần giao và thời điểm đồng bộ. Không đổi giờ thực tế thành giờ máy chủ nhận để che việc gửi chậm.

Quét mã không tự chứng minh người nhận đã nhận hàng. Ảnh kiện cũng không tự chứng minh khách đã trả tiền. Các chứng cứ phải đúng vai trò; chỉ thu thập phần cần thiết cho giao nhận và đối soát theo quy định bảo vệ dữ liệu của đơn vị.

##### Bảng kê COD và biên bản chênh lệch

Bảng kê của ca này có một dòng nghĩa vụ nộp từ bản ghi thu `506.000`, không phải hai dòng vì sự kiện gửi lặp. Dòng đó phải truy ngược về `LG-01` và hồ sơ giao một phần. Biên nhận kho lưu `500.000` thực nhận, mã bảng kê, người giao, người nhận, kết quả đếm và tham chiếu vụ việc thiếu `6.000`.

Kho nhận `K-02` và kho nhận tiền là hai bàn giao riêng. Quét nhập kiện hoàn không chứng minh đã nhận tiền COD; ký bảng kê tiền cũng không chứng minh đã nhận đủ kiện hoàn. Cả hai có thể diễn ra cùng địa điểm nhưng không được dùng thay chứng cứ cho nhau.

#### Xử lý dữ liệu lặp, đến muộn và mất kết nối

##### Tiền đến trước bằng chứng giao hàng

Lúc 10:14, máy chủ nhận bản ghi thực thu nhưng chưa đủ hồ sơ giao. Không được xóa bản ghi tiền hoặc kết luận “không thu” chỉ vì chưa thấy kết quả giao. Có thể lưu nó ở trạng thái **đã tiếp nhận, chờ đối chiếu chứng từ**; số tiền không được cộng lại nhiều lần và chưa dùng để đóng hồ sơ giao hoặc hoàn tất quyết toán.

Lúc 10:15, khi nhận hồ sơ còn lại, hệ thống đối chiếu cùng vận đơn, lần giao, phiên bản COD, số tiền và tập kiện. Nếu khớp, chấp nhận hồ sơ hợp lệ và phát hành/xác nhận biên nhận cuối cùng theo quy trình. Nếu không khớp, giữ cả dữ liệu gốc, gắn ngoại lệ và chuyển người xử lý; không sửa số tiền cho khớp một cách tự động.

Trong khoảng chưa đồng bộ xong, thiết bị cần cho nhân viên thấy hồ sơ chờ xác nhận để tránh thu lại. Người nhận cần có chứng từ ghi đúng giao dịch thực tế theo quy trình đã cho phép; nếu dùng biên nhận tạm thì phải thể hiện rõ trạng thái tạm và giữ cùng mã tham chiếu khi xác nhận cuối, không tạo cảm giác có hai lần thu.

##### Gửi lặp không phải lần thu mới

- Cùng mã bản ghi thu, cùng nội dung: phản hồi kết quả đã xử lý; tổng tiền vẫn `506.000`.
- Cùng mã bản ghi thu nhưng nội dung khác: ghi nhận xung đột, không ghi đè bản trước; cần kiểm tra sửa sai có ủy quyền.
- Mã sự kiện mới nhưng trùng giao dịch nghiệp vụ: kiểm tra liên kết bản ghi thu của `LG-01`, loại giao dịch và tham chiếu biên nhận; không chỉ dựa vào mã truyền tin để cho cộng tiền.
- Lượt quét `K-01` lặp: giữ dấu vết nếu cần điều tra nhưng không tạo giao kiện lần hai, không tăng số kiện đã giao và không tăng COD.

Không chặn mọi lượt quét tiếp theo chỉ vì cùng mã kiện. Quét xuất giao, giao người nhận và nhập hoàn có ý nghĩa khác nhau. Phải xét loại sự kiện, chặng, người đang giữ và lần giao để phân biệt lặp với một bàn giao hợp lệ.

##### Lệnh cũ và hai người cùng cập nhật

Lệnh dùng `v1` đến lúc 10:17 không được kéo COD trở về `730.000` hoặc yêu cầu nhân viên thu thêm. Khi hồ sơ đã dùng `v2`, lệnh không khớp phiên bản phải bị từ chối áp dụng và được ghi nhận để kiểm tra, không xóa lịch sử `v1`.

Tương tự, nếu chủ hàng gửi một thay đổi khác trong khi nhân viên đang xác nhận giao, hệ thống phải kiểm tra phiên bản tại thời điểm chấp nhận giao dịch, không chỉ dựa vào màn hình mở trước đó. Nếu có xung đột, dừng xác nhận và tải lại phương án; nếu tiền đã thực nhận, lưu sự thật đó và mở xử lý ngoại lệ thay vì ghi đè hoặc tạo một lần thu mới.

##### Hai thời điểm mất kết nối có cách xử lý khác nhau

| Mất kết nối khi nào? | Điều phải bảo vệ | Hướng xử lý trong bài |
|---|---|---|
| Trước khi xác minh được phê duyệt | Không giao hàng/thu tiền theo yêu cầu chưa có quyền | Lưu đề xuất và chứng cứ hợp lệ, giữ kiện, chờ mạng hoặc xử lý chưa hoàn tất theo quy trình |
| Sau khi đã xác minh và thực hiện thu, giao hợp lệ | Không mất chứng từ, không thu lần hai, không làm sai thời điểm | Giữ hồ sơ cục bộ cùng mã tham chiếu, đánh dấu chờ đồng bộ; gửi lại có kiểm soát và đối chiếu khi có mạng |

Nếu doanh nghiệp muốn cho phép hoàn tất giao giảm COD hoàn toàn ngoại tuyến, đó là một thay đổi chính sách rủi ro cần được phê duyệt riêng: phải làm rõ hiệu lực của quyền đã lưu, khả năng bị thu hồi và xử lý xung đột. Không suy ra quyền đó chỉ vì ứng dụng có nút lưu ngoại tuyến. Quy định hiện tại của bài không cho dùng phê duyệt chưa được xác minh để thu mức mới.

### Đáp án yêu cầu mẫu 4: Bộ tiêu chí nghiệm thu

Các tiêu chí sau diễn đạt kết quả vận hành cần quan sát được, không chỉ kiểm tra giao diện có lưu thành công.

| Mã | Điều kiện và thao tác | Kết quả phải quan sát được |
|---|---|---|
| `NT-01` | Nhân viên đề xuất `506.000` nhưng chưa có phê duyệt hợp lệ | Yêu cầu được lưu ở trạng thái chờ; không hoàn tất giao hai kiện, không coi mức đề xuất là COD đã được phép thu |
| `NT-02` | Người dùng không có quyền chủ hàng tìm cách phê duyệt | Không đổi COD; có dấu vết từ chối theo quyền; không lấy thao tác của nhân viên giao làm phê duyệt thay |
| `NT-03` | Có `PD-4826-01` còn hiệu lực, đúng `LG-01` và đúng hai kiện | Màn hình và chứng từ thể hiện `506.000`; khi nhận đủ tiền và bằng chứng, hoàn tất giao một phần, không giao `K-02` |
| `NT-04` | Chỉ có ảnh chụp mức `450.000` | Không thay `v2`; chuyển yêu cầu qua kênh xác thực. Nếu khách không đồng ý `506.000`, không ép hoàn tất theo số khác |
| `NT-05` | Đến sau 10:30 mới bắt đầu xác nhận sử dụng phê duyệt chưa dùng | Không dùng phê duyệt hết hạn; cần xác minh/phê duyệt mới, không sửa lùi thời gian |
| `NT-06` | Sử dụng đúng hạn lúc 10:12, hồ sơ gửi lên chậm | Không kết luận hết hạn chỉ từ giờ máy chủ nhận; kiểm tra dấu vết và điều kiện sử dụng thực tế. Nếu không đủ căn cứ xác minh, chuyển ngoại lệ |
| `NT-07` | Phê duyệt cho `K-01`, `K-03` nhưng hồ sơ giao chứa `K-02` | Không chấp nhận hồ sơ như giao hợp lệ; nêu rõ lệch tập kiện, giữ dữ liệu gốc để xử lý |
| `NT-08` | Một mã kiện được quét giao lặp trong `LG-01` | Chỉ một kết quả giao hợp lệ cho kiện đó; không tăng số tiền hoặc số kiện giao |
| `NT-09` | Bản ghi thu tiền `506.000` gửi lại nhiều lần | Chỉ một giao dịch thu; bảng kê chỉ có một nghĩa vụ nộp tương ứng; thiết bị nhận lại cùng kết quả xử lý |
| `NT-10` | Bản ghi thu đến trước hồ sơ giao | Lưu tiền thực nhận ở trạng thái chờ đối chiếu; chưa đóng hồ sơ. Khi chứng từ khớp đến đủ, hoàn tất đúng một lần |
| `NT-11` | Bản ghi cùng mã nhưng số tiền khác | Không ghi đè âm thầm; báo xung đột và cần xử lý có căn cứ |
| `NT-12` | Lệnh `v1 = 730.000` đến sau khi đã sử dụng `v2` | Không hồi quy COD hoặc trạng thái giao; lưu dấu vết lệnh cũ bị từ chối áp dụng |
| `NT-13` | Mất mạng tại 10:05 | Không hoàn tất theo đề xuất; nhân viên thấy lý do đang chờ và việc phải làm tiếp |
| `NT-14` | Mất mạng sau khi đã nhận tiền và giao hàng lúc 10:12 | Hồ sơ không mất khi mở lại ứng dụng; thấy trạng thái chờ gửi; đồng bộ lại không tạo lần thu/giao thứ hai |
| `NT-15` | Kho nhận `K-02` lúc 10:45 | Chuyển người giữ từ nhân viên sang kho theo biên nhận; không tự ghi chủ hàng đã nhận lại hoặc hoàn tiền trả trước |
| `NT-16` | Bảng kê phải nộp `506.000`, kiểm đếm `500.000` | Hiển thị thiếu `6.000`, mở vụ việc đối soát; không sửa COD về `500.000`, không ghi đã nộp đủ hoặc đã trả tiền chủ hàng |

Một kiểm tra bổ sung quan trọng: nhập đúng số `506.000` nhưng chọn sai lần giao vẫn phải bị chặn. Tiền khớp số học chưa đủ để chứng minh đúng giao dịch.

### Vì sao chọn cách thiết kế này?

1. **Tính tiền theo phạm vi hàng:** phân bổ sẵn ưu đãi và trả trước giúp tái lập được mức `506.000`, thay vì suy tỷ lệ theo số kiện. Nhánh từ chối `K-02` không bị nhầm với ưu đãi thương mại mới hoặc hoàn tiền trả trước.
2. **Tách sự thật hàng và tiền:** kiện có người giữ riêng, tiền có số thực thu và thực nộp riêng; vì vậy nhận `K-02` tại kho không đóng nhầm chênh lệch thiếu `6.000` hoặc khẳng định chủ hàng đã nhận lại hàng.
3. **Dùng phê duyệt có phiên bản và phạm vi:** quyền của chủ hàng gắn với đúng lần giao, tập kiện và thời hạn; ảnh chụp `450.000` hoặc lệnh `v1` đến muộn không thể thay thế chỉ dẫn đã dùng hợp lệ.
4. **Giữ dấu vết nhưng chỉ ghi nhận tác động một lần:** bản ghi thu đến trước, gửi lại hoặc quét trùng vẫn truy được; điều kiện đủ chứng từ được kiểm tra riêng với việc tiếp nhận dữ liệu, tránh xóa sự thật hoặc nhân đôi tiền.

Các nhánh ngoại lệ đã có đầu ra cụ thể trong `NT-04` đến `NT-16`: chưa được phép thì dừng thực hiện; đã thu thực tế thì giữ chứng từ và xử lý ngoại lệ có trách nhiệm, không chỉnh ngầm cho khớp.

</details>

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Dùng một trạng thái “thành công” cho cả hàng và tiền | Gộp kết quả giao với quyết toán làm kho bỏ sót kiện cần hoàn, còn đối soát tưởng tiền đã nộp | Sai: “VD hoàn tất”. Đúng: giao một phần; từng kiện có người giữ; tiền đã thu nhưng chưa nộp hoặc đang chênh lệch |
| Giảm theo số kiện: lấy `730.000 × 2/3` | Coi các kiện có giá trị bằng nhau và phí thay đổi theo tỷ lệ, nên thu sai | Cộng đúng tiền hàng sau giảm và trừ trả trước của `K-01`, `K-03`, sau đó cộng phí `30.000`: thu `506.000` |
| Cho rằng người nhận hoặc nhân viên có quyền đổi COD | Nhầm người đề nghị với người có quyền phê duyệt; thu thiếu so với chỉ dẫn hợp lệ | Giữ đề nghị riêng, xác minh người có quyền của chủ hàng, phạm vi, phiên bản và hiệu lực trước khi thu mức mới |
| Ghi đè COD để báo cáo khớp: `730.000 → 506.000 → 500.000` | Không tách chỉ dẫn, thực thu và thực nộp; mất căn cứ giảm và che thiếu tiền | Giữ `v1`, `v2`; thực thu `506.000`, kho nhận `500.000`, mở chênh lệch `6.000` riêng |
| Tạo yêu cầu hoàn rồi coi chủ hàng đã nhận lại | Nhầm ý định xử lý với bàn giao vật lý; mất dấu người đang chịu trách nhiệm giữ kiện | Giữ `K-02` thuộc nhân viên đến biên nhận kho, thuộc kho sau 10:45; chỉ ghi chủ hàng nhận lại khi có bàn giao tương ứng |
| Chỉ nghiệm thu khi mạng ổn định | Bỏ qua gửi lặp, sai thứ tự và lệnh cũ; một lần thu có thể thành hai dòng bảng kê hoặc trạng thái bị lùi | Gửi lại cùng bản ghi, thử sự kiện khác mã nhưng cùng nghiệp vụ, đảo thứ tự chứng từ và gửi `v1` muộn; kiểm tra tổng tiền và trạng thái cuối không sai |

## Bài thực hành

Bốn bài sau là **bốn tình huống giả lập độc lập**, không cộng vào hồ sơ `VD-4826` và không cộng dồn với nhau. Mỗi bài chỉ cho giao theo nguyên kiện, theo quyền chủ hàng hợp lệ; số tiền đều là đồng Việt Nam, không có làm tròn. Mọi thay đổi ngoài dữ kiện phải để ở trạng thái đề nghị, không tự coi là phê duyệt.

### Bài 1. Tính đúng số COD của phần giao

`VD-TH01` gồm kiện `A` và `B`. Tiền hàng sau ưu đãi của `A` là `240.000`, của `B` là `160.000`; trả trước đã phân bổ tương ứng `60.000` và `40.000`. Phí thu người nhận là `20.000` nếu có ít nhất một kiện được giao. Khách nhận `A`, từ chối `B`; chủ hàng đã phê duyệt phương án này, không có ưu đãi mới.

**Đầu ra:** lập bảng tiền hai phần; tính COD ban đầu, COD mới, khoản giảm chỉ dẫn thu và trả trước chờ chủ hàng xử lý. Viết hai phương trình đối chiếu và giải thích vì sao không giảm một nửa COD.

### Bài 2. Quyết định có được thực thi phê duyệt không

Phê duyệt `PD-TH02` cho `VD-TH02`, lần giao `LG-02`, chỉ giao `P1`, giữ lại `P2`, COD `270.000`, có hiệu lực từ 14:00 đến trước 14:20, chỉ được dùng một lần khi chưa bị thay thế. Đánh giá **ba nhánh độc lập**, đều bắt đầu từ chưa giao và chưa thu:

- Nhánh A, 14:06: thiết bị mất mạng, chưa nhận/xác minh phê duyệt.
- Nhánh B, 14:10: thiết bị xác minh phê duyệt còn hiệu lực, chưa dùng, chưa bị thay thế, đúng người có quyền và đúng phạm vi; khách chỉ đồng ý trả `240.000` theo ảnh chụp không được xác thực.
- Nhánh C, 14:21: phê duyệt chưa được dùng, thiết bị mới đề nghị xác nhận theo `270.000`.

**Đầu ra:** bảng cho từng nhánh gồm được/chưa được làm, việc tiếp theo và bằng chứng cần giữ; viết một tiêu chí Given–When–Then cho mỗi nhánh. Không giả định nhân viên đã thu ở một nhánh rồi mang kết quả sang nhánh khác.

### Bài 3. Dựng bảng kê khi sự kiện lặp và sai thứ tự

`VD-TH03`, `LG-03` được phê duyệt `v3 = 420.000` để giao `M1`, `M2`, giữ `M3`. Lúc 15:10, nhân viên xác minh đúng quyền/hiệu lực, thu đủ `420.000` và giao đúng hai kiện; hồ sơ `HS03` và chứng từ thu `CT03` dùng chung tham chiếu biên nhận `BC03`. Máy chủ lần lượt nhận:

| Giờ nhận | Dữ liệu nhận được |
|---|---|
| 15:11 | `CT03` ghi thực thu `420.000`; chưa nhận `HS03` |
| 15:12 | Gửi lại chính `CT03`, nội dung không đổi |
| 15:13 | Một mã sự kiện truyền tin mới, nhưng vẫn cùng khoản thu, `BC03`, `LG-03` và số tiền |
| 15:14 | `HS03` và bằng chứng đủ, khớp phê duyệt, tập kiện và `CT03` |
| 15:15 | Lệnh cũ dùng `v2 = 600.000` |

**Đầu ra:** ghi cách xử lý từng dòng; số tiền thực thu được ghi nhận và số dòng nghĩa vụ nộp cuối cùng; chỉ rõ trạng thái chờ chứng từ trước 15:14 và trạng thái sau khi đối chiếu đủ. Nêu lý do không thể chỉ chống lặp bằng mã truyền tin.

### Bài 4. Thiết kế kết quả hàng, tiền và nghiệm thu cuối ngày

`VD-TH04`, `LG-04` có tiền hàng còn phải thu sau ưu đãi và trả trước: `T1 = 430.000`, `T2 = 270.000`. Phí giao thu người nhận `100.000` được giữ nguyên nếu giao ít nhất một kiện, COD ban đầu `800.000`. Chủ hàng phê duyệt hợp lệ giao `T1`, không giao `T2`, không có giảm thương mại mới. Khách trả đúng COD mới, có đủ bằng chứng giao `T1`. Kho nhận lại `T2` lúc 17:00 theo biên nhận; chưa có chứng từ chủ hàng nhận lại. Bảng kê chỉ gồm khoản thu của lần giao này; kiểm đếm tiền kho nhận `520.000`.

**Đầu ra:** tính COD mới, mức giảm và thiếu tiền; lập bảng cuối ngày cho lần giao, từng kiện, thực thu/thực nộp/chênh lệch. Lập dòng vụ việc chênh lệch có người tiếp nhận theo vai trò, bằng chứng, hạn xử lý đề xuất và điều kiện đóng; viết ít nhất bốn tiêu chí nghiệm thu, bao gồm không ghi hoàn tất hoàn hàng hoặc thu bù từ khách khi chưa có căn cứ.

<details>
<summary>Đáp án gợi ý bài thực hành 1–4</summary>

### Đáp án bài 1

| Khoản | A được giao | B không giao | Tổng |
|---|---:|---:|---:|
| Tiền sau ưu đãi | 240.000 | 160.000 | 400.000 |
| Trả trước phân bổ | 60.000 | 40.000 | 100.000 |
| Tiền hàng còn thu | 180.000 | 120.000 | 300.000 |

COD ban đầu `300.000 + 20.000 = 320.000`; COD mới `180.000 + 20.000 = 200.000`. Chỉ dẫn thu giảm `120.000`; `40.000` trả trước của B do chủ hàng xử lý riêng, không lấy từ COD trả lại tại cửa nhà. Hai đối chiếu: `320.000 = 200.000 + 120.000` và `100.000 = 60.000 + 40.000`. Không lấy một nửa `320.000` vì giá trị còn thu của hai kiện khác nhau và phí giao vẫn giữ nguyên.

### Đáp án bài 2

| Nhánh | Quyết định và việc tiếp theo | Bằng chứng giữ lại |
|---|---|---|
| A | Chưa thực hiện theo mức mới; giữ P1, P2 và chờ kết nối để xác minh | Yêu cầu, tình trạng chưa xác minh trên thiết bị, giờ mất kết nối |
| B | Không thu 240.000 hoặc đánh dấu đã giao; giải thích mức hợp lệ 270.000, chuyển đề nghị khác qua kênh chủ hàng xác thực; nếu khách không đồng ý thì chưa hoàn tất | PD-TH02, kết quả xác minh, đề nghị 240.000 và phản hồi của khách |
| C | Chặn dùng phê duyệt hết hạn; yêu cầu xác minh/phê duyệt mới, không lùi giờ | Giờ thực tế 14:21, hạn phê duyệt, kết quả từ chối áp dụng |

- **A:** Given chưa xác minh được phê duyệt, When nhân viên xác nhận giao P1/thu mức mới lúc mất mạng, Then không cho hoàn tất và hiển thị chờ xác minh; vì chưa có căn cứ thực thi trên thiết bị.
- **B:** Given COD hợp lệ là 270.000 và khách chỉ chấp nhận 240.000, When nhân viên định xác nhận hoàn tất, Then không xác nhận thu đủ/giao hợp lệ theo phương án này, giữ đề nghị để xin duyệt; vì ảnh không cấp quyền giảm thêm.
- **C:** Given phê duyệt chỉ dùng trước 14:20 và chưa dùng, When xác nhận lúc 14:21, Then từ chối sử dụng và cần phương án mới; vì phê duyệt không còn hiệu lực.

### Đáp án bài 3

1. **15:11:** lưu một sự thật thu `420.000` ở trạng thái chờ đối chiếu; không xóa tiền và chưa đóng hồ sơ giao vì thiếu `HS03`.
2. **15:12:** trả lại kết quả đã tiếp nhận của `CT03`, không thêm giao dịch hoặc cộng tiền.
3. **15:13:** nhận ra cùng nghiệp vụ theo `BC03`, lần giao và khoản thu; giữ dấu vết sự kiện truyền tin nhưng không sinh nghĩa vụ nộp thứ hai.
4. **15:14:** chứng từ đủ và khớp thì chấp nhận hồ sơ giao một phần và khoản thu đúng một lần; tiền vẫn `420.000`.
5. **15:15:** từ chối áp dụng lệnh `v2`, giữ `v3` đã dùng và dấu vết từ chối; không quay về `600.000`.

Kết quả cuối có **một** dòng nghĩa vụ nộp `420.000`; chưa có dữ kiện nộp kho hoặc trả chủ hàng. Mã truyền tin mới không có nghĩa giao dịch mới, nên chỉ kiểm tra mã đó sẽ đếm trùng sự kiện lúc 15:13.

### Đáp án bài 4

COD mới `430.000 + 100.000 = 530.000`; giảm `800.000 - 530.000 = 270.000`; chênh thiếu `530.000 - 520.000 = 10.000`. Hai kiểm tra bảo toàn: `800.000 = 530.000 + 270.000` và `530.000 = 520.000 + 10.000`.

| Đối tượng | Kết quả cuối ngày có căn cứ |
|---|---|
| LG-04 / vận đơn | Giao một phần; còn luồng hoàn T2, không dùng nhãn đóng toàn bộ |
| T1 | Người nhận đã nhận, bằng chứng gắn LG-04 |
| T2 | Kho giữ từ 17:00 theo biên nhận; chưa khẳng định chủ hàng nhận lại |
| COD / thực thu | Chỉ dẫn mới 530.000; thực thu 530.000, không đổi thành số kho nhận |
| Thực nộp / chênh lệch | Kho nhận 520.000; thiếu 10.000 chờ xác minh |

Dòng vụ việc gợi ý: `CL-TH04`, liên kết bảng kê và `LG-04`, phải nộp `530.000`, thực nhận `520.000`, thiếu `10.000`, người tiếp nhận là bộ phận đối soát; đính chứng từ thu, bảng kê và biên bản kiểm đếm có người giao/nhận. Đề xuất phản hồi ban đầu trong một ngày làm việc sau khi lập vụ việc, cần xác nhận theo quy trình nội bộ; chưa gán lỗi cho cá nhân. Chỉ đóng khi có căn cứ xử lý, phê duyệt của vai trò có quyền và chứng từ bù/điều chỉnh tương ứng, không chỉ vì đã giao hàng.

Bốn tiêu chí nghiệm thu tối thiểu:

1. Given đủ phê duyệt đúng phạm vi và bằng chứng, When chấp nhận LG-04, Then ghi giao T1, giữ T2 và thu 530.000; vì đây là phạm vi được duyệt.
2. Given kho ký nhận T2, When cập nhật người giữ, Then chuyển sang kho nhưng không ghi chủ hàng đã nhận; vì thiếu chứng cứ chặng cuối.
3. Given phải nộp 530.000, When kiểm đếm 520.000, Then mở chênh lệch 10.000 và giữ nguyên thực thu; vì chênh lệch nằm ở bàn giao tiền.
4. Given chưa xác minh nguyên nhân chênh lệch, When định đóng vụ việc hoặc yêu cầu khách trả thêm, Then không cho đánh dấu đã đối soát đủ/khách còn nợ; vì khách đã trả đủ có bằng chứng và chưa có căn cứ trách nhiệm khác.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một vận đơn “đã giao một phần” chưa nói được ai đang giữ kiện bị từ chối?
2. Giảm COD do không giao một kiện khác gì với một ưu đãi thương mại mới?
3. Vì sao phải giữ cả thời điểm xảy ra trên thiết bị và thời điểm máy chủ nhận sự kiện?
4. Hai bản tin có mã sự kiện khác nhau có luôn là hai lần thu không? Cần đối chiếu gì?
5. Khi bản ghi thực thu đến trước bằng chứng giao hàng, có nên xóa bản ghi để báo cáo tạm khớp không?
6. Kho đã nhận kiện hoàn và tiền COD thì có đủ căn cứ khẳng định chủ hàng đã nhận lại hàng và tiền chưa?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. **Chưa xác định được người giữ.** Kết quả lần giao chỉ mô tả phần khách nhận; phải theo nhật ký quét và biên nhận bàn giao từng kiện để biết nhân viên, kho hay chủ hàng đang giữ.
2. **Khác căn cứ và trách nhiệm tài chính.** Không giao kiện làm thay đổi phạm vi hàng tính thu theo phân bổ; ưu đãi mới giảm tiền trên phần vẫn giao, cần người chịu khoản giảm và phê duyệt riêng. Gộp hai loại sẽ khó giải thích doanh thu và chênh lệch.
3. **Để phân biệt xảy ra muộn với gửi lên muộn.** Chỉ dùng giờ nhận máy chủ có thể kết luận nhầm một thao tác đúng hạn là hết hạn hoặc xếp sai trình tự; vẫn phải xác minh bằng chứng thời điểm thực tế, không tin mù quáng giờ thiết bị.
4. **Không.** Cần đối chiếu lần giao, tham chiếu biên nhận, loại giao dịch và nội dung bản ghi thu; mã truyền tin có thể mới chỉ do gửi lại cùng khoản tiền. Tiền chỉ phát sinh tác động một lần cho cùng nghiệp vụ.
5. **Không xóa sự thật đã thu.** Tiếp nhận ở trạng thái chờ đối chiếu, tránh cộng lặp và chỉ đóng hồ sơ khi chứng từ đủ khớp; nếu xóa, tiền đang được giữ sẽ mất khỏi trách nhiệm theo dõi.
6. **Chưa đủ.** Kho nhận là một bàn giao trung gian. Phải có bằng chứng trả hàng cho chủ hàng và đối soát/chuyển trả tiền cho chủ hàng tương ứng, không dùng biên nhận kho thay cho hai kết quả cuối đó.

</details>

## Checklist nghiệm thu

- [ ] Mỗi bản ghi chỉ rõ vận đơn, lần giao và danh sách kiện; không dùng mã đơn hàng thay cho tất cả đối tượng.
- [ ] Kiểm chứng hợp đồng/chỉ dẫn cho phép giao một phần theo nguyên kiện trước khi mở nhánh xử lý.
- [ ] Tái tính được tiền hàng, ưu đãi, trả trước và phí cho phần giao; tổng đối chiếu không lệch một đồng trong dữ kiện bài.
- [ ] Phê duyệt có đúng người có quyền, phạm vi kiện, số tiền, phiên bản và thời hạn; ảnh chụp không xác thực không thay thế được.
- [ ] Mất mạng trước xác minh không thể hoàn tất giao theo đề xuất giảm COD.
- [ ] Hồ sơ sau khi đã thu được giữ và gửi lại không mất, không thu lần hai; giờ xảy ra và giờ nhận máy chủ được phân biệt.
- [ ] Quét trùng và bản tin khác mã nhưng cùng khoản thu không tạo thêm kiện giao hoặc dòng nghĩa vụ nộp COD.
- [ ] Sự kiện tiền đến trước bằng chứng giao hàng được giữ chờ đối chiếu, chỉ chuyển hợp lệ sau khi đủ liên kết khớp.
- [ ] Lệnh phiên bản cũ hoặc phê duyệt sai lần giao không làm lùi chỉ dẫn COD/trạng thái đã chấp nhận.
- [ ] Mỗi kiện bị từ chối có người giữ hiện hành và biên nhận chuyển trách nhiệm; kho nhận không đồng nghĩa chủ hàng nhận lại.
- [ ] COD ban đầu, COD được duyệt, thực thu, thực nộp và chênh lệch được giữ riêng, truy về cùng bảng kê.
- [ ] Chênh thiếu có vụ việc, người phụ trách, bằng chứng, hạn xử lý và điều kiện đóng; chưa có căn cứ thì không gán lỗi, sửa tiền hoặc thu bù khách.

## Ghi nhớ

Điểm kết thúc đúng của ca thực hành là: giao `K-01`, `K-03` có bằng chứng; thu hợp lệ `506.000` theo phê duyệt `v2`; `K-02` đã được kho nhận nhưng chưa chứng minh trả xong cho chủ hàng; nộp kho `500.000`, còn thiếu `6.000` đang xử lý. Không kéo tất cả về một nhãn “hoàn tất” chỉ để đóng vận đơn.

## Tài liệu tham khảo

- [UPU — Công ước và các quy định bưu chính](https://www.upu.int/): tra cứu phần **cash-on-delivery items** để nhận diện chỉ dẫn thu hộ và mối liên hệ giữa giao bưu gửi, thu tiền và chuyển trả. Không dùng để suy ra hãng nào cũng cho giao một phần.
- [GS1 — EPCIS và Core Business Vocabulary](https://www.gs1.org/standards/epcis): tra cấu trúc sự kiện truy vết, thời điểm và ngữ cảnh nghiệp vụ khi mô tả quét kiện, vị trí và bàn giao; chuẩn này không tự cấp quyền thay đổi COD.
- [Cơ sở dữ liệu quốc gia về văn bản pháp luật — Luật Bưu chính số 49/2010/QH12](https://vbpl.vn/): tra cứu văn bản theo số hiệu để đối chiếu hợp đồng dịch vụ, quyền và nghĩa vụ giao nhận, chất lượng và xử lý khiếu nại. Khi triển khai cần kiểm tra văn bản áp dụng và hợp đồng cụ thể; các mức tiền, quyền phê duyệt và quy tắc phí trong bài là giả định tình huống, không phải kết luận pháp lý.
