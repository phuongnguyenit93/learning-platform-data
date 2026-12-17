# Theo dõi tiền phải thu, đã thu, phải nộp và đã nộp theo người giữ tiền

> **Trọng tâm bài học:** Tách nghĩa vụ COD của khách, khoản thu thực tế và số dư trách nhiệm của từng người giữ tiền để biết chính xác khoản nào còn phải thu, bàn giao hoặc nộp. **Nguyên tắc cốt lõi:** Chỉ thay đổi số dư bằng sự kiện tiền được xác nhận và truy được nguồn; quét kiện, giao thành công hay lập bảng kê không tự chứng minh tiền đã được thu hoặc đã chuyển trách nhiệm.

## Mục tiêu học tập

- Phân biệt COD dự kiến, nghĩa vụ hiện hành, tiền đã thu ròng và số tiền còn thuộc trách nhiệm từng bên.
- Tính số dư theo người giữ tiền và kiểm chứng tổng toàn phạm vi mà không cộng trùng luân chuyển nội bộ.
- Thiết kế dòng phân bổ và điều kiện xác nhận bảng kê khi bàn giao một phần hoặc có chênh lệch kiểm đếm.
- Xác định quy tắc xử lý quét trùng, gửi lại, cập nhật sai thứ tự và bản ghi ngoại tuyến đến muộn.
- Viết tiêu chí nghiệm thu có thể đối chiếu bằng nhật ký quét mã, bằng chứng giao hàng, biên nhận thu và bảng kê COD.

## Bài toán vận hành: giao xong chưa có nghĩa là tiền đã về

Trong logistics có thu hộ (COD), hàng hóa và tiền đi qua những tuyến trách nhiệm khác nhau. Một lần giao có thể đã hoàn thành, khách đã trả đủ tiền, nhưng nhân viên giao nhận chưa bàn giao tiền cho thủ quỹ. Thủ quỹ có thể đã nhận tiền của nhiều người giao nhận nhưng mới nộp một phần vào tài khoản thu hộ. Ngược lại, thông báo nộp tiền có thể đến hệ thống trước bản ghi thu tiền do thiết bị giao nhận mất kết nối.

Bởi vậy, không thể dùng một cờ “đã thu COD” để kết luận đồng thời rằng khách hết nợ, người giao nhận hết trách nhiệm và doanh nghiệp đã nhận được tiền qua ngân hàng. Bài học này xây dựng cách phân tích bốn câu hỏi riêng:

1. Theo nghĩa vụ giao nhận đã được xác nhận, khách phải trả bao nhiêu?
2. Khách đã thực trả bao nhiêu, cho ai và có bằng chứng gì?
3. Mỗi người đang chịu trách nhiệm về bao nhiêu tiền phải bàn giao hoặc nộp?
4. Khoản nào đã được bên nhận xác nhận, khoản nào còn chờ, thiếu hoặc quá hạn?

Phạm vi là hàng hóa thông thường, thu hộ được ủy quyền và sổ theo dõi minh bạch. “Sổ COD” trong bài là sổ vận hành phục vụ đối soát; không thay thế hệ thống kế toán hoặc tự quy định cách hạch toán tài chính. Các quy tắc như cho phép giao một phần, hạn nộp và hoàn tiền phải do đơn vị vận hành cùng bên ủy quyền thống nhất.

## 1. Xác định đúng đối tượng trước khi cộng tiền

### 1.1. Đơn hàng, kiện hàng, vận đơn và lần giao

| Đối tượng | Ý nghĩa trong đối soát COD | Sai lầm cần tránh |
|---|---|---|
| Đơn hàng | Thỏa thuận hàng hóa và giá trị giữa người bán với người mua; có thể tách thành nhiều đợt gửi | Lấy toàn bộ COD đơn hàng làm số phải thu trên từng vận đơn |
| Kiện hàng | Đơn vị vật lý được đóng gói, quét và bàn giao | Quét ba kiện rồi ghi ba khoản thu dù khách chỉ trả một khoản |
| Vận đơn | Định danh nghiệp vụ vận chuyển, liên kết các kiện, các lần giao và chỉ dẫn thu hộ | Gắn tiền vào vận đơn mà không biết lần giao nào phát sinh khoản thu |
| Lần giao | Một lượt thực hiện giao nhận cụ thể; có kết quả và bằng chứng riêng | Lấy sự kiện giao lại làm một khoản thu mới dù chỉ đồng bộ lại lần giao trước |
| Giao dịch thu tiền | Một lần nhận tiền thực tế từ khách, có số tiền, phương thức, người nhận và bằng chứng | Đồng nhất với thao tác quét mã hoặc trạng thái “giao thành công” |
| Lần bàn giao/nộp tiền | Một lần chuyển trách nhiệm tiền giữa các bên, có phân bổ về nguồn tiền | Coi phiếu đề nghị nộp là tiền đã được bên nhận chấp nhận |

Ví dụ: đơn `DH-01` có hai kiện trên vận đơn `VD-01`. Khách chỉ nhận một phần trong lần giao `LG-01`. Nếu quy trình cho phép và số COD được phê duyệt cho phần nhận là 600.000 đồng, việc quét hai kiện không tự tạo nghĩa vụ thu 1.200.000 đồng. Phần chưa giao phải tiếp tục được theo dõi riêng, không được biến mất chỉ vì lần giao này đã kết thúc.

Một khoản thu có thể thanh toán cho nhiều đối tượng nếu nghiệp vụ cho phép. Khi đó phải có dòng phân bổ rõ số tiền cho từng vận đơn/lần giao, thay vì nhân bản khoản thu trên từng đối tượng. Tổng phân bổ phải bằng giá trị khoản thu được chấp nhận; phần chưa xác định được đối tượng phải ở danh sách chờ xử lý, không tự chia đều.

### 1.2. Người giữ tiền là một quan hệ có thời gian

“Người giữ tiền” không phải là người đang được phân công giao vận đơn. Đổi nhân viên giao phần hàng còn lại không tự chuyển trách nhiệm khoản tiền mà người trước đã thu.

Cần phân biệt:

- **Người thực hiện:** người tạo bản ghi hoặc thao tác trên thiết bị.
- **Người nhận tiền từ khách:** cá nhân hoặc đơn vị nhận khoản thanh toán thực tế.
- **Bên chịu trách nhiệm tiền trên sổ:** bên phải giải trình và bàn giao số dư đã được xác nhận.
- **Vị trí tiền được báo cáo:** tại người giao nhận, quầy thu, điểm nộp hoặc đang chuyển; có thể đang chờ đối chứng.
- **Bên thụ hưởng cuối cùng:** bên có quyền nhận COD theo thỏa thuận, thường là bên gửi/người bán.

Trong nhiều ca, một người vừa thực hiện vừa nhận tiền và chịu trách nhiệm. Khi có giao hộ, thu hộ hoặc bàn giao chậm xác nhận, các vai trò này có thể khác nhau. Hệ thống phải lưu đúng vai trò, không suy ra người giữ tiền từ tài khoản đăng nhập cuối cùng.

Đối với chuyển khoản trực tiếp vào tài khoản thu hộ do doanh nghiệp quản lý, nhân viên giao nhận có thể hỗ trợ kiểm tra thanh toán nhưng không phải người đang giữ tiền mặt. Ảnh màn hình chuyển khoản của khách chỉ là chứng cứ cần đối chiếu; không mặc nhiên chứng minh tài khoản đích đã nhận tiền.

## 2. Định nghĩa bốn nhóm số tiền

### 2.1. Tiền phải thu và đã thu từ khách

Nên tách ít nhất ba lớp giá trị:

1. **COD dự kiến:** số được chỉ dẫn trước lần giao, có phiên bản và nguồn phê duyệt.
2. **Nghĩa vụ COD được xác nhận:** số phải trả cho phần hàng thực tế được chấp nhận theo kết quả giao và quy tắc hợp lệ.
3. **Khoản tiền đã thu được xác nhận:** tiền thực nhận có chứng cứ phù hợp với phương thức thanh toán.

Quy ước trong bài:

- `D`: nghĩa vụ COD hiện hành sau các điều chỉnh đã được phê duyệt.
- `C`: tổng tiền thu từ khách đã được xác nhận, chưa trừ hoàn tiền.
- `U`: tổng tiền đã thực hoàn cho khách và được xác nhận.
- `C_net = C - U`: số tiền thu ròng còn thuộc giao dịch.

```text
Còn phải thu từ khách = max(D - C_net, 0)
Thu ròng vượt nghĩa vụ = max(C_net - D, 0)
```

Hai chỉ tiêu cuối phải hiển thị riêng. Không lấy khoản khách này trả dư bù khách khác còn thiếu. “Thu ròng vượt nghĩa vụ” là một ngoại lệ cần xác minh, có thể dẫn đến hoàn tiền, không phải doanh thu được tự sử dụng.

`D` không giảm khi nhận tiền; `D` là tổng nghĩa vụ hiện hành, còn số chưa thanh toán được tính bằng công thức. Nếu vừa giảm `D` khi thu vừa trừ `C`, hệ thống sẽ trừ hai lần.

Ví dụ, phần hàng nhận hợp lệ có `D = 600.000`, khách trả `C = 600.000`, chưa hoàn tiền thì còn phải thu bằng 0. Nếu sau đó có phê duyệt làm giảm nghĩa vụ xuống 400.000, hệ thống ghi nhận chênh lệch 200.000 cần xử lý. Chỉ khi thực hoàn 200.000 và có xác nhận thì `U = 200.000`, `C_net = 400.000`. Không xóa khoản thu 600.000 ban đầu để che đi lịch sử thu rồi hoàn.

### 2.2. Tiền phải nộp và đã nộp theo từng bên chịu trách nhiệm

Với một kỳ báo cáo và một người/bên `h`, ký hiệu:

| Ký hiệu | Nội dung |
|---|---|
| `B0_h` | Số dư trách nhiệm đầu kỳ, đã đối chiếu với kỳ trước |
| `C_h` | Tiền COD thu từ khách được xác nhận vào trách nhiệm của `h` trong kỳ |
| `I_h` | Tiền nhận từ bên giữ tiền khác qua bàn giao đã xác nhận |
| `U_h` | Tiền `h` đã thực hoàn cho khách theo phê duyệt và có xác nhận |
| `O_h` | Tiền đã bàn giao cho bên giữ tiền khác và được bên nhận xác nhận |
| `M_h` | Tiền nộp vào tài khoản thu hộ được xác nhận nhận tiền và được chấp nhận phân bổ |

```text
Nguồn tiền thuộc trách nhiệm phải xử lý trong kỳ = B0_h + C_h + I_h
Tiền đã được giải trừ trách nhiệm bằng bàn giao/nộp = O_h + M_h
Số dư còn phải bàn giao/nộp = B0_h + C_h + I_h - U_h - O_h - M_h
```

Các số phát sinh trên lấy từ sổ sự kiện được xác nhận. Với giao dịch bị đảo, cộng giao dịch gốc và dòng đảo bù tương ứng để tác động ròng bằng 0; không vừa loại giao dịch gốc khỏi phép tính vừa trừ thêm dòng đảo. Không thêm một dòng “điều chỉnh cho khớp” không có căn cứ.

Để tránh nhập nhằng trên màn hình:

- Gọi `O_h` là **đã bàn giao nội bộ**.
- Gọi `M_h` là **đã nộp tài khoản thu hộ**.
- Nếu dùng nhãn gộp “đã nộp”, phải ghi rõ đó là đã giải trừ trách nhiệm của người nào bằng hình thức nào.
- Tách hoàn tiền `U_h` khỏi đã nộp; hoàn cho khách không phải nộp cho doanh nghiệp.

Người giao nhận bàn giao đủ tiền cho thủ quỹ thì số dư của người đó giảm. Doanh nghiệp vẫn đang giữ khoản tiền ấy qua thủ quỹ. Đây chưa phải việc đã chuyển trả COD cho người bán. Theo dõi thanh toán cho bên thụ hưởng là một luồng tiếp theo, cần định danh và bằng chứng riêng.

### 2.3. Còn phải nộp khác với đến hạn nộp

Số dư trách nhiệm có thể bao gồm tiền chưa đến kỳ nộp. Báo cáo cần phân loại:

- Chưa đến hạn.
- Đến hạn nhưng chưa hoàn tất.
- Quá hạn theo lịch và thời điểm cắt sổ đã thống nhất.
- Đang bàn giao/nộp, chờ xác nhận.
- Đang tranh chấp hoặc xác minh chênh lệch.

“Chờ xác nhận” và “tranh chấp” là lớp trạng thái xử lý; chúng có thể giao nhau với nhóm đến hạn/quá hạn. Không cộng tất cả các nhãn này như các nhóm tiền loại trừ lẫn nhau. Một khoản đang tranh chấp không tự động được miễn hạn nộp, trừ khi có quyết định gia hạn được ghi nhận.

Cần lưu hạn nộp trên từng nguồn tiền hoặc từng nghĩa vụ nộp. Không tính tuổi nợ bằng thời điểm đồng bộ mới nhất, vì đồng bộ lại không tạo ra một khoản tiền mới.

## 3. Sổ sự kiện và quy tắc chuyển trách nhiệm

### 3.1. Một sự kiện nói rõ điều gì đã xảy ra

Một bản ghi tiền cần tối thiểu:

| Nhóm dữ liệu | Dữ liệu quan trọng | Mục đích vận hành |
|---|---|---|
| Định danh | Mã giao dịch, loại giao dịch, khóa chống ghi nhận trùng, tham chiếu giao dịch gốc nếu có | Phân biệt sự kiện mới với lần gửi lại |
| Đối tượng nguồn | Đơn hàng, vận đơn, kiện liên quan khi cần, lần giao, phiên bản chỉ dẫn COD | Xác định khoản phải thu phát sinh từ đâu |
| Giá trị | Số tiền, loại tiền, phương thức, thành phần COD/phí | Không trộn loại tiền hoặc gộp khoản không cùng bản chất |
| Chủ thể | Người thu, bên chịu trách nhiệm, bên giao, bên nhận, người xác nhận | Truy được trách nhiệm qua từng bàn giao |
| Thời gian | Thời điểm xảy ra, thời điểm ghi nhận tại máy chủ, thời điểm được xác nhận, kỳ báo cáo | Giải thích sự kiện đến trễ và khóa sổ |
| Chứng cứ | Biên nhận thu tiền, bằng chứng giao hàng, biên bản bàn giao, tham chiếu ngân hàng | Đối chiếu nguồn độc lập |
| Hiệu lực | Chờ xác minh, hiệu lực, bị từ chối, bị đảo; lý do và người duyệt | Không cộng tiền dựa trên yêu cầu chưa được xác nhận |
| Phân bổ | Khoản thu nguồn và số tiền được chuyển/hoàn/nộp | Chặn dùng cùng một nguồn tiền nhiều lần |

Ảnh, chữ ký hay mã quét chỉ có giá trị đúng với điều chúng chứng minh. Bằng chứng giao hàng cho biết việc nhận hàng; biên nhận tiền cho biết khoản thu; xác nhận của thủ quỹ cho biết khoản bàn giao. Không bắt một loại chứng cứ thay thế toàn bộ các loại còn lại.

### 3.2. Khi nào số dư được thay đổi?

| Sự kiện | Tác động tới tiền khách còn phải trả | Tác động tới trách nhiệm tiền |
|---|---|---|
| Quét kiện tại kho | Không tự thay đổi | Không tự thay đổi |
| Xác nhận phần hàng giao được và số COD hợp lệ | Xác lập/điều chỉnh `D` theo quy tắc được duyệt | Chưa tạo tiền đã thu |
| Thu tiền mặt có xác nhận hợp lệ | Tăng `C` | Tăng `C_h` của người thực nhận/chịu trách nhiệm |
| Khách gửi ảnh chuyển khoản | Chưa đủ để tự tăng `C` | Tạo hồ sơ chờ kiểm tra, chưa gán tiền mặt cho người giao nhận |
| Tài khoản thu hộ xác nhận nhận chuyển khoản | Tăng `C` sau khi ghép đúng nghĩa vụ | Ghi nguồn thu trực tiếp vào tài khoản; không ghi thêm một lần người giao nhận nộp |
| Tạo bảng kê bàn giao | Không thay đổi | Chưa giảm trách nhiệm bên giao |
| Bên nhận xác nhận đủ khoản bàn giao | Không thay đổi | Đồng thời tăng `O_h` bên giao và `I_h` bên nhận, cùng mã chuyển tiền |
| Nộp ngân hàng đang chờ xác minh | Không thay đổi | Theo dõi trạng thái chờ, chưa tính vào `M_h` đã xác nhận |
| Ngân hàng xác nhận nhận và khoản nộp được phân bổ hợp lệ | Không thay đổi | Tăng `M_h`, giảm số dư trách nhiệm tương ứng |
| Hoàn tiền có phê duyệt và xác nhận thực trả | Tăng `U`; đối chiếu lại với `D` | Tăng `U_h` của bên thực xuất tiền |

Với thu trực tiếp vào tài khoản, báo cáo toàn doanh nghiệp cần một nhóm riêng “khách trả thẳng tài khoản”, khác với “người giữ tiền nộp tài khoản”. Nếu cộng cả hai dưới tên tiền nộp mà không phân nguồn sẽ rất dễ đếm hai lần.

### 3.3. Bàn giao là một giao dịch hai phía

Luồng thông thường:

```mermaid
flowchart TD
    A["Đề nghị bàn giao và khai nguồn thu"] --> B{"Nguồn thu đã có hiệu lực?"}
    B -->|Chưa| C["Chờ đối chiếu nguồn, chưa giảm trách nhiệm"]
    C -->|Nguồn được xác nhận| B
    B -->|Có| D{"Nguồn còn đủ và chưa bị giữ chỗ?"}
    D -->|Không| E["Từ chối phân bổ vượt nguồn, yêu cầu rà soát"]
    D -->|Có| F["Giữ chỗ nguồn tiền, chờ bên nhận kiểm đếm"]
    F --> G{"Số thực nhận khớp kê khai?"}
    G -->|Khớp| H["Xác nhận đồng thời giảm bên giao và tăng bên nhận"]
    G -->|Thiếu| I["Lập hồ sơ lệch, ghi rõ người chịu trách nhiệm"]
    I --> J{"Quy trình cho nhận một phần?"}
    J -->|Có| K["Chuyển phần thực nhận, giữ trách nhiệm phần lệch"]
    J -->|Không| L["Chờ giải quyết, chưa chuyển trách nhiệm"]
    H --> M["Cập nhật số dư và lưu bằng chứng hai phía"]
    K --> M
```

Chỉ khi hai vế được ghi nhận đầy đủ mới công bố giao dịch bàn giao có hiệu lực. Nếu một vế thất bại, phải giữ trạng thái chờ xử lý, không để xuất hiện tiền giảm ở người giao nhưng không tăng ở người nhận.

Trong lúc chờ, khoản tiền vẫn nằm trên sổ trách nhiệm của bên giao theo quy ước này; đồng thời hiển thị “đã báo giao/chờ bên nhận xác nhận” và vị trí được báo cáo. Đây là sổ trách nhiệm đã xác nhận, không phải cam kết rằng tiền mặt vẫn nằm trong túi bên giao. Số tiền đang chờ phải bị giữ chỗ để không tiếp tục được dùng trong một bảng kê khác. Nếu vận hành muốn chuyển trách nhiệm ngay khi giao vật lý, phải xác định chứng cứ chuyển giao và chủ thể chịu trách nhiệm tại thời điểm đó, không được để khoảng trống trách nhiệm.

Nếu bên giao khai 500.000 nhưng bên nhận chỉ kiểm đếm 480.000:

- Không tự ghi nhận nhận đủ 500.000.
- Không tự xóa 20.000 khỏi sổ để bảng kê cân.
- Nếu quy trình cho phép nhận một phần, ghi xác nhận 480.000, phân bổ rõ phần được nhận; giữ 20.000 ở bên còn chịu trách nhiệm cùng hồ sơ chênh lệch.
- Nếu quy trình không cho nhận một phần, giữ giao dịch chờ giải quyết và nêu rõ số thực đếm; chưa công bố chuyển trách nhiệm.

Lựa chọn nào cũng phải thống nhất trước với người vận hành. Không chỉ dùng ghi chú tự do cho một chênh lệch làm thay đổi trách nhiệm tiền.

## 4. Sản phẩm mẫu: khách hết nợ nhưng vẫn còn tiền phải nộp

### 4.1. Dữ kiện

Tất cả số tiền dưới đây tính bằng đồng Việt Nam. Chỉ xét tiền mặt COD, không có phí, hoàn tiền hoặc ngoại lệ khác. Các lần bàn giao trong bảng đều được nhận đủ khi chuyển sang hiệu lực.

- Người giao nhận `A` có số dư đầu kỳ 200.000 từ khoản thu cũ `VT-00`.
- `B` và thủ quỹ `Q` có số dư đầu kỳ bằng 0.
- `VD-01` có COD dự kiến 900.000. Chính sách đã phê duyệt cho phép giao một phần. Lần giao `LG-01` chỉ giao phần hàng có nghĩa vụ COD 600.000; phần 300.000 còn lại chưa giao, chưa trở thành nghĩa vụ đã xác nhận của lần giao này.
- `A` thu đủ 600.000 của `LG-01`, tạo khoản thu `VT-01`.
- `B` giao đủ `VD-02/LG-02`, nghĩa vụ COD 400.000, thu đủ vào khoản `VT-02`.
- Hai lần thu đều có bằng chứng giao hàng và nhận tiền phù hợp.

Phần chưa giao của `VD-01` vẫn có kế hoạch xử lý và giá trị COD dự kiến 300.000. Không đánh dấu toàn bộ vận đơn hoàn thành nghĩa vụ chỉ dựa vào việc đã thu đủ 600.000 của `LG-01`.

### 4.2. Diễn biến số dư trách nhiệm

| Bước | Sự kiện có hiệu lực, trừ chỗ ghi rõ chờ | A | B | Q | Đã vào tài khoản thu hộ |
|---|---|---:|---:|---:|---:|
| 0 | Số dư đầu kỳ | 200.000 | 0 | 0 | 0 |
| 1 | A thu `VT-01` | 800.000 | 0 | 0 | 0 |
| 2 | B thu `VT-02` | 800.000 | 400.000 | 0 | 0 |
| 3 | A bàn giao Q 500.000, Q xác nhận | 300.000 | 400.000 | 500.000 | 0 |
| 4 | B đề nghị bàn giao Q 200.000, chưa được xác nhận | 300.000 | 400.000 | 500.000 | 0 |
| 5 | Q nộp 450.000, tài khoản xác nhận nhận tiền | 300.000 | 400.000 | 50.000 | 450.000 |
| 6 | Q xác nhận nhận 200.000 của B ở bước 4 | 300.000 | 200.000 | 250.000 | 450.000 |
| 7 | A bàn giao Q 300.000 còn lại, Q xác nhận | 0 | 200.000 | 550.000 | 450.000 |

Ở bước 4, 200.000 đang chờ bàn giao là một phần trong số dư 400.000 của B, không phải 200.000 bổ sung. B không được dùng phần đã giữ chỗ này tạo một phiếu nộp khác. Nếu tiền đã rời tay B trên thực tế, màn hình phải thể hiện vị trí được báo cáo và trạng thái chờ, thay vì hiển thị toàn bộ 400.000 là tiền mặt sẵn có.

### 4.3. Phân bổ để truy được từng khoản thu

Các phân bổ đã chấp nhận:

- Bước 3: 500.000 gồm 200.000 của `VT-00` và 300.000 của `VT-01`.
- Bước 5: 450.000 gồm 200.000 của `VT-00` và 250.000 của `VT-01`.
- Bước 6: 200.000 của `VT-02`.
- Bước 7: 300.000 còn lại của `VT-01`.

Tại cuối ví dụ:

| Nguồn tiền | Còn tại A | Còn tại B | Còn tại Q | Đã vào tài khoản | Tổng |
|---|---:|---:|---:|---:|---:|
| `VT-00`, số dư đầu kỳ | 0 | 0 | 0 | 200.000 | 200.000 |
| `VT-01` | 0 | 0 | 350.000 | 250.000 | 600.000 |
| `VT-02` | 0 | 200.000 | 200.000 | 0 | 400.000 |
| **Tổng** | **0** | **200.000** | **550.000** | **450.000** | **1.200.000** |

Kiểm tra cân bằng phạm vi ví dụ:

```text
Số dư đầu kỳ + thu khách trong kỳ = 200.000 + 600.000 + 400.000 = 1.200.000
Số dư tại các bên + tiền vào tài khoản = 0 + 200.000 + 550.000 + 450.000 = 1.200.000
```

Cả hai lần giao đều không còn tiền phải thu từ khách, nhưng B vẫn phải giải trình/nộp 200.000 và Q còn trách nhiệm 550.000. Việc có quá hạn hay không chưa thể kết luận nếu thiếu hạn nộp.

Tổng “đã bàn giao/nộp” theo người là A 800.000, B 200.000 và Q 450.000. Cộng thành 1.450.000 rồi gọi đó là tiền doanh nghiệp đã thu về tài khoản là sai: cùng nguồn tiền đã đi qua nhiều người. Chỉ tiêu toàn doanh nghiệp phải loại luân chuyển nội bộ, hoặc trình bày riêng thay vì cộng với dòng tiền vào tài khoản.

### 4.4. Giải thích ba lựa chọn thiết kế

1. **Chốt nghĩa vụ theo phần nhận được duyệt, không theo số lần quét.** `LG-01` có nghĩa vụ 600.000 trong khi vận đơn còn phần dự kiến 300.000 chưa giao. Cách tách này vừa tránh thu lặp khi giao tiếp, vừa không làm mất phần hàng còn phải xử lý.
2. **Chuyển trách nhiệm khi bên nhận xác nhận, không khi lập phiếu.** Ở bước 4, B vẫn còn trách nhiệm 400.000 nhưng chỉ còn 200.000 chưa giữ chỗ. Thiết kế giữ được cả sự thật về trách nhiệm đã xác nhận lẫn tiến độ bàn giao đang chờ.
3. **Giữ phân bổ tới khoản thu gốc qua nhiều chặng.** Với `VT-01`, cuối kỳ truy được 250.000 ở tài khoản và 350.000 ở Q. Nhờ đó, thủ quỹ nộp một phần không làm mất liên kết tới lần giao; tổng 1.200.000 chỉ đếm mỗi nguồn tiền một lần.

Hai bảng số dư và phân bổ ở trên là đầu ra đối soát của ca chuẩn. Để nghiệm thu, người vận hành phải mở được mỗi ô tổng tới chứng cứ thu/bàn giao/nộp tương ứng, không chỉ nhìn thấy số tổng cân.

### 4.5. Nhánh ngoại lệ và tiêu chí nghiệm thu của sản phẩm mẫu

Nhánh này **thay thế bước 6**, không cộng thêm vào ca chuẩn: Q chỉ thực nhận 180.000 trong phiếu B kê 200.000 từ `VT-02`. Chính sách cho nhận một phần và giữ chỗ 20.000 chênh lệch đến khi giải quyết; không tự quy kết nguyên nhân thiếu.

| Mã | Given – điều kiện | When – hành động | Then – kết quả cần nghiệm thu |
|---|---|---|---|
| M-01 | Sau bước 5: A 300.000, B 400.000, Q 50.000; bảng kê B giữ chỗ 200.000 | Q xác nhận thực nhận 180.000, đính kèm biên bản kiểm đếm và phân bổ `VT-02` | B còn 220.000, Q có 230.000; chỉ 180.000 chuyển trách nhiệm. Trong 220.000 của B có 20.000 chờ giải quyết và 200.000 chưa phân bổ |
| M-02 | Nhánh M-01 đã có hiệu lực | A tiếp tục bàn giao 300.000 ở bước 7 và Q nhận đủ | A 0, B 220.000, Q 530.000, tài khoản 450.000; tổng vẫn 1.200.000 và `VT-02` vẫn đủ 400.000 qua B/Q |
| M-03 | M-01 đã được xác nhận bằng một mã bàn giao ổn định | Thiết bị gửi lại cùng xác nhận 180.000 | Trả lại kết quả đã ghi; không chuyển thêm 180.000, không tạo hồ sơ thiếu thứ hai cho cùng chênh lệch |
| M-04 | M-02 đã xong, chênh lệch 20.000 chưa giải quyết | Người lập yêu cầu đóng bảng kê như đã nhận đủ 200.000 | Không cho đóng với kết luận nhận đủ; hồ sơ lệch vẫn có người xử lý, nguồn tiền, chứng cứ và hạn xử lý. Không dùng dòng điều chỉnh vô căn cứ để xóa số dư B |

Tình trạng “khách đã trả đủ” không thay đổi ở nhánh này vì chênh lệch xảy ra sau thu khách. Nếu quy trình không cho nhận một phần, áp dụng nhánh chờ giải quyết ở mục 3.3 thay vì dùng các số dư M-01/M-02.

## 5. Bảng kê, phân bổ và quản lý chênh lệch

### 5.1. Bảng kê không thay thế khoản thu nguồn

Một bảng kê nộp tiền nên có:

- Mã bảng kê, bên nộp, bên nhận, điểm nhận và kỳ/hạn nộp liên quan.
- Danh sách khoản thu nguồn, vận đơn/lần giao, số còn phân bổ được và số phân bổ lần này.
- Tổng kê khai, tổng thực nhận, phần chênh lệch và trạng thái xác nhận.
- Thời điểm đề nghị, thời điểm nhận thực tế, thời điểm xác nhận.
- Bằng chứng, người kiểm đếm, người xác nhận và lý do từ chối/điều chỉnh.

Một khoản thu có thể được nộp nhiều lần nếu quy trình cho phép; một bảng kê có thể chứa nhiều khoản thu. Quan hệ nhiều-nhiều này cần các dòng phân bổ. Không chỉ lưu một mã vận đơn trong ô ghi chú của giao dịch ngân hàng.

Quy tắc bảo vệ số tiền:

```text
Phân bổ đề nghị mới + phần đang giữ chỗ chưa có hiệu lực
không được vượt số tiền nguồn còn thuộc trách nhiệm của bên lập bảng kê.
```

Các phân bổ đã chuyển trách nhiệm có hiệu lực đã được trừ khi tính phần nguồn còn lại, nên không cộng chúng thêm một lần vào vế trái của phép kiểm tra này.

Khi hủy phiếu đang chờ, giải phóng phần giữ chỗ nhưng không tạo giao dịch thu mới. Khi đảo phiếu đã hiệu lực, phải xét các phân bổ tiếp theo: nếu Q đã nộp số tiền nhận từ A, không thể đảo riêng vế A→Q rồi bỏ mặc khoản tiền đã được Q nộp.

### 5.2. Tách các loại lệch

| Loại lệch | Ví dụ | Cách phân tích và xử lý |
|---|---|---|
| Nghĩa vụ với khoản thu | Phải thu 600.000 nhưng chỉ ghi nhận 580.000 | Xác minh phần hàng nhận, chỉ dẫn COD, bằng chứng khách trả; không ghi “đã thu đủ” theo trạng thái giao |
| Khoản thu với khai nộp | Người thu có 600.000 nhưng kê nộp 500.000 | Có thể là nộp một phần hợp lệ hoặc thiếu; xem hạn và chính sách trước khi kết luận |
| Khai nộp với thực nhận | Bảng kê 500.000, thủ quỹ đếm 480.000 | Giữ 20.000 trong trách nhiệm chưa giải quyết, có biên bản và người xử lý |
| Thực nhận với phân bổ | Tài khoản nhận 450.000 nhưng chỉ xác định nguồn 430.000 | Ghi 20.000 chờ xác định, không tùy tiện gán để đóng vận đơn |
| Sai chủ thể | A thu nhưng khoản tiền bị gán cho B | Sửa bằng quy trình có lịch sử, đối chiếu chứng cứ và ảnh hưởng số dư của cả hai |
| Sai kỳ | Thu cuối ca, đồng bộ sau khi đã khóa kỳ | Giữ thời điểm thực tế, áp dụng quy tắc điều chỉnh kỳ; không đổi ngày để làm báo cáo đẹp |

Phí vận chuyển, phụ phí và COD phải là các thành phần riêng. Không tự trừ phí vào tiền phải nộp chỉ vì người giao nhận biết có phí. Nếu hợp đồng cho phép khấu trừ, phải có loại khoản, căn cứ, số được duyệt và báo cáo giá trị gộp với phần khấu trừ. Ví dụ xuyên suốt ở trên không có khấu trừ.

## 6. Phân tích các ca dễ làm sai số dư

### 6.1. Giao một phần hoặc giao lại

Điều kiện cần làm rõ trước khi xây dựng:

- Bên ủy quyền có cho giao một phần hay không?
- COD phân bổ theo mặt hàng, số lượng, kiện hay quyết định đã phê duyệt nào?
- Ai được đổi số phải thu và phiên bản nào có hiệu lực khi giao?
- Phần chưa giao sẽ giao lại, trả về hay chờ chỉ dẫn?
- Khoản đã thu lần trước được trừ vào nghĩa vụ tổng thể ra sao mà không thu lặp?

Không chia COD theo số kiện nếu giá trị các kiện khác nhau hoặc không có quy tắc cho phép. Không sửa COD gốc chỉ để khớp số tiền người giao nhận báo đã thu. Bằng chứng giao một phần phải chỉ ra phần đã nhận, phần còn lại và số tiền tương ứng.

Mỗi lần giao mới phải liên kết lịch sử nghĩa vụ và khoản đã thanh toán. Nếu khách đã trả cho phần hàng nhận ở `LG-01`, `LG-02` không được tiếp tục yêu cầu cùng khoản đó chỉ vì vận đơn chưa hoàn thành toàn bộ.

### 6.2. Quét trùng và gửi lại bản ghi

Thiết bị có thể gửi lại cùng một bản ghi nhiều lần khi chưa nhận phản hồi. Cần phân biệt:

- Lặp cùng sự kiện: cùng khóa giao dịch nguồn; chỉ ghi hiệu lực một lần, trả về kết quả trước đó.
- Lặp mã vận đơn: chưa đủ để kết luận trùng, vì có thể là một lần giao hoặc một khoản thu khác hợp lệ.
- Hai sự kiện khác mã nhưng có cùng số tiền, người thu và thời điểm gần nhau: cần cảnh báo kiểm tra, không tự xóa một khoản chỉ vì giống nhau.

Quét kiện không phải một giao dịch thu tiền. Chống quét trùng không thay thế chống ghi nhận trùng khoản thu và chống phân bổ trùng nguồn tiền.

### 6.3. Sự kiện đến sai thứ tự

Giả sử bản ghi “bàn giao 600.000” đến máy chủ trước bản ghi “thu khách 600.000”. Hệ thống không được tự tạo khoản thu để cho số dư cân, cũng không kết luận ngay rằng người giao nhận gian lận.

Nên giữ yêu cầu bàn giao ở trạng thái chờ đối chiếu nguồn, chỉ cho hiệu lực khi xác minh được khoản thu hợp lệ và trách nhiệm bên giao. Ghi lại thời điểm xảy ra lẫn thời điểm hệ thống nhận; khi bản ghi thu đến, xử lý liên kết bằng chính định danh sự kiện, không tạo một giao dịch khác để nối tạm.

Một xác nhận giao hàng cũ đến muộn cũng không được ghi đè phiên bản COD mới đã được phê duyệt. Cần đối chiếu phiên bản chỉ dẫn và khoảng thời gian hiệu lực. Không áp dụng quy tắc “bản tin đến sau luôn đúng”.

### 6.4. Mất kết nối

Khi hoạt động ngoại tuyến được phép:

- Thiết bị tạo mã giao dịch ổn định, lưu bản ghi thu và bằng chứng liên quan để gửi lại không trùng.
- Giao diện phân biệt “đã ghi tại thiết bị” với “đã được máy chủ xác nhận”.
- Biên nhận cho khách phải nhận diện được khoản thanh toán để không yêu cầu khách trả lại chỉ vì hệ thống trung tâm chưa thấy bản ghi.
- Cuối ca phải đối chiếu số thu tại thiết bị, số đã đồng bộ, số tiền thực tế và các khoản bàn giao chờ nguồn.
- Chênh lệch được đưa vào hàng đợi xử lý có người chịu trách nhiệm; không được im lặng bỏ qua hoặc tự hợp thức hóa.

Khi đồng bộ, giữ nguyên thời điểm giao dịch được khai nhận và lưu riêng thời điểm máy chủ tiếp nhận. Nếu thời gian thiết bị không đáng tin cậy, đánh dấu cần đối chứng bằng bằng chứng và nhật ký, không giả định mọi thời điểm thiết bị đều chính xác.

### 6.5. Sửa sai, hoàn hàng và hoàn tiền

Một lần hoàn hàng không tự chứng minh đã hoàn tiền. Cần tách:

1. Kết quả nhận lại hàng.
2. Quyết định thay đổi nghĩa vụ COD.
3. Phê duyệt hoàn tiền, người nhận và phương thức hoàn.
4. Giao dịch thực hoàn cùng bằng chứng.

Không dùng việc cập nhật vận đơn thành “đã hoàn” để xóa khoản tiền người giao nhận đang giữ. Nếu tiền đã được bàn giao cho Q, không thể ghi rằng A đã hoàn khách khi A không xuất tiền và không có chứng cứ. Bên thực xuất tiền phải là bên được giảm trách nhiệm tương ứng.

Sửa giao dịch có hiệu lực phải lưu giao dịch gốc, lý do, người đề nghị, người phê duyệt và dòng đảo/thay thế. Người đã thu không tự duyệt việc xóa số tiền mình phải nộp. Các quyền phê duyệt cần tương xứng với giá trị và loại rủi ro của quy trình.

## 7. Màn hình và báo cáo phục vụ hành động

### 7.1. Theo người chịu trách nhiệm

Một dòng tổng hợp nên hiển thị:

```text
Người/bên chịu trách nhiệm | Điểm vận hành | Kỳ | Số dư đầu kỳ
Thu khách | Nhận bàn giao | Hoàn khách | Đã bàn giao nội bộ
Đã nộp tài khoản | Số dư cuối kỳ | Phần chờ xác nhận
Phần đến hạn | Phần quá hạn | Số hồ sơ lệch còn mở
```

Các trường chờ xác nhận/đến hạn/quá hạn là phân tích của số dư hoặc lớp trạng thái, không cộng tiếp vào số dư cuối kỳ. Người dùng phải mở được từ tổng đến bảng kê, giao dịch và bằng chứng nguồn.

Không chỉ hiển thị số dư của người đang hoạt động. Người đã đổi tuyến, nghỉ ca hoặc được thu hồi quyền truy cập vẫn có thể còn trách nhiệm chưa tất toán.

### 7.2. Theo vận đơn/lần giao

Cần xem được:

- COD dự kiến, nghĩa vụ hiện hành và lịch sử thay đổi.
- Phần hàng đã nhận, phần chưa giao hoặc đã hoàn.
- Tiền đã thu, đã hoàn, khách còn phải trả hoặc khoản vượt nghĩa vụ.
- Khoản tiền hiện đang được phân bổ ở người nào/tài khoản nào.
- Bằng chứng giao, bằng chứng thu, đường đi qua các lần bàn giao.

Trạng thái giao nhận và trạng thái tiền phải độc lập. Một vận đơn có thể “giao một phần”, lần giao “đã thu đủ phần nhận”, tiền “đã nộp một phần”, trong khi phần còn lại của hàng vẫn chờ giao. Không ép các sự thật đó thành một trạng thái duy nhất.

### 7.3. Theo kỳ và thời điểm chốt

BA phải làm rõ báo cáo trả lời “đã biết gì tại thời điểm chốt” hay “nghiệp vụ thực tế thuộc ngày nào”. Hai góc nhìn có thể khác khi đồng bộ muộn.

Một báo cáo có khả năng đối soát phải nêu:

- Múi giờ, thời điểm cắt ca/kỳ và ngày nghiệp vụ.
- Điều kiện một giao dịch được tính: hiệu lực, loại tiền, phương thức, phạm vi điểm vận hành.
- Cách xử lý bản ghi đến muộn và kỳ đã khóa.
- Phiên bản báo cáo hoặc lịch sử điều chỉnh để giải thích vì sao số liệu thay đổi.

Không lặng lẽ viết lại số kỳ đã chốt. Tùy quy định nội bộ, có thể mở lại kỳ theo phê duyệt hoặc đưa điều chỉnh vào kỳ sau kèm tham chiếu kỳ gốc. Dù chọn cách nào, phải truy được từ số cũ đến số mới.

## 8. Các bất biến và tiêu chí nghiệm thu trọng yếu

### 8.1. Bất biến cần kiểm tra

- Một sự kiện tiền hợp lệ không được tính hai lần do gửi lại hoặc quét lại.
- Một khoản tiền không được đồng thời khả dụng cho hai bảng kê còn hiệu lực/đang giữ chỗ vượt quá giá trị nguồn.
- Chuyển trách nhiệm nội bộ có cùng số tiền, loại tiền và mã giao dịch ở hai vế; không làm tăng tổng tiền toàn doanh nghiệp.
- Số “đã nộp tài khoản” có chứng cứ nhận tiền và phân bổ hợp lệ, không chỉ có phiếu đề nghị hoặc ảnh khách gửi.
- Điều chỉnh nghĩa vụ COD không tự tạo thu tiền; trạng thái giao nhận không tự tạo bàn giao tiền.
- Mọi khoản giảm trách nhiệm có đường dẫn tới bàn giao được nhận, nộp được xác nhận, hoàn hợp lệ hoặc giao dịch đảo có căn cứ.
- Số dư đầu kỳ nối được với số dư cuối kỳ trước, có giải thích mọi điều chỉnh.
- Một số dư âm bất thường phải được chặn hoặc đưa vào kiểm tra theo quy tắc, không tự biến thành “nộp dư” để bỏ qua lỗi dữ liệu.

### 8.2. Tình huống nghiệm thu

| Mã | Dữ kiện và hành động | Kết quả phải quan sát được |
|---|---|---|
| COD-01 | Lần giao có nghĩa vụ 600.000; A thu tiền mặt đủ 600.000 | Khách còn phải trả 0; trách nhiệm A tăng 600.000; chưa có tiền đã nộp |
| COD-02 | Gửi lại đúng giao dịch thu của COD-01 ba lần | Chỉ một khoản thu hiệu lực; số dư không tăng thêm; có dấu vết các lần gửi lại |
| COD-03 | COD dự kiến 900.000, phần nhận được duyệt 600.000 | Thu đủ 600.000 chỉ tất toán phần nhận; phần chưa giao 300.000 còn được theo dõi; không tự đóng toàn vận đơn |
| COD-04 | A lập bảng kê 500.000, bên nhận chưa xác nhận | Chưa giảm trách nhiệm A; 500.000 được giữ chỗ, không phân bổ trùng; hiển thị trạng thái chờ |
| COD-05 | Bên nhận xác nhận đủ bảng kê COD-04 | A giảm và bên nhận tăng cùng 500.000; không tăng số thu từ khách hoặc tiền vào tài khoản |
| COD-06 | Bảng kê 500.000, thực nhận 480.000; chính sách cho nhận một phần | Chỉ chuyển trách nhiệm 480.000 với phân bổ hợp lệ; 20.000 có chủ thể chịu trách nhiệm và hồ sơ lệch |
| COD-07 | Yêu cầu nộp đến trước bản ghi thu do mất kết nối | Giữ chờ đối chiếu, không tự tạo nguồn tiền; sau khi nhận bản ghi thu hợp lệ mới được giải quyết |
| COD-08 | Q báo nộp 450.000 nhưng ngân hàng chưa xác nhận | Chỉ hiển thị đang nộp/chờ xác minh; chưa tính 450.000 vào đã nộp tài khoản |
| COD-09 | Khách trả thẳng tài khoản, giao dịch ngân hàng được đối chiếu 400.000 | Khách được ghi nhận đã trả; không tăng tiền mặt và không tạo thêm khoản nộp 400.000 của người giao nhận |
| COD-10 | Tiền thực thu 600.000, nghĩa vụ giảm còn 400.000 theo phê duyệt | Hiện 200.000 vượt nghĩa vụ cần xử lý; chỉ tăng đã hoàn khi có giao dịch thực hoàn hợp lệ |
| COD-11 | Đổi người giao phần hàng còn lại từ A sang B | Trách nhiệm tiền A đã thu không tự chuyển sang B |
| COD-12 | Bản ghi thu ngoại tuyến thuộc kỳ đã khóa tới muộn | Không bỏ bản ghi, không đổi ngày xảy ra; áp dụng đúng quy trình điều chỉnh kỳ và truy được lịch sử |

Khi nghiệm thu, kiểm tra đồng thời số tổng, dòng chi tiết và chứng cứ. Một báo cáo tổng cân chưa đủ nếu khoản tiền bị gán nhầm người hoặc bị phân bổ nhầm vận đơn.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Giảm `D` ngay khi thu rồi lại trừ `C` để tính khách còn nợ | Nhầm tổng nghĩa vụ với dư nợ; có thể báo khách trả dư dù vừa trả đúng | Giữ `D` là nghĩa vụ hiện hành. Sai: thu 600.000 làm `D` từ 600.000 xuống 0. Đúng: `D = 600.000`, `C = 600.000`, còn phải thu 0 |
| Quét hai kiện thì tạo hai khoản thu cùng giá trị COD vận đơn | Lấy sự kiện hàng thay cho sự kiện tiền; thu và trách nhiệm người giao nhận bị nhân đôi | Lưu nhật ký quét riêng; chỉ tăng `C` khi có giao dịch thực thu và phân bổ đúng lần giao. Hai kiện có thể cùng được thanh toán bằng một khoản thu |
| Lập bảng kê là giảm ngay số phải nộp của bên giao | Nhầm đề nghị với chuyển trách nhiệm; tiền có thể mất khỏi cả hai phía khi bên nhận chưa xác nhận | Giữ số dư bên giao, giữ chỗ nguồn, hiển thị trạng thái chờ. Khi nhận được xác nhận hợp lệ mới ghi giảm/tăng hai phía cùng mã |
| Chỉ dùng mã vận đơn để loại trùng khoản thu | Một vận đơn có nhiều lần giao/thu hợp lệ; hệ thống có thể bỏ mất thu lần sau hoặc vẫn cộng trùng lần gửi lại | Chống trùng theo định danh giao dịch nguồn ổn định. Cùng khóa gửi lại không cộng tiền; khác khóa nhưng đáng ngờ thì đối chiếu chứng cứ, không tự xóa |
| Cộng tổng bàn giao của A, B, Q với tiền vào tài khoản để báo “COD đã về” | Một đồng tiền đi qua nhiều người bị đếm nhiều lần; báo cáo thu hồi cao hơn thực tế | Tách luân chuyển nội bộ khỏi nộp tài khoản. Trong ca mẫu chỉ có 450.000 vào tài khoản, không phải tổng 1.450.000 đã giải trừ qua các bên |
| Dùng bản tin đến sau ghi đè bản tin trước hoặc tự tạo thu để khớp phiếu nộp đến sớm | Đồng bộ muộn bị hiểu là sự kiện mới; sai kỳ, sai nghĩa vụ hoặc xuất hiện nguồn tiền không có thật | Lưu thời điểm xảy ra/tiếp nhận/xác nhận và phiên bản chỉ dẫn. Giữ chờ nguồn thiếu; chỉ cho hiệu lực sau đối chiếu, áp dụng quy trình điều chỉnh nếu kỳ đã khóa |
| Xóa khoản thu hoặc số dư người giao nhận khi vận đơn chuyển “đã hoàn” | Nhầm hàng hoàn với tiền hoàn; mất dấu tiền thực tế và trách nhiệm bàn giao | Giữ khoản thu gốc, ghi riêng quyết định giảm nghĩa vụ và giao dịch thực hoàn. Chỉ bên thực xuất tiền có chứng cứ mới được ghi `U_h`; sửa sai bằng dòng đảo/thay thế được duyệt |

## Bài thực hành

Các bài dưới đây độc lập, không cộng số liệu giữa các bài hoặc với sản phẩm mẫu. Đơn vị là đồng Việt Nam; chỉ xét COD tiền mặt, không khấu trừ phí, trừ khi đề bài nêu khác. Các giao dịch đều đã được xác nhận nếu không ghi “chờ”.

### Bài 1. Lập bảng số dư cơ bản

E và thủ quỹ R có đầu kỳ 0. Lần giao `LG-E1` có nghĩa vụ 320.000; E thu đủ trong giao dịch `TE1`. E bàn giao R 200.000 từ `TE1`; R nộp 150.000 từ nguồn đó vào tài khoản và ngân hàng xác nhận, phân bổ đã được chấp nhận. Không có hoàn tiền.

**Đầu ra:** Một dòng nghĩa vụ/đã thu/còn phải thu của `LG-E1`; một bảng số dư E, R và tiền đã vào tài khoản; một phương trình kiểm tra tổng không đếm luân chuyển nội bộ.

### Bài 2. Gửi lại và bản ghi đến sai thứ tự

F, R có đầu kỳ 0. Thiết bị F được phép thu ngoại tuyến cho `LG-F1`, nghĩa vụ 250.000. F thu lúc 09:05 bằng mã ổn định `TF1`, có biên nhận và bằng chứng giao phù hợp. Yêu cầu bàn giao `HF1` cùng nguồn `TF1` và chứng cứ R nhận đủ 250.000 lúc 09:20 tới máy chủ lúc 09:21, nhưng `TF1` chưa tới. Lúc 09:25, máy chủ nhận ba lần cùng bản ghi `TF1`, cùng số tiền và bằng chứng. Không có phiếu nộp tài khoản hay giao dịch khác.

**Đầu ra:** Nêu trạng thái và tác động số dư của `HF1` lúc 09:21; số khoản thu hiệu lực sau 09:25; điều kiện để cho `HF1` hiệu lực; số dư F/R sau khi điều kiện đạt; các thời điểm cần giữ để giải thích việc đến muộn.

### Bài 3. Nhận thiếu nhưng không xóa trách nhiệm

L có đầu kỳ 0, đã thu đủ 600.000 cho một nghĩa vụ 600.000 trong nguồn `TL1`; thủ quỹ R đầu kỳ 0. Phiếu `HL1` giữ chỗ 500.000 từ nguồn này. R kiểm đếm thực nhận 480.000, có biên bản. Chính sách cho nhận một phần và tiếp tục giữ chỗ phần thiếu của phiếu đến khi có kết luận. Không có nộp ngân hàng, hoàn tiền hay gia hạn nộp.

**Đầu ra:** Tính số chuyển trách nhiệm, số dư L/R, số chênh lệch còn mở và số L còn khả dụng để lập phiếu khác. Viết hai tiêu chí Given–When–Then: xác nhận nhận thiếu và chặn sử dụng trùng phần đang chờ giải quyết.

### Bài 4. Tổng hợp đối soát cuối ca và hoàn tiền

Tình huống độc lập với ví dụ ở mục 4. Đơn vị: đồng Việt Nam. Chỉ có COD tiền mặt; không có khấu trừ phí. Mọi giao dịch nêu là đã xác nhận trừ khi ghi “chờ”.

- Người giao nhận `C` có đầu kỳ 100.000 từ nguồn cũ.
- Thủ quỹ có số dư đầu kỳ 0; chỉ tiêu đã vào tài khoản chỉ tính khoản nộp trong phạm vi bài này.
- C thu 700.000 của hai lần giao hợp lệ: khoản `T1` là 400.000, khoản `T2` là 300.000.
- C bàn giao thủ quỹ 500.000, gồm 100.000 nguồn cũ và toàn bộ `T1`.
- Thủ quỹ nộp vào tài khoản 350.000, gồm 100.000 nguồn cũ và 250.000 của `T1`.
- C có phê duyệt hoàn khách 50.000 liên quan `T2`; nghĩa vụ `T2` giảm từ 300.000 xuống 250.000. C đã thực hoàn, có chứng cứ.
- C lập thêm phiếu bàn giao 200.000 từ phần còn lại của `T2`; phiếu này đang chờ thủ quỹ xác nhận.

Hãy xác định:

- a. Số dư trách nhiệm của C, thủ quỹ và tiền đã vào tài khoản.
- b. Phần còn khả dụng để C lập một phiếu bàn giao khác, sau khi giữ chỗ phiếu đang chờ.
- c. Khách ở `T2` còn phải trả hay đang trả dư bao nhiêu?
- d. Có thể kết luận C quá hạn nộp hay không?
- e. Nếu thủ quỹ xác nhận phiếu 200.000, số dư hai bên thay đổi ra sao?

**Đầu ra bổ sung:** Từ kết quả a–e, lập bảng đối soát nguồn tiền và viết bốn quy tắc nghiệm thu về phiếu chờ, xác nhận bàn giao, thực hoàn và ghi nhận nộp tài khoản. Mỗi quy tắc chỉ ra bằng chứng cần dùng.

<details>
<summary>Đáp án gợi ý bài thực hành 1–4</summary>

### Bài 1

`LG-E1`: nghĩa vụ 320.000, đã thu 320.000, chưa hoàn, còn phải thu 0. Thu đủ làm hết dư nợ khách nhưng không tự giải trừ trách nhiệm E.

| Thành phần cuối bài | Số tiền | Cách tính |
|---|---:|---|
| Trách nhiệm E | 120.000 | 320.000 thu khách − 200.000 đã bàn giao |
| Trách nhiệm R | 50.000 | 200.000 nhận bàn giao − 150.000 đã nộp |
| Đã vào tài khoản | 150.000 | Nộp được ngân hàng xác nhận và phân bổ hợp lệ |

Kiểm tra: `320.000 = 120.000 + 50.000 + 150.000`. Không cộng thêm 200.000 bàn giao vì đây là luân chuyển giữa E và R, không phải nguồn thu mới.

### Bài 2

- Lúc 09:21, `HF1` chờ đối chiếu nguồn; không ghi hai vế hiệu lực và chưa giảm trách nhiệm trên sổ đã xác nhận. Hồ sơ vẫn thể hiện R đã báo nhận thực tế, không được suy từ số dư trên máy chủ rằng tiền không tồn tại.
- Sau 09:25 chỉ có **một khoản thu 250.000** hiệu lực vì cả ba lần gửi dùng cùng mã `TF1`. Hai lần còn lại trả về kết quả đã ghi, lưu dấu vết gửi lại.
- Cho `HF1` hiệu lực khi xác minh `TF1`, F là bên chịu trách nhiệm nguồn, nguồn đủ/chưa được phân bổ nơi khác, và chứng cứ cùng xác nhận R nhận đủ hợp lệ. Chỉ có nguồn đến không đủ nếu xác nhận bên nhận chưa hợp lệ.
- Trước bàn giao hiệu lực, số dư F tăng 250.000 do thu; khi ghi đồng thời hai vế `HF1`, F còn 0, R có 250.000, tài khoản 0. Khách còn phải thu 0. Tổng vẫn 250.000 vì không tự tạo khoản thu mới để nối phiếu.
- Giữ giờ thu 09:05, nhận vật lý 09:20, máy chủ nhận yêu cầu 09:21 và nhận thu 09:25; lưu thêm giờ xác nhận hiệu lực và các lần gửi lại. Những thời điểm này trả lời riêng lúc nghiệp vụ xảy ra và lúc hệ thống biết được nghiệp vụ.

### Bài 3

Chỉ chuyển 480.000: L còn `600.000 − 480.000 = 120.000`, R có 480.000. Trong 120.000 của L có 20.000 thiếu đang giữ chỗ; phần khả dụng là `120.000 − 20.000 = 100.000`. Khách không còn phải thu vì thiếu xảy ra ở khâu bàn giao, không phải ở khâu thu khách.

| Given | When | Then |
|---|---|---|
| `HL1` kê 500.000, R có chứng cứ thực nhận 480.000, quy trình cho nhận một phần | Người có quyền xác nhận nhận thiếu | Cùng mã `HL1` chỉ ghi L giảm/R tăng 480.000; giữ hồ sơ thiếu 20.000 ở trách nhiệm L, gắn biên bản và người xử lý |
| Sau xác nhận trên: L còn 120.000, trong đó 20.000 đang giữ chỗ | L đề nghị thêm phiếu 110.000 từ `TL1` | Từ chối vì vượt phần khả dụng 100.000; không sửa số thu hoặc tự bỏ giữ chỗ để cho phiếu qua |

Hai tiêu chí bảo vệ cả số tiền thực nhận lẫn phần đang tranh chấp; tổng L/R vẫn 600.000.

### Bài 4

a. C còn `100.000 + 700.000 - 500.000 - 50.000 = 250.000`. Thủ quỹ còn `500.000 - 350.000 = 150.000`. Tài khoản đã nhận 350.000. Tổng còn trong phạm vi thu hộ là `250.000 + 150.000 + 350.000 = 750.000`, bằng `100.000 + 700.000 - 50.000`.

b. C còn khả dụng 50.000 vì 200.000 đang được giữ chỗ. Phiếu chờ không làm số dư 250.000 giảm trước xác nhận, nhưng làm giảm phần có thể tiếp tục phân bổ.

c. `D = 250.000`, `C = 300.000`, `U = 50.000`, nên `C_net = 250.000`. Khách không còn phải trả và không còn khoản vượt nghĩa vụ.

d. Chưa đủ dữ kiện về hạn nộp và thời điểm báo cáo, nên không kết luận quá hạn chỉ từ việc còn số dư.

e. Sau xác nhận, C còn 50.000; thủ quỹ có 350.000. Tiền đã vào tài khoản vẫn 350.000, tổng toàn phạm vi vẫn 750.000.

Bảng đối soát **trước** khi xác nhận phiếu 200.000:

| Nguồn | C còn trách nhiệm | Thủ quỹ còn trách nhiệm | Đã vào tài khoản | Tổng còn sau hoàn |
|---|---:|---:|---:|---:|
| Nguồn cũ | 0 | 0 | 100.000 | 100.000 |
| `T1` | 0 | 150.000 | 250.000 | 400.000 |
| `T2` | 250.000 | 0 | 0 | 250.000 |
| **Tổng** | **250.000** | **150.000** | **350.000** | **750.000** |

Phần 200.000 chờ nằm trong 250.000 của C, không thêm thành một dòng tiền. Sau xác nhận, chuyển 200.000 ở dòng `T2` từ cột C sang cột thủ quỹ, các cột khác giữ nguyên.

| Quy tắc nghiệm thu | Bằng chứng và kết quả cần kiểm tra |
|---|---|
| Phiếu chờ không giải trừ trách nhiệm | Bảng kê chưa có xác nhận nhận: giữ C 250.000, giữ chỗ 200.000 và chỉ cho phân bổ thêm 50.000 |
| Xác nhận nhận tiền tác động hai phía | Xác nhận của thủ quỹ liên kết đúng nguồn `T2`: C giảm/thủ quỹ tăng cùng 200.000; gửi lại cùng mã không đổi kết quả |
| Giảm nghĩa vụ không thay thế thực hoàn | Quyết định giảm `T2` về 250.000 và chứng cứ C trả lại 50.000: chỉ ghi `U = U_C = 50.000` khi thực hoàn được xác nhận; giữ lịch sử thu 300.000 |
| Đã nộp tài khoản phải được xác nhận và phân bổ | Đối chứng nhận 350.000 cùng dòng nguồn cũ 100.000/`T1` 250.000: chỉ giảm thủ quỹ 350.000; không tăng thu khách thêm lần nữa |

</details>

## Câu hỏi tự kiểm tra

1. Vì sao COD dự kiến không luôn bằng nghĩa vụ phải thu được xác nhận của một lần giao?
2. Đổi người được phân công giao phần hàng còn lại có chuyển trách nhiệm khoản tiền đã thu sang người mới không? Vì sao?
3. Nhật ký quét mã và bằng chứng giao hàng khác biên nhận thu tiền ở điểm nào khi quyết định cập nhật số dư?
4. Vì sao báo cáo toàn doanh nghiệp không thể cộng mọi số “đã bàn giao” của từng người rồi coi đó là tiền đã vào tài khoản?
5. Một khoản đang chờ xác nhận có đồng thời quá hạn không? Cần dữ kiện nào để kết luận?
6. Tài khoản đã nhận một khoản tiền nhưng chưa ghép được nguồn thu: có thể tự chia đều cho các vận đơn đang mở để hết lệch không?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. COD dự kiến là chỉ dẫn trước giao, còn nghĩa vụ hiện hành dựa trên phần nhận và điều chỉnh được phê duyệt. Giao một phần có thể làm nghĩa vụ lần giao nhỏ hơn dự kiến toàn vận đơn; phần chưa giao vẫn phải được theo dõi, không tự xóa.
2. Không. Phân công hàng và trách nhiệm tiền là hai quan hệ khác nhau; khoản tiền chỉ chuyển trách nhiệm theo một giao dịch bàn giao/điều chỉnh có căn cứ và xác nhận đúng chủ thể.
3. Nhật ký quét chứng minh định danh và bước vận hành của kiện; bằng chứng giao xác định phần hàng được nhận. Chúng không tự chứng minh giá trị tiền thực trả; cần giao dịch thu và chứng cứ tương ứng phương thức mới tăng đã thu/trách nhiệm người thu.
4. Một khoản có thể qua người giao nhận rồi thủ quỹ trước khi nộp tài khoản. Cộng mọi chặng sẽ đếm lặp cùng nguồn; phải trình bày luân chuyển nội bộ riêng và chỉ ghi tiền vào tài khoản ở chặng được đối chứng phù hợp.
5. Có. Chờ xác nhận mô tả tiến độ xử lý, còn quá hạn phụ thuộc hạn nộp và thời điểm báo cáo. Cần hạn nộp gốc, quy tắc cắt kỳ/múi giờ, số chưa được giải trừ và quyết định gia hạn nếu có; chờ không tự miễn quá hạn.
6. Không. Giữ khoản nhận chưa xác định nguồn trong danh sách chờ phân bổ, gắn tham chiếu ngân hàng và người xử lý. Chỉ giải trừ trách nhiệm đúng nguồn sau đối chiếu hợp lệ; chia đều có thể làm sai người chịu trách nhiệm dù tổng báo cáo cân.

</details>

## Checklist nghiệm thu

- [ ] Mỗi khoản thu truy được vận đơn, lần giao, phần hàng nhận và phiên bản chỉ dẫn COD; quét nhiều kiện không nhân bản tiền thu.
- [ ] Báo cáo tách `D`, `C`, `U`, còn phải thu và thu ròng vượt nghĩa vụ; thu tiền không đồng thời làm giảm `D`.
- [ ] Số dư từng người tính được từ đầu kỳ, thu/nhận, hoàn, bàn giao và nộp; mở được tới giao dịch cùng bằng chứng nguồn.
- [ ] Giao một phần chỉ tất toán phần nghĩa vụ đã được duyệt; phần chưa giao còn trạng thái và giá trị dự kiến để xử lý tiếp.
- [ ] Gửi lại cùng giao dịch không thay đổi số dư lần hai; hai khoản thu hợp lệ khác nhau trên cùng vận đơn không bị gộp mất.
- [ ] Bảng kê chờ chưa giảm trách nhiệm bên giao và nguồn đã giữ chỗ không dùng vượt giá trị còn khả dụng.
- [ ] Bàn giao hiệu lực ghi hai phía cùng mã, loại tiền và số tiền; đổi người giao hàng không tự chuyển trách nhiệm tiền.
- [ ] Nhận thiếu theo chính sách chỉ chuyển phần được xác nhận, giữ phần lệch ở đúng chủ thể cùng hồ sơ và hạn xử lý.
- [ ] Nộp tài khoản được đối chứng và phân bổ hợp lệ; khách chuyển thẳng tài khoản không bị ghi thêm một khoản người giao nhận nộp.
- [ ] Bản ghi đến sai thứ tự/ngoại tuyến giữ thời điểm thực tế và thời điểm nhận; thiếu nguồn thì chờ, kỳ đã khóa thì áp dụng quy trình điều chỉnh có dấu vết.
- [ ] Hoàn hàng, giảm nghĩa vụ và thực hoàn là các sự kiện riêng; mọi giảm trách nhiệm có căn cứ, phê duyệt phù hợp và không xóa lịch sử gốc.
- [ ] Tổng toàn phạm vi loại trùng bàn giao nội bộ, nối số dư kỳ trước và tách chờ/quá hạn như các lớp phân tích, không cộng chúng lần nữa vào số dư.

## Kết luận

Đối soát COD phải giữ riêng nghĩa vụ của khách, khoản thu thực tế và trách nhiệm tiền của từng bên. Nhật ký quét mã giúp xác định hàng và tiến trình; bằng chứng giao hàng xác định phần nhận; biên nhận tiền và bảng kê xác nhận dòng tiền. Không nguồn nào tự thay thế tất cả các nguồn còn lại.

Một thiết kế tốt cho phép trả lời ngắn gọn nhưng kiểm chứng được: khoản tiền này phát sinh từ lần giao nào, ai đã nhận, ai đang chịu trách nhiệm, đã chuyển cho ai, được xác nhận bằng gì và phần nào còn phải xử lý. Đó là cơ sở đặt quy tắc chuyển trạng thái và tiêu chí nghiệm thu, kể cả khi giao một phần, quét trùng, sự kiện đến muộn, mất kết nối hoặc lệch tiền thu hộ.

## Tài liệu tham khảo

Các nguồn dưới đây phục vụ đối chiếu thuật ngữ và cách mô tả nghiệp vụ. Điều kiện dịch vụ tại nước/đơn vị khác không mặc nhiên áp dụng cho hợp đồng thu hộ trong bài; hạn nộp, giao một phần và quyền phê duyệt vẫn phải được thống nhất với đơn vị vận hành và bên ủy quyền.

1. [USPS — Domestic Mail Manual, 503 Extra Services](https://pe.usps.com/text/dmm300/503.htm)
   - Tra cứu mục Collect on Delivery (COD) về yêu cầu dịch vụ thu hộ, khoản thu và chứng từ liên quan; dùng để rà câu hỏi về số phải thu và xác nhận thu, không sao chép biểu phí hay điều kiện quốc tế vào ca nội bộ.
2. [Universal Postal Union — Convention Manual](https://www.upu.int/)
   - Tại cổng chính thức UPU, tra cẩm nang Công ước và mục cash-on-delivery items để đối chiếu vai trò trong thu hộ/chuyển trả và trách nhiệm giữa các bên cung cấp dịch vụ bưu chính.
3. [ISO 20022 — Cash Management messages](https://www.iso20022.org/)
   - Tra nhóm BankToCustomerStatement (camt.053) và BankToCustomerDebitCreditNotification (camt.054) trong danh mục thông điệp chính thức để xác định thông tin tài khoản, số tiền và tham chiếu phục vụ đối chứng nộp tiền; xác nhận ngân hàng vẫn cần ghép đúng nguồn COD.
4. [GS1 — EPCIS Standard](https://ref.gs1.org/standards/epcis/)
   - Tra mô hình sự kiện truy xuất về đối tượng, thời gian và ngữ cảnh nghiệp vụ khi liên kết nhật ký quét/bàn giao với sổ COD; sự kiện truy xuất hàng hóa không thay thế biên nhận thu hoặc xác nhận nộp tiền.
