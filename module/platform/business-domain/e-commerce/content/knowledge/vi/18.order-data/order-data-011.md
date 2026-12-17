# Thực hành dựng hồ sơ đơn có hai lần giao và một lần trả hàng

> **Trọng tâm bài học:** Dựng một hồ sơ đơn nối được giá đã chốt, hai lần giao, từng đơn vị nhận trả, quyết định chất lượng kho và khoản hoàn tiền. **Nguyên tắc cốt lõi:** Giữ nguyên sự thật lịch sử, truy vết mọi tác động về đúng chứng từ nguồn và không để thông báo lặp tạo thêm hàng hoặc tiền.

## Mục tiêu học tập

- Dựng bộ hồ sơ liên kết một đơn, hai lần giao và một yêu cầu trả có nguồn từ cả hai lần giao.
- Tính tiền thực trả của từng đơn vị và đối chiếu khoản hoàn với phân bổ ưu đãi đã chốt.
- Phân biệt số đã giao, số nhận trả, số khách còn giữ, số nhập bán lại và số cách ly.
- Kiểm chứng hạn mức hoàn khi lệnh đang chờ, thành công hoặc nhận thông báo lặp.
- Viết tiêu chí nghiệm thu bảo vệ giữ chỗ hàng cuối, yêu cầu đặt lặp và sự kiện đến sai thứ tự.
- Truy ngược một số tổng trên hồ sơ cuối về giao dịch tiền và chứng từ hàng hóa tương ứng.

## 1. Đích thực hành: một đơn, nhiều bằng chứng, không mất dấu từng đơn vị

Một đơn đã giao đủ không có nghĩa là mọi dòng hàng đều kết thúc ở cùng một trạng thái. Khách có thể nhận hàng trong hai lần, trả các sản phẩm thuộc hai lần giao đó trong cùng một yêu cầu, rồi chờ một khoản hoàn tiền. Nếu hồ sơ chỉ giữ một nhãn “Đã giao” hoặc “Đã hoàn”, bộ phận chăm sóc khách hàng không biết khách còn giữ món nào, kho không biết món nào được bán lại, và bộ phận thanh toán không biết khoản hoàn đã thật sự thành công hay mới được đề nghị.

Bài thực hành thuộc chương **Dữ liệu đơn hàng**, tập trung vào việc nối các dữ kiện nghiệp vụ thương mại điện tử thành một hồ sơ có thể đối chiếu. Đầu ra không phải bản mô tả chung về quản lý dữ liệu. Người học cần dựng được một hồ sơ trả lời đồng thời:

- Đơn đã chấp nhận những mặt hàng, giá và quyền lợi nào?
- Mỗi lần giao chứa những đơn vị nào của từng dòng đơn?
- Một lần trả hàng đã nhận lại chính xác những đơn vị nào, từ lần giao nào?
- Khách được hoàn bao nhiêu theo số tiền đã trả cho các đơn vị đó?
- Kho được tăng tồn bán lại bao nhiêu, và khoản hoàn đã đến trạng thái nào?
- Nếu khách hoặc đối tác gửi lại thông báo, tại sao hồ sơ vẫn chỉ ghi nhận một lần tác động?

Không xây dựng lại kiến thức BA nền tảng, không thiết kế cổng thanh toán hay tối ưu tuyến giao hàng. Thanh toán và vận chuyển chỉ được phân tích ở những điểm làm thay đổi số lượng, trạng thái, nghĩa vụ hoặc quyền lợi của đơn. Những chính sách trong bộ dữ kiện dưới đây là **giả định học tập đã được chốt cho ca này**, không phải quy tắc pháp lý hay chính sách mặc định của mọi nhà bán.

## 2. Bộ dữ kiện dùng chung của bài thực hành chính

### 2.1. Đơn hàng và quy ước số tiền

Đơn `OD-2411` được chấp nhận lúc `08:00` ngày `D0`. Đây là mốc tương đối trong bài, không phải ngày giao dịch thực. Đơn vị tiền là VND; mọi số tiền trong bảng là **số nguyên đồng**. Dấu chấm trong phần diễn giải là dấu phân cách hàng nghìn. Các giá đã là giá khách phải thanh toán theo chính sách giá của ca; bài không tách thuế hoặc làm bút toán kế toán.

Giỏ hàng tại thời điểm xác nhận chứa:

| Dòng đơn | SKU và biến thể đã chọn | Số lượng | Đơn giá niêm yết đã chốt | Giảm trực tiếp của cả dòng |
|---|---|---:|---:|---:|
| `L1` | `BINH-XANH`, bình giữ nhiệt màu xanh | 2 | 300.000 | 60.000 |
| `L2` | `TUI-DEN`, túi vải màu đen | 2 | 200.000 | 0 |
| `L3` | `SO-KEM`, sổ bìa kem | 1 | 100.000 | 10.000 |

Quyền dùng ưu đãi đã được xác nhận cho chính giỏ này:

1. Mã `ORDER10` giảm 10% trên tiền hàng sau giảm trực tiếp, yêu cầu cơ sở tính giảm từ 1.000.000 đồng; cả ba dòng đều đủ điều kiện.
2. Không có trần giảm trong ca này. Giảm cấp đơn được phân bổ về dòng và đơn vị ngay khi chấp nhận đơn.
3. Khi trả một phần, **không xét lại ngưỡng ưu đãi và không thu hồi giảm giá của phần khách giữ**. Quyền hoàn của hàng trả dựa trên tiền thực trả đã phân bổ cho chính hàng đó.
4. Phí giao ban đầu là 30.000 đồng cho toàn đơn. Việc nhà bán tách thành hai lần giao không làm khách trả thêm phí. Trong ca trả một phần đã phê duyệt này, phí giao ban đầu không được hoàn.
5. Nhà bán chịu chi phí vận chuyển chiều trả theo thỏa thuận riêng. Chi phí đó không cộng vào hoặc trừ khỏi khoản hoàn tiền hàng trong bài; không thể suy ra chi phí ấy bằng 0.
6. Cả hai đơn vị khách trả đều đã được duyệt đủ điều kiện hoàn sau kiểm tra. Túi bị lỗi thuộc trách nhiệm nhà bán nên vẫn được hoàn dù không được nhập lại tồn bán được.
7. Chỉ xử lý một khoản thanh toán thu thành công cho đơn; không có COD, thanh toán từng lần giao, khoản thu bổ sung hoặc hoàn phí riêng trong ca chính.

Để theo dõi số lượng mà không cần giả định sản phẩm có số sê-ri, hồ sơ sử dụng các **đơn vị phân bổ logic** `L1-U1`, `L1-U2`, `L2-U1`, `L2-U2`, `L3-U1`. Đây là mã đại diện cho từng quyền về số lượng và số tiền trong đơn, không phải chứng minh đã dán tem nhận dạng lên từng món vật lý. Với hàng đồng nhất không có sê-ri, bộ phận nhận trả phải xác nhận dòng và lần giao dựa trên chứng từ; hệ thống gán một đơn vị chưa trả hợp lệ theo quy tắc nhất quán.

### 2.2. Hai lần giao và một lần trả

| Chứng từ | Nội dung đã xác nhận | Kết quả |
|---|---|---|
| `S1` | Giao `L1-U1`, `L2-U1`, `L2-U2` vào `D1` | Khách nhận đủ 3 đơn vị |
| `S2` | Giao `L1-U2`, `L3-U1` vào `D3` | Khách nhận đủ 2 đơn vị |
| `R1` | Khách yêu cầu trả `L2-U2` của `S1` và `L1-U2` của `S2` vào `D5` | Một yêu cầu trả, hai dòng nhận trả |
| `RCV-R1` | Kho nhận cùng một kiện trả vào `D7` | Nhận đủ hai đơn vị đã được cho phép |
| `QC-R1` | Bình đạt điều kiện bán lại; túi lỗi được đưa vào khu cách ly | Cả hai đơn vị được duyệt hoàn |
| `RF1` | Hoàn tiền cho hai đơn vị được duyệt; kết quả cuối được đối soát vào `D8` | Hoàn thành công |

Trong ca này, “hai lần giao” có nghĩa là **hai đợt giao hàng thành công `S1`, `S2`**. Không đếm một webhook gửi lại là lần giao thứ ba. Không nhầm một chuyến giao thất bại rồi giao lại với hai lượng hàng đã được khách nhận.

### 2.3. Tồn kho và cạnh tranh khi chấp nhận đơn

Ngay trước khi đặt đơn, tồn khả dụng bán là: `BINH-XANH = 2`, `TUI-DEN = 7`, `SO-KEM = 1`. Không có giữ chỗ khác trong số liệu ban đầu. Đơn cần giữ lần lượt `2, 2, 1` đơn vị. Một khách khác đồng thời muốn mua cuốn sổ cuối cùng.

Giả định việc giữ chỗ của `OD-2411` thắng quyền mua cuốn sổ. Đơn chỉ được chấp nhận sau khi đã có kết quả giữ đủ cả ba SKU theo chính sách ca. Yêu cầu của khách còn lại không được xác nhận giữ cùng cuốn sổ đó. Không suy luận rằng cứ tạo được mã đơn là đã có hàng hoặc đã thu tiền.

### 2.4. Dữ kiện thanh toán

Một lần thu tiền có tham chiếu nhà cung cấp `CHG-A` thành công cho toàn bộ giá trị đơn. Cổng thanh toán gửi lại thông báo thành công đó hai lần. Đây là **một giao dịch thu với thông báo lặp**, không phải hai giao dịch thu thành công khác nhau.

Khi `RF1` được gửi đi, hệ thống nhận trạng thái chờ trước khi nhận kết quả thành công. Bộ phận hỗ trợ không được tạo một lần hoàn mới chỉ vì khách chưa thấy tiền trong giai đoạn kết quả còn chờ.

## 3. Yêu cầu dựng hồ sơ mẫu: tự dựng trước khi xem lời giải

Từ bộ dữ kiện ở mục 2, hãy dựng hồ sơ đủ để một người không theo dõi đơn từ đầu vẫn đối chiếu được toàn bộ vòng đời. Không tự bổ sung một lần thu, một lần giao hoặc một lần trả khác.

### 3.1. Tám phần cần bàn giao

1. **Ảnh chụp đơn được chấp nhận:** số lượng, giá chốt, từng loại giảm, phí giao, tổng phải trả và phiên bản chính sách.
2. **Bảng đơn vị phân bổ:** mỗi đơn vị có tiền thực trả riêng, mã dòng đơn và trạng thái sử dụng cho giao/đổi trả.
3. **Bảng giao hàng:** `shipment_id`, dòng giao, đơn vị nguồn, số lượng xuất, số lượng giao thành công và bằng chứng giao.
4. **Bảng trả hàng:** một đầu hồ sơ `R1`, các dòng chỉ rõ đơn vị và lần giao nguồn, số lượng nhận, kết quả kiểm tra, quyết định hoàn và quyết định nhập kho.
5. **Bảng thanh toán/hoàn:** tách khoản thu thật, yêu cầu hoàn, kết quả hoàn và thông báo lặp.
6. **Nhật ký mốc nghiệp vụ:** giữ được cả thời điểm xảy ra và thời điểm ghi nhận, có khóa chống lặp cho các tác động.
7. **Các phép đối chiếu:** tiền hàng, tổng giao, tổng trả, hàng khách còn giữ, tồn khả dụng, tiền thu ròng và hạn mức hoàn.
8. **Tiêu chí nghiệm thu:** bao gồm tranh mua hàng cuối, gửi lại yêu cầu đặt hàng, giao tách, nhận trả một phần, hoàn đang chờ và thông báo đến sai thứ tự.

### 3.2. Các câu hỏi phải trả lời bằng số liệu

- Tổng phải thu ban đầu là bao nhiêu? Nếu thu hai lần phí giao thì sai bao nhiêu?
- Tại sao một dòng đơn có thể xuất hiện trong cả `S1` và `S2` mà không bị nhân đôi?
- Một yêu cầu trả có thể liên quan đến hai lần giao mà vẫn chỉ là một lần trả không?
- Sau nhận trả, bao nhiêu đơn vị khách còn giữ, bao nhiêu đơn vị được bán lại và bao nhiêu đơn vị phải cách ly?
- Mức hoàn của `R1` là bao nhiêu? Vì sao không hoàn theo giá niêm yết hiện tại?
- Khi `RF1` còn chờ, hệ thống còn được phép gửi thêm bao nhiêu cho cùng quyết định hoàn?
- Nếu thông báo thành công của `CHG-A` hoặc `RF1` được gửi lại, chỉ tiêu nào giữ nguyên?

Phần còn lại là lời giải mẫu và các trường hợp kiểm tra mở rộng. Có thể che các mục này để tự làm trước; không cần dùng cùng tên bảng, nhưng phải giữ được các liên kết và kết quả đối chiếu.

## 4. Sản phẩm mẫu — chốt giá và phân bổ quyền lợi xuống từng đơn vị

**Phạm vi sản phẩm đầu-cuối:** Các mục 4–11 hoàn thiện cùng một hồ sơ `OD-2411`, từ ảnh chụp tiền hàng và phân bổ đơn vị đến giao hàng, nhận trả, quyết định kho, hoàn tiền, bản chiếu JSON và bộ tiêu chí nghiệm thu. Không cần đổi chính sách ca hay thêm giao dịch để làm các tổng khớp nhau.

Bốn lựa chọn thiết kế làm hồ sơ này có thể đối chiếu:

1. **Chốt phân bổ trước khi tách giao:** `L1-U1` và `L1-U2` cùng có quyền tiền hàng 243.000 đồng, nhưng đi theo hai phân bổ giao khác nhau. Tách giao chỉ thay cách thực hiện, không tạo lại giá hoặc ưu đãi.
2. **Một đầu trả, nhiều dòng nguồn:** `R1` gom hai đơn vị từ `S1` và `S2`, còn từng dòng trả vẫn giữ nguồn giao. Nhờ đó một kiện nhận trả không làm mất bằng chứng hai lần giao.
3. **Tách quyết định hoàn khỏi chất lượng kho:** Cả bình và túi đều được hoàn theo dữ kiện đã duyệt, nhưng chỉ bình được bán lại. Nếu gộp hai quyết định, hệ thống sẽ hoặc làm mất quyền hoàn của khách, hoặc đưa túi lỗi lên bán.
4. **Giữ hạn mức cho kết quả chưa rõ:** `RF1` chờ vẫn chiếm 423.000 đồng; chỉ kết quả đủ tin cậy mới chuyển hạn mức sang hoàn thành công hoặc giải phóng. Đây là điều kiện để nhánh mất phản hồi không sinh thêm một khoản hoàn.

**Nhánh ngoại lệ cần chứng minh:** Nếu sau thành công `RF1` có thông báo pending cũ tới muộn, lưu nó vào lịch sử nhưng không lùi trạng thái hoặc tăng lại pending. Tổng hoàn vẫn 423.000 đồng, pending bằng 0, thu ròng 534.000 đồng. Các mục 7, 10 và `AC20`–`AC23` chỉ rõ bằng chứng và điều kiện xử lý, thay vì chỉ gắn một nhãn “đã hoàn”.

### 4.1. Bảng tiền của đơn đã chấp nhận

| Dòng | Tiền niêm yết | Giảm trực tiếp | Cơ sở tính mã `ORDER10` | Giảm cấp đơn phân bổ | Tiền hàng thực trả |
|---|---:|---:|---:|---:|---:|
| `L1` | 600.000 | 60.000 | 540.000 | 54.000 | 486.000 |
| `L2` | 400.000 | 0 | 400.000 | 40.000 | 360.000 |
| `L3` | 100.000 | 10.000 | 90.000 | 9.000 | 81.000 |
| **Tổng** | **1.100.000** | **70.000** | **1.030.000** | **103.000** | **927.000** |

Đối chiếu tổng phải trả:

```text
Tiền hàng trước giảm                  = 1.100.000
Trừ giảm trực tiếp                    =    70.000
Trừ giảm cấp đơn đã phân bổ           =   103.000
Tiền hàng khách phải trả              =   927.000
Cộng phí giao một lần cho toàn đơn    =    30.000
Tổng phải thu                        =   957.000 VND
```

Ngưỡng dùng mã được kiểm tra trên cơ sở 1.030.000 đồng ở thời điểm chấp nhận đơn, nên mã hợp lệ. Tổng các khoản phân bổ phải bằng đúng 103.000 đồng, không được chỉ lưu tỷ lệ rồi tính lại độc lập ở từng màn hình.

Phí giao thuộc đầu đơn trong ca này. Bảng giao hàng có thể lưu chi phí vận chuyển nội bộ hoặc phân bổ quản trị riêng nếu cần, nhưng không được biến 30.000 đồng thành khoản phải thu cho mỗi lần giao. Thu 30.000 đồng ở `S1` và thêm 30.000 đồng ở `S2` sẽ khiến tổng thu thành 987.000 đồng, cao hơn cam kết 30.000 đồng.

### 4.2. Bảng tiền từng đơn vị logic

| Đơn vị | Dòng nguồn | Niêm yết | Giảm trực tiếp | Giảm cấp đơn | Tiền thực trả cho đơn vị |
|---|---|---:|---:|---:|---:|
| `L1-U1` | `L1` | 300.000 | 30.000 | 27.000 | 243.000 |
| `L1-U2` | `L1` | 300.000 | 30.000 | 27.000 | 243.000 |
| `L2-U1` | `L2` | 200.000 | 0 | 20.000 | 180.000 |
| `L2-U2` | `L2` | 200.000 | 0 | 20.000 | 180.000 |
| `L3-U1` | `L3` | 100.000 | 10.000 | 9.000 | 81.000 |
| **Tổng** | | **1.100.000** | **70.000** | **103.000** | **927.000** |

Đơn vị logic là cách trình bày dễ kiểm chứng cho ca nhỏ. Với dòng có hàng nghìn đơn vị, hệ thống có thể biểu diễn bằng nhóm số lượng và các dải phân bổ thay vì tạo hàng nghìn bản ghi. Dù chọn cách nào, vẫn phải trả lời được: **một đơn vị cụ thể đã tiêu thụ bao nhiêu quyền giảm và có trần hoàn tiền hàng bao nhiêu**.

Không lấy giá mới trong danh mục để thay cho các cột trên. Nếu ở `D7` bình được giảm còn 220.000 đồng hoặc tăng lên 350.000 đồng, hồ sơ `OD-2411` vẫn dùng 243.000 đồng là tiền khách đã trả cho một bình của đơn này.

### 4.3. Trường hợp số lẻ cần chốt cùng hồ sơ

Ca chính có các kết quả chia hết nên không phát sinh phần dư một đồng. Trong vận hành, hồ sơ phải lưu quy tắc phân bổ và kết quả cuối, không làm tròn tùy màn hình.

Ví dụ độc lập: giảm 10.001 đồng cho ba đơn vị có trọng số bằng nhau. Có thể phân bổ `3.334, 3.334, 3.333` đồng theo thứ tự đơn vị đã chốt. Khi khách trả đơn vị thứ ba, chỉ trả lại tiền thực trả của đơn vị thứ ba; không chia lại thành `3.333,67` và không chuyển một đồng ưu đãi từ đơn vị đã trả sang đơn vị khác. Ví dụ này không được cộng vào số tiền của `OD-2411`.

## 5. Lời giải: tách giao hàng nhưng không tách lịch sử cam kết

### 5.1. Đầu hồ sơ giao và dòng giao

`S1` và `S2` là hai hồ sơ giao cùng trỏ về `OD-2411`. Mỗi hồ sơ có các dòng phân bổ nguồn, không sao chép lại cả đơn rồi coi đó là đơn mới.

| Dòng giao | Lần giao | Dòng đơn | Đơn vị logic được giao | SL xuất | SL khách nhận | Giá trị tiền hàng để đối chiếu |
|---|---|---|---|---:|---:|---:|
| `SA-11` | `S1` | `L1` | `L1-U1` | 1 | 1 | 243.000 |
| `SA-12` | `S1` | `L2` | `L2-U1`, `L2-U2` | 2 | 2 | 360.000 |
| `SA-21` | `S2` | `L1` | `L1-U2` | 1 | 1 | 243.000 |
| `SA-22` | `S2` | `L3` | `L3-U1` | 1 | 1 | 81.000 |
| **Tổng** | | | | **5** | **5** | **927.000** |

`L1` xuất hiện ở hai lần giao với mỗi lần một đơn vị. Điều kiện đúng là tổng phân bổ giao của `L1` bằng 2, không phải mỗi lần giao đều lấy số lượng đặt của dòng là 2. Đơn vị `L1-U1` không được nằm đồng thời trong phân bổ xuất hợp lệ của cả `S1` và `S2`.

Giá trị tiền hàng trong bảng giao phục vụ truy vết. Nó không tạo thêm khoản thu và cũng không phải giá cước. Hai lần giao lần lượt tương ứng 603.000 đồng và 324.000 đồng tiền hàng; `603.000 + 324.000 = 927.000` đồng.

### 5.2. Phân biệt chứng từ giao và lần thử giao

Mỗi `shipment_id` có thể có nhiều lần thử giao trong hệ thống thực tế. Trường hợp hiện tại chỉ có một lần giao thành công cho mỗi hồ sơ. Nếu mở rộng sang một lần thử thất bại:

- Ghi thêm `attempt_id` và kết quả thử giao cho **cùng hồ sơ giao**.
- Không tự tăng số lượng xuất hoặc số lượng giao thành công.
- Chỉ thay đổi quyền sở hữu hàng hoặc số lượng giao khi có sự kiện nghiệp vụ tương ứng đã được xác nhận.
- Nếu hàng quay về kho vì không giao được, đó là luồng hoàn vận chuyển riêng; không tự nhận nó là yêu cầu trả sau nhận hàng của khách.

Bằng chứng giao cần đủ để đối chiếu đơn, hồ sơ giao, dòng nguồn, số lượng được nhận, thời điểm và tham chiếu chứng từ. Không đưa ảnh hoặc địa chỉ cá nhân không cần thiết vào bản xuất hồ sơ phục vụ học tập hay phân tích.

### 5.3. Giữ chỗ và xuất kho

| Mốc | Giữ chỗ còn hiệu lực `L1/L2/L3` | Đã xuất lũy kế `L1/L2/L3` | Tồn khả dụng bán `L1/L2/L3` |
|---|---|---|---|
| Trước đặt đơn | `0 / 0 / 0` | `0 / 0 / 0` | `2 / 7 / 1` |
| Chấp nhận đơn, giữ đủ hàng | `2 / 2 / 1` | `0 / 0 / 0` | `0 / 5 / 0` |
| Xuất `S1` | `1 / 0 / 1` | `1 / 2 / 0` | `0 / 5 / 0` |
| Xuất `S2` | `0 / 0 / 0` | `2 / 2 / 1` | `0 / 5 / 0` |
| Nhận trả vào khu chờ kiểm tra | `0 / 0 / 0` | `2 / 2 / 1` | `0 / 5 / 0` |
| Kiểm tra xong, bình bán lại được | `0 / 0 / 0` | `2 / 2 / 1` | `1 / 5 / 0` |

Ở đây tồn khả dụng là số còn bán được sau khi trừ giữ chỗ đang có hiệu lực. Chuyển từ giữ chỗ sang xuất kho không trừ tồn khả dụng thêm một lần nữa: hàng đã rời quyền bán ngay khi giữ chỗ thành công. Sự kiện khách nhận hàng cũng không được trừ kho thêm lần thứ hai.

Sau `S1`, còn hai đơn vị chưa xuất là `L1-U2` và `L3-U1`; không được giải phóng chúng chỉ vì lần giao đầu đã thành công. Sau `S2`, giữ chỗ bằng 0 vì đã chuyển hết sang xuất, không phải vì kho có lại 5 đơn vị để bán.

Với cuốn sổ cuối cùng, kết quả phân xử giữ chỗ phải có một bên thắng duy nhất. Màn hình của hai khách cùng nhìn thấy còn hàng không phải bằng chứng cả hai đều có quyền mua. Nếu bên thua đã phát sinh một khoản thu thực tế do kết quả bất đồng bộ, phải mở hồ sơ đối soát và xử lý khoản thu đó theo nhánh riêng; không cấp thêm cuốn sổ hoặc sửa lại đơn đã chấp nhận của bên thắng.

## 6. Lời giải: một lần trả liên quan đến hai lần giao

### 6.1. Cấu trúc hồ sơ trả

Đầu hồ sơ `R1` trỏ về một đơn `OD-2411`. Nó có hai dòng nhận trả, mỗi dòng trỏ về đúng đơn vị nguồn và phân bổ giao đã được xác nhận. Việc liên quan đến `S1` và `S2` không buộc tạo hai đầu hồ sơ trả khi quy trình cho phép gom trong một yêu cầu.

| Dòng trả | Return | Dòng đơn | Đơn vị nguồn | Phân bổ giao nguồn | SL cho phép | SL nhận thực tế | SL duyệt hoàn | Kết quả kho |
|---|---|---|---|---|---:|---:|---:|---|
| `RL1` | `R1` | `L2` | `L2-U2` | `SA-12` thuộc `S1` | 1 | 1 | 1 | Cách ly vì lỗi |
| `RL2` | `R1` | `L1` | `L1-U2` | `SA-21` thuộc `S2` | 1 | 1 | 1 | Nhập tồn bán được |
| **Tổng** | | | | | **2** | **2** | **2** | **1 bán lại, 1 cách ly** |

Cùng một cặp dòng đơn và SKU chưa đủ để xác định nguồn trả. Ví dụ, `L1` đã giao ở hai đợt; nếu chỉ ghi “trả một bình” mà không giữ phân bổ nguồn, hồ sơ sau đó không chứng minh được lần giao nào bị ảnh hưởng hoặc đơn vị nào đã dùng quyền hoàn.

Với hàng đồng nhất không phân biệt vật lý, quy tắc xác lập nguồn có thể dựa vào chứng từ khách chọn, chứng từ được kho xác nhận và một cách gán nhất quán. Nếu chưa xác định được nguồn đủ tin cậy, phải để hồ sơ chờ làm rõ; không tự khẳng định đã nhận đúng một đơn vị vốn chưa từng giao cho khách.

### 6.2. Bốn số lượng phải giữ riêng

- **Cho phép trả:** quyền gửi hàng về theo yêu cầu đã được duyệt bước đầu.
- **Nhận thực tế:** kho đã kiểm đếm và đối chiếu nhận bao nhiêu.
- **Duyệt hoàn:** sau đánh giá, bao nhiêu đơn vị được tính vào quyền hoàn tiền.
- **Nhập bán lại:** bao nhiêu đơn vị đạt điều kiện quay về tồn khả dụng.

Trong ca này, ba số lượng đầu đều bằng 2 nhưng số nhập bán lại chỉ bằng 1. Sự bằng nhau của một ca không phải lý do gộp các cột trong thiết kế. Khách gửi yêu cầu không làm kho tăng tồn; nhận được hàng cũng chưa chứng minh tất cả đều bán lại được.

Túi lỗi được hoàn 180.000 đồng vì quyết định nghiệp vụ đã chấp nhận trách nhiệm nhà bán. Việc phải cách ly túi không làm mất quyền hoàn đã được duyệt. Ngược lại, hoàn tiền thành công cũng không tự làm túi đạt chất lượng để đưa lên bán.

### 6.3. Hồ sơ cuối của các đơn vị

| Đơn vị | Đã giao | Được ghi nhận trong `R1` | Khách còn giữ | Kho bán lại được sau kiểm tra | Kho cách ly sau kiểm tra |
|---|---|---|---|---|---|
| `L1-U1` | Có, `S1` | Không | Có | Không | Không |
| `L1-U2` | Có, `S2` | Có | Không | Có | Không |
| `L2-U1` | Có, `S1` | Không | Có | Không | Không |
| `L2-U2` | Có, `S1` | Có | Không | Không | Có |
| `L3-U1` | Có, `S2` | Không | Có | Không | Không |

“Đã giao” là sự kiện lịch sử vẫn đúng cho cả năm đơn vị. Không đổi hai đơn vị trả thành “chưa giao” để làm số lượng ròng đẹp hơn. Chỉ tiêu **đã giao lũy kế = 5** và chỉ tiêu **khách còn giữ = 3** phục vụ hai câu hỏi khác nhau.

## 7. Lời giải: tính hoàn tiền, giữ hạn mức và nhận kết quả

### 7.1. Khoản hoàn của `R1`

| Dòng hoàn tiền hàng | Nguồn quyền hoàn | Tiền thực trả của đơn vị | Tiền được duyệt hoàn |
|---|---|---:|---:|
| `RFA-1` | `RL1` → `L2-U2` | 180.000 | 180.000 |
| `RFA-2` | `RL2` → `L1-U2` | 243.000 | 243.000 |
| **Tổng hoàn tiền hàng** | | **423.000** | **423.000** |
| Phí giao ban đầu được hoàn trong ca | Chính sách ca: không hoàn | | **0** |
| **Tổng đề nghị hoàn `RF1`** | | | **423.000** |

Không hoàn `300.000 + 200.000 = 500.000` đồng theo giá niêm yết; làm vậy hoàn thừa 77.000 đồng so với khoản khách trả cho hai đơn vị. Cũng không lấy 927.000 đồng chia đều cho 5 đơn vị thành 185.400 đồng rồi nhân với 2. Cách chia đều đó xóa sự khác nhau về giá và ưu đãi của từng dòng, tạo khoản hoàn 370.800 đồng, thiếu 52.200 đồng trong ca này.

Sau trả hàng, cơ sở tiền hàng của phần giữ lại nếu nhìn theo phân bổ cũ là 560.000 đồng trước mã cấp đơn. Ca đã quy định không xét lại ngưỡng 1.000.000 đồng. Vì vậy không đòi khách trả lại ưu đãi của phần giữ, không đổi giá trị các đơn vị còn lại và không hồi tố ghi lại đơn như thể khách chưa từng mua hai đơn vị đã trả.

### 7.2. Hai loại giới hạn không được lẫn

**Giới hạn theo quyết định hoàn** bảo vệ từng quyền lợi đã được duyệt:

```text
Còn được gửi cho R1
  = Mức hoàn đã duyệt cho R1
  - Hoàn thành công đã gắn với R1
  - Khoản hoàn đang chờ hoặc chưa rõ kết quả còn chiếm hạn mức của R1
```

**Giới hạn theo khoản thu** bảo vệ việc không hoàn vượt số đã thực thu:

```text
Dư địa kỹ thuật trên khoản thu
  = Tổng thu thực tế đủ điều kiện đối soát
  - Tổng hoàn thành công trên khoản thu
  - Tổng hoàn còn chiếm hạn mức trên khoản thu
```

Một đề nghị phải thỏa cả hai loại giới hạn và chính sách quyền lợi liên quan. Dư địa trên khoản thu không tự tạo quyền hoàn cho hàng khách vẫn giữ.

| Mốc của `RF1` | Duyệt cho `R1` | Hoàn thành công cho `R1` | Hoàn đang chiếm hạn mức | Còn được gửi thêm cho `R1` |
|---|---:|---:|---:|---:|
| Chưa gửi yêu cầu hoàn | 423.000 | 0 | 0 | 423.000 |
| `RF1` đã được nhận, còn chờ | 423.000 | 0 | 423.000 | 0 |
| `RF1` thành công đã đối soát | 423.000 | 423.000 | 0 | 0 |

Khi kết quả chưa rõ, khoản 423.000 đồng tiếp tục chiếm hạn mức. Chỉ khi có xác nhận thất bại cuối cùng, không có tác động tiền và đã đối soát đủ để không thể tiếp tục thành công mới được giải phóng theo quy trình. Hết thời gian chờ của màn hình hoặc mất kết nối không tương đương với thất bại cuối cùng.

Sau thành công, dư địa tiền thu còn 534.000 đồng. Con số đó không cho phép hoàn thêm 534.000 đồng cho `R1`: quyền hoàn `R1` đã dùng hết. Nếu phát sinh một quyền lợi khác hợp lệ về sau, cần chứng từ và quyết định riêng, vẫn chịu giới hạn chung của khoản thu.

### 7.3. Kết quả thu ròng

```text
Thu thành công CHG-A             = 957.000
Hoàn thành công RF1              = 423.000
Thu ròng theo đơn                = 534.000

Tiền hàng khách còn giữ:
  L1-U1                          = 243.000
  L2-U1                          = 180.000
  L3-U1                          =  81.000
Tổng tiền hàng còn giữ           = 504.000
Phí giao ban đầu không hoàn      =  30.000
Tổng đối chiếu                   = 534.000 VND
```

“Thu ròng” ở đây là thu khách trừ hoàn khách đã thành công, không phải doanh thu kế toán, lợi nhuận hoặc số tiền nhà cung cấp thanh toán đã chuyển vào tài khoản ngân hàng. Phí cổng thanh toán và cước vận chuyển nội bộ không có dữ kiện trong bài, nên không được tự điền để tính lợi nhuận.

## 8. Lịch sử sự kiện và trạng thái hiện tại

### 8.1. Nhật ký tối thiểu có thể đối chiếu

| Mốc | Sự kiện nghiệp vụ được chấp nhận | Tham chiếu chính | Tác động một lần |
|---|---|---|---|
| `D0-01` | Chấp nhận đơn và ảnh chụp giá | `OD-2411`, `PR-1` | Chốt 5 đơn vị, tiền phải trả 957.000 |
| `D0-02` | Xác nhận giữ chỗ | Các dòng giữ của `L1/L2/L3` | Giữ `2/2/1` |
| `D0-03` | Xác nhận thu thành công | `CHG-A` | Ghi thực thu 957.000 |
| `D1-01` | Xuất giao `S1` | `SA-11`, `SA-12` | Chuyển 3 đơn vị từ giữ sang xuất |
| `D1-02` | Khách nhận `S1` | Bằng chứng giao `POD-S1` | Giao thành công 3 đơn vị |
| `D3-01` | Xuất giao `S2` | `SA-21`, `SA-22` | Chuyển 2 đơn vị từ giữ sang xuất |
| `D3-02` | Khách nhận `S2` | Bằng chứng giao `POD-S2` | Giao thành công thêm 2 đơn vị |
| `D5-01` | Cho phép trả hai đơn vị | `R1`, `RL1`, `RL2` | Giữ quyền nhận trả, chưa tăng tồn |
| `D7-01` | Nhận kiện trả | `RCV-R1` | Nhận 2 đơn vị vào chờ kiểm tra |
| `D7-02` | Kiểm tra và duyệt hoàn | `QC-R1`, `AP-R1-v1` | 1 bán lại, 1 cách ly; duyệt 423.000 |
| `D7-03` | Gửi và giữ hạn mức hoàn | `RF1` | Chiếm hạn mức 423.000 |
| `D8-01` | Đối soát hoàn thành công | Tham chiếu hoàn `PR-RF1` | Hoàn thực tế 423.000, kết thúc chờ |

Các ký hiệu `D0-01` chỉ là thứ tự trình bày của lời giải, không thay thế mã sự kiện của hệ thống. Việc chốt đơn và giữ chỗ có thể được phối hợp trong một bước xác nhận nghiệp vụ; chỉ được công bố đơn đã chấp nhận khi điều kiện giữ đủ hàng của ca đã thỏa. Không suy ra một khoảng thời gian hợp lệ để xác nhận đơn dù chưa có hàng từ cách chia dòng nhật ký.

Mỗi bản ghi sự kiện cần tối thiểu: mã sự kiện nội bộ, loại, đối tượng nguồn, phiên bản hoặc thứ tự ghi nhận cục bộ, `occurred_at`, `recorded_at`, nguồn phát, tham chiếu ngoài, khóa chống lặp và liên kết chứng từ. `occurred_at` là lúc sự việc xảy ra theo nguồn; `recorded_at` là lúc hồ sơ tiếp nhận. Hai thời điểm có thể khác nhau.

### 8.2. Bốn trục trạng thái thay vì một nhãn bao trùm

| Mốc nhìn hồ sơ | Giao hàng | Trả hàng | Thanh toán | Kho |
|---|---|---|---|---|
| Sau chấp nhận và thu | Chưa xuất | Chưa có yêu cầu | Đã thu đủ 957.000 | Giữ đủ 5 đơn vị |
| Sau `S1` được nhận | Đã giao 3/5 | Chưa có yêu cầu | Không phát sinh thu mới | Còn giữ 2 đơn vị |
| Sau `S2` được nhận | Đã giao 5/5 | Chưa có yêu cầu | Đã thu đủ | Không còn giữ |
| Sau nhận trả, chưa kiểm tra | Lịch sử vẫn giao 5/5 | Nhận 2, chờ kiểm tra | Chưa hoàn thành công | 2 đơn vị ở khu chờ |
| Sau duyệt và gửi hoàn | Lịch sử vẫn giao 5/5 | Duyệt trả một phần | Hoàn 423.000 đang chờ | 1 bán lại, 1 cách ly |
| Sau đối soát `RF1` | Lịch sử giao đủ | Hoàn tất `R1`, trả 2/5 | Hoàn một phần thành công | Tồn khả dụng tăng 1 |

Có thể hiển thị nhãn tổng hợp “Đã giao đủ, đã trả và hoàn một phần”. Nhãn đó là kết quả suy ra, không được thay thế các trường chi tiết. “Trả hoàn tất” trong bảng là hoàn tất quy trình của `R1`, không phải trả toàn bộ đơn.

### 8.3. Sơ đồ liên kết hồ sơ

```mermaid
flowchart TD
    O["OD-2411: đơn được chấp nhận"] --> L1["L1: 2 bình"]
    O --> L2["L2: 2 túi"]
    O --> L3["L3: 1 sổ"]
    L1 --> A11["SA-11: L1-U1"]
    L1 --> A21["SA-21: L1-U2"]
    L2 --> A12["SA-12: L2-U1 và L2-U2"]
    L3 --> A22["SA-22: L3-U1"]
    A11 --> S1["S1: giao 3 đơn vị"]
    A12 --> S1
    A21 --> S2["S2: giao 2 đơn vị"]
    A22 --> S2
    A12 --> RL1["RL1: trả L2-U2"]
    A21 --> RL2["RL2: trả L1-U2"]
    RL1 --> R["R1: một yêu cầu trả"]
    RL2 --> R
    R --> Q["Kiểm tra: 1 bán lại, 1 cách ly"]
    R --> AP["Duyệt hoàn 423000"]
    AP --> RF["RF1: hoàn thành công"]
    O --> PAY["CHG-A: thu 957000"]
    PAY --> RF
```

Các mũi tên thể hiện quan hệ truy vết, không khẳng định thứ tự thông điệp trên mạng hoặc giao dịch kỹ thuật giữa các hệ thống.

## 9. Mô hình dữ liệu nghiệp vụ để dựng lại được hồ sơ

### 9.1. Các nhóm dữ liệu và điều không được gộp

| Nhóm | Khóa nghiệp vụ minh họa | Dữ liệu quan trọng | Liên kết bắt buộc |
|---|---|---|---|
| Đơn được chấp nhận | `order_id` | Tiền tệ, tổng cam kết, phí giao, phiên bản giá/chính sách | Danh tính đơn ổn định |
| Dòng đơn | `order_id + line_id` | SKU/biến thể tại thời điểm chốt, SL, giá, giảm, tiền hàng | Thuộc đúng đơn |
| Phân bổ đơn vị | `unit_allocation_id` | Tiền thực trả, giảm đã dùng, SL đại diện | Dòng đơn nguồn |
| Giao hàng | `shipment_id` | Trạng thái giao, tham chiếu vận chuyển | Đơn nguồn |
| Dòng giao | `shipment_allocation_id` | Đơn vị hoặc nhóm SL, số xuất, số nhận | Hồ sơ giao và dòng đơn |
| Yêu cầu trả | `return_id` | Lý do, mốc cho phép, trạng thái quy trình | Đơn nguồn |
| Dòng trả | `return_line_id` | SL cho phép/nhận/duyệt, nguồn giao, kết quả QC | Phân bổ đơn vị và dòng giao nguồn |
| Biến động kho | `stock_movement_id` | Loại biến động, SL, kho/vùng chất lượng | Hành động nguồn duy nhất |
| Khoản thu | `payment_receipt_id` | Tham chiếu nhà cung cấp, tiền tệ, số thực thu, kết quả | Đơn nguồn và giao dịch ngoài |
| Quyết định hoàn | `refund_approval_id` | Số tiền/đơn vị được duyệt, thành phần phí | Các dòng trả hoặc quyền lợi được duyệt |
| Lệnh và kết quả hoàn | `refund_id` | Số gửi, hạn mức đang giữ, trạng thái cuối, tham chiếu ngoài | Quyết định hoàn và khoản thu nguồn |
| Nhật ký sự kiện | `event_id` | Nguồn, thời điểm, phiên bản, dữ liệu đối chiếu | Chứng từ và hành động liên quan |

Không dùng một bảng trạng thái giao để lưu cả chất lượng hàng trả. Không dùng “số tiền hoàn” duy nhất ở đầu đơn để thay cho mọi quyết định và lần gửi hoàn. Không coi danh sách thông báo là danh sách giao dịch tiền.

### 9.2. Ví dụ bản chiếu hồ sơ cuối

Đoạn JSON dưới đây là **bản chiếu rút gọn để đọc**, không phải toàn bộ lược đồ lưu trữ. Nó dựa trên các bảng nguồn đã giải ở trên. Các trường tiền giữ số nguyên đồng, và các liên kết quan trọng không bị thay bằng mô tả tự do.

```json
{
  "order_id": "OD-2411",
  "currency": "VND",
  "accepted_snapshot": {
    "pricing_version": "PR-1",
    "promotion_policy": "ORDER10-AT-ACCEPTANCE",
    "partial_return_policy": "NO_REPRICE-NO_SHIPPING_REFUND",
    "merchandise_payable": 927000,
    "shipping_payable": 30000,
    "total_payable": 957000
  },
  "shipments": [
    {
      "shipment_id": "S1",
      "delivered_units": ["L1-U1", "L2-U1", "L2-U2"],
      "proof_reference": "POD-S1"
    },
    {
      "shipment_id": "S2",
      "delivered_units": ["L1-U2", "L3-U1"],
      "proof_reference": "POD-S2"
    }
  ],
  "return": {
    "return_id": "R1",
    "receipt_reference": "RCV-R1",
    "lines": [
      {
        "return_line_id": "RL1",
        "unit_id": "L2-U2",
        "shipment_allocation_id": "SA-12",
        "received_quantity": 1,
        "refund_approved": 180000,
        "stock_disposition": "QUARANTINE"
      },
      {
        "return_line_id": "RL2",
        "unit_id": "L1-U2",
        "shipment_allocation_id": "SA-21",
        "received_quantity": 1,
        "refund_approved": 243000,
        "stock_disposition": "SELLABLE"
      }
    ]
  },
  "payment_receipts": [
    {"receipt_id": "PAY1", "provider_reference": "CHG-A", "succeeded": 957000}
  ],
  "refunds": [
    {
      "refund_id": "RF1",
      "approval_id": "AP-R1-v1",
      "payment_receipt_id": "PAY1",
      "provider_reference": "PR-RF1",
      "amount": 423000,
      "state": "SUCCEEDED"
    }
  ],
  "derived_totals": {
    "ordered_quantity": 5,
    "delivered_quantity": 5,
    "received_return_quantity": 2,
    "customer_kept_quantity": 3,
    "restocked_sellable_quantity": 1,
    "quarantined_quantity": 1,
    "refund_succeeded": 423000,
    "refund_pending_exposure": 0,
    "net_collected": 534000
  }
}
```

Các tổng suy ra chỉ đáng tin khi có thể tính lại từ chứng từ nguồn. Nếu một bản chiếu báo hoàn 423.000 nhưng chỉ truy được một dòng trả 180.000, đó là sai lệch phải điều tra, không phải lý do sửa dòng nguồn cho khớp màn hình.

### 9.3. Định danh, phiên bản và quyền sửa

- Mã dòng đơn không thay đổi chỉ vì tên sản phẩm hoặc ảnh trong danh mục thay đổi.
- Đầu đơn giữ ảnh chụp tên/biến thể và điều kiện đã chốt; không dùng liên kết tới dữ liệu hiện tại như bằng chứng duy nhất về cam kết cũ.
- Yêu cầu sửa giá hoặc số lượng sau chấp nhận phải đi qua nghiệp vụ điều chỉnh có dấu vết; không cập nhật đè mất bản chốt.
- `R1` có thể có nhiều mốc nhận/kiểm tra trong mô hình tổng quát, nhưng ca chính chỉ có một lần nhận. Không tự tạo thêm chứng từ để lấp dữ kiện còn thiếu.
- Kết quả hoàn thành công không được người dùng đổi tay thành thất bại để giải phóng hạn mức. Nếu có sai sót, cần đối soát và chứng từ điều chỉnh phù hợp.
- Phân quyền xem và sửa theo công việc: hỗ trợ cần thấy quyền lợi, kho cần số lượng và chất lượng, thanh toán cần tiền và tham chiếu. Bản xuất đối chiếu không mặc nhiên chứa toàn bộ địa chỉ, điện thoại hoặc dữ liệu thanh toán nhạy cảm.

## 10. Chống xử lý lặp, thông báo đến muộn và yêu cầu mâu thuẫn

### 10.1. Một hành động nghiệp vụ không bằng một lần nhận thông báo

| Đầu vào lặp | Cách nhận biết | Kết quả đúng |
|---|---|---|
| Khách bấm đặt đơn lại vì mất phản hồi | Cùng khóa yêu cầu đặt và cùng nội dung chuẩn hóa | Trả lại đơn/kết quả đã có, không giữ thêm 5 đơn vị |
| Cùng khóa đặt nhưng đổi số lượng | So nội dung với nội dung đã gắn khóa | Báo xung đột, không sửa ngầm đơn cũ |
| Webhook `CHG-A` thành công gửi lại | Cùng giao dịch nhà cung cấp trong đúng phạm vi tài khoản và tiền tệ | Ghi nhận đã thấy thông báo; tổng thực thu vẫn 957.000 |
| Thông báo đã giao `S1` gửi lại | Cùng tác động giao cho phân bổ `SA-11`, `SA-12` | Số giao thành công vẫn 3 cho `S1` |
| Kho gửi lại nhận kiện `RCV-R1` | Cùng chứng từ nhận và dòng nhận | Không nhận thêm hai đơn vị hoặc tăng tồn thêm |
| Khách gửi lại yêu cầu `R1` | Cùng khóa yêu cầu và cùng hai đơn vị nguồn | Trả lại cùng hồ sơ, không tạo quyền trả thứ hai |
| `RF1` được gọi lại sau mất kết nối | Cùng khóa lệnh hoàn và cùng nội dung | Truy vấn/nhận lại kết quả của cùng lần hoàn |
| Webhook `RF1` thành công gửi lại | Cùng giao dịch hoàn đã đối soát | Tổng hoàn vẫn 423.000, không tiêu thụ hạn mức lần hai |

Khóa chống lặp cần có phạm vi rõ: loại hành động, chủ thể hoặc tài khoản nguồn, định danh ổn định và nội dung cần bảo vệ. Hai giao dịch thu khác nhau cùng số tiền 957.000 đồng không thể bị gộp chỉ vì số tiền giống nhau. Nếu có hai khoản thu thật, phải lưu cả hai và mở xử lý thu thừa; ca chính không có tình huống đó.

Khóa của một thông báo riêng lẻ cũng chưa đủ nếu đối tác tạo mã thông báo mới cho cùng tác động nghiệp vụ. Hồ sơ phải chặn lặp ở cả mức giao dịch/chứng từ nguồn phù hợp. Ngược lại, không chặn mọi sự kiện của một hồ sơ giao chỉ bằng `shipment_id`, vì “đã xuất” và “đã giao” là hai tác động khác nhau.

### 10.2. Đến sai thứ tự không được làm lùi sự thật đã xác nhận

Giả sử hệ thống đã xác nhận `S2` giao thành công, sau đó nhận thông báo “đang vận chuyển” xảy ra trước đó nhưng tới muộn. Hồ sơ ghi nhận thông báo muộn để đối chiếu, nhưng bản chiếu hiện tại không lùi về “đang vận chuyển”.

Nếu thông báo giao thành công tới trước thông báo xuất kho, không tự tạo thêm một lượt xuất vô danh hoặc bỏ qua kiểm tra số lượng. Có thể giữ sự kiện ở trạng thái chờ đối chiếu, hoặc áp dụng quy tắc chuyển tiếp đã được chấp thuận để khôi phục chứng từ nguồn. Quyết định phải bảo đảm một đơn vị chỉ có một tác động xuất hợp lệ và chỉ một lần giao thành công được tính. Thời gian của hai nguồn khác nhau không tự tạo một thứ tự đáng tin cậy tuyệt đối.

Tương tự, nhận thông báo hoàn “đang xử lý” sau khi `RF1` đã thành công không làm tăng lại khoản đang chiếm hạn mức. Không được biến `succeeded = 423.000` thành `pending = 423.000` chỉ vì thông báo pending đến sau.

### 10.3. Kết quả chưa rõ không phải quyền thực hiện lại bằng mã mới

Khi gửi hoàn rồi mất phản hồi, người vận hành cần tra cứu bằng khóa lệnh và tham chiếu ngoài, giữ hạn mức, và đối soát trước khi quyết định gửi lại. Nếu tạo `RF2` với mã mới ngay lập tức, cả `RF1` lẫn `RF2` có thể thành công, khiến khách nhận gấp đôi 423.000 đồng.

Một mã yêu cầu cũ đi kèm số tiền khác cũng không phải cách hợp lệ để “sửa” lệnh chưa rõ kết quả. Phải giải quyết kết quả cũ, xác lập quyền điều chỉnh và phiên bản quyết định phù hợp trước. Nhật ký cần thể hiện ai đưa ra quyết định và dựa trên bằng chứng nào.

## 11. Bất biến đối chiếu và bộ tiêu chí nghiệm thu

### 11.1. Các bất biến của ca chính

Các công thức dưới đây được áp dụng đúng phạm vi ca: không hủy, không giao thiếu, không mất hàng và không đổi hàng thay thế. Các luồng khác cần thêm đại lượng riêng, không được ép vào cùng công thức.

```text
(1) Theo từng dòng:
    Tổng SL phân bổ giao hợp lệ <= SL đặt đã chấp nhận

(2) Theo từng phân bổ giao:
    SL giao thành công <= SL xuất hợp lệ

(3) Theo từng đơn vị nguồn:
    Tổng SL nhận trả hợp lệ <= SL đã giao có thể trả
    Quyền đang được giữ cho yêu cầu trả khác cũng phải được kiểm soát

(4) Cuối ca:
    SL đã giao lũy kế = SL khách còn giữ + SL nhận trả
                     = 3 + 2 = 5

(5) Sau khi đã phân loại hết hàng trả:
    SL nhận trả = SL nhập bán lại + SL cách ly
               = 1 + 1 = 2

(6) Tiền hàng ban đầu:
    927000 = 504000 tiền hàng còn giữ + 423000 hoàn tiền hàng

(7) Dòng tiền khách:
    957000 - 423000 = 534000
                   = 504000 tiền hàng còn giữ + 30000 phí giao

(8) Tổng giảm cấp đơn theo đơn vị = 103000
    Tổng tiền thực trả theo đơn vị = 927000

(9) Tác động thu/hoàn thành công và khoản hoàn còn giữ hạn mức
    không được tính hai lần do nhận thông báo lặp
```

Bất biến (5) sử dụng “sau khi phân loại hết”; trước kiểm tra phải có cột chờ kiểm tra. Bất biến (6) đúng vì hai đơn vị được hoàn đủ phần tiền hàng đã trả và không có điều chỉnh khác. Không lấy công thức này áp cho ca khấu trừ hợp lệ hay hoàn thêm phí mà không thêm thành phần giải thích.

### 11.2. Tiêu chí nghiệm thu có thể chạy từ dữ kiện

| Mã | Cho trước / Khi | Kết quả cần chứng minh |
|---|---|---|
| `AC01` | Giỏ như mục 2 được xác nhận hợp lệ | Tổng tiền hàng 927.000, phí giao 30.000, tổng 957.000 |
| `AC02` | Chốt mã `ORDER10` | Cơ sở 1.030.000 đủ ngưỡng; phân bổ 54.000/40.000/9.000 |
| `AC03` | Danh mục đổi giá sau chấp nhận | Giá và phân bổ của `OD-2411` không đổi |
| `AC04` | Hai khách tranh cuốn sổ khả dụng cuối | Chỉ một giữ chỗ được xác nhận; ca này `OD-2411` thắng |
| `AC05` | Khách gửi lại cùng khóa đặt, cùng nội dung | Trả cùng kết quả; chỉ một đơn và một bộ giữ `2/2/1` |
| `AC06` | Cùng khóa đặt nhưng đổi SL một dòng | Báo xung đột; không tự sửa đơn đã chấp nhận |
| `AC07` | Hai thông báo thành công của `CHG-A` | Thực thu chỉ 957.000, không phải 1.914.000 |
| `AC08` | Tạo phân bổ `S1`, `S2` | `L1` có tổng 2, `L2` tổng 2, `L3` tổng 1; không trùng đơn vị |
| `AC09` | `S1` đã giao, `S2` chưa xuất | Giao 3/5, còn giữ `L1-U2` và `L3-U1`; không báo giao đủ |
| `AC10` | Xuất `S2` sau `S1` | Không thu thêm phí giao; không trừ khả dụng lần hai cho hàng đã giữ |
| `AC11` | Nhận lại thông báo giao `S1` | Tổng giao lũy kế giữ nguyên, không cộng thêm 3 |
| `AC12` | Khách tạo `R1` với hàng từ `S1` và `S2` | Một đầu hồ sơ trả, hai dòng nguồn truy vết được |
| `AC13` | Tạo yêu cầu trả cho cùng một đơn vị đang được giữ bởi `R1` | Không cấp hai quyền trả/hoàn cho cùng số lượng |
| `AC14` | Yêu cầu trả đơn vị chưa được giao | Chặn theo ca hoặc chờ xác minh; không coi đã nhận trả |
| `AC15` | Chỉ mới cho phép khách gửi trả | Tồn khả dụng không tăng; tiền hoàn thành công vẫn bằng 0 |
| `AC16` | Nhận `RCV-R1` đủ hai đơn vị, chưa QC | Ghi 2 chờ kiểm tra; chưa cho bán lại cả hai |
| `AC17` | Kiểm tra xong như dữ kiện | Bình tăng bán được 1; túi vào cách ly 1; cả hai duyệt hoàn |
| `AC18` | Chạy tính quyền hoàn `R1` | Kết quả 423.000, không dùng giá niêm yết hay chia bình quân |
| `AC19` | Tiền phần giữ thấp hơn ngưỡng mã sau trả | Không thu hồi ưu đãi phần giữ theo chính sách ca |
| `AC20` | `RF1` đang chờ 423.000 | Còn được gửi thêm cho quyết định này bằng 0 |
| `AC21` | Mất phản hồi khi gửi `RF1` | Giữ hạn mức và tra cứu cùng lệnh; không tạo hoàn mới tùy ý |
| `AC22` | Thành công hoàn đã đối soát rồi webhook lặp | Hoàn lũy kế vẫn 423.000; pending bằng 0 |
| `AC23` | Thông báo vận chuyển/pending cũ tới muộn | Không làm lùi giao đã thành công hoặc hoàn đã thành công |
| `AC24` | Xuất hồ sơ cuối ca | Truy từ 534.000 thu ròng về 3 đơn vị giữ và 30.000 phí giao; không mất 2 đơn vị trả |

Mỗi tiêu chí cần bằng chứng ở đúng cấp: mã yêu cầu, dòng đơn, phân bổ giao, dòng trả, biến động kho hoặc giao dịch tiền. Ảnh chụp nhãn tổng hợp “Hoàn tất” không chứng minh được toàn bộ các kết quả trong bảng.

## Lỗi thường gặp và cách sửa

| Lỗi | Vì sao sai trong ca | Cách sửa hồ sơ/đặc tả |
|---|---|---|
| Ghi lại một bản đơn đầy đủ trong mỗi lần giao | Nhân số lượng và tiền cam kết | Dùng dòng giao trỏ về các phân bổ nguồn |
| Chỉ lưu `L1` có SL 2, không biết đợt nào giao món nào | Không truy được đơn vị trả từ `S2` | Lưu phân bổ `SA-11`, `SA-21` hoặc cách biểu diễn tương đương |
| Một lần giao thành công bằng một webhook | Webhook lặp làm giao thừa | Chống lặp theo tác động nghiệp vụ và chứng từ |
| Chỉ trừ kho khi nhận thông báo khách đã nhận | Giữ hàng không bảo vệ khả dụng khi nhiều người cùng mua | Xác nhận giữ chỗ, chuyển giữ sang xuất, tách sự kiện giao |
| Giao đợt đầu xong giải phóng hết giữ chỗ | Hai đơn vị đợt sau bị bán cho khách khác | Giữ theo phân bổ còn chưa xuất |
| Tạo hai return chỉ vì có hai shipment nguồn | Làm sai cách tổ chức một lần trả đã được phép gom | Một đầu `R1`, nhiều dòng nguồn |
| Yêu cầu trả bằng nhận hàng về | Tăng tồn khi hàng còn ở chỗ khách | Tách cho phép, nhận, kiểm tra và xử lý tồn |
| Hàng được hoàn tiền đều được nhập bán lại | Túi lỗi quay về kệ bán | Tách quyết định hoàn với quyết định chất lượng kho |
| Sửa SL đã giao từ 5 xuống 3 sau trả | Mất lịch sử vận chuyển và nguồn trả | Giữ giao lũy kế 5, ghi trả 2 và giữ ròng 3 |
| Hoàn theo giá hiện tại của SKU | Mất cam kết và phân bổ lúc mua | Dùng tiền thực trả của đơn vị nguồn |
| Áp lại điều kiện mã để đòi tiền phần giữ | Trái giả định đã chốt của bài | Giữ phiên bản chính sách trả một phần và phân bổ cũ |
| Cứ chưa nhận tiền là gửi thêm yêu cầu hoàn | Có thể hoàn hai lần khi kết quả cũ thành công muộn | Giữ hạn mức cho kết quả chưa rõ, đối soát cùng lệnh |
| Gộp thu, hoàn và phí nội bộ thành một số dư | Không biết khách đã trả/được hoàn thật bao nhiêu | Tách giao dịch tiền và thành phần quyền lợi |
| Cập nhật đè trạng thái theo thông báo đến cuối | Thông báo cũ làm lùi sự thật đã xác nhận | Giữ lịch sử và quy tắc áp dụng theo trạng thái/phiên bản |

Một trường tổng hợp được cập nhật thủ công có thể tạm làm các tổng bằng nhau nhưng không sửa được quan hệ nguồn sai. Khi đối chiếu lệch, quay lại giao dịch hoặc chứng từ tạo sai lệch, không sửa tiền một đơn vị không liên quan để bù.

## Bài thực hành

Các bài dưới đây **độc lập với nhau và độc lập với `OD-2411`**. Không cộng tiền hoặc số lượng giữa các bài. Với mỗi bài, ghi rõ phạm vi công thức và bằng chứng còn thiếu trước khi kết luận.

### Bài 1 — Phân bổ một đồng và trả một phần của dòng

Một dòng có 3 đơn vị, mỗi đơn vị 100.000 đồng, không có giảm trực tiếp. Giảm cấp đơn phân bổ cho riêng dòng này là 10.001 đồng. Quy tắc đã chốt: chia đều, phần dư một đồng cấp lần lượt cho các đơn vị có mã nhỏ hơn. Phí giao không có trong bài A. Đơn đã thu đủ và giao thành công 2 đơn vị `A-U1`, `A-U2` ở đợt 1, một đơn vị `A-U3` ở đợt 2. Khách chỉ trả `A-U3`; hàng nhận và duyệt hoàn đủ phần tiền đã trả.

Hãy xác định:

1. Giảm và tiền thực trả của từng đơn vị.
2. Khoản hoàn cho `A-U3` và tiền hàng khách còn giữ.
3. Vì sao không lấy tổng tiền hàng chia 3 rồi làm tròn riêng khi hoàn?
4. Nếu khách bấm gửi lại yêu cầu trả cùng khóa và cùng đơn vị, tổng số lượng trả được tính thế nào?

<details>
<summary>Đáp án gợi ý bài 1</summary>

- Mỗi đơn vị nhận phần cơ sở 3.333 đồng giảm; còn dư 2 đồng được cấp cho `A-U1`, `A-U2`.
- Giảm theo thứ tự là `3.334 / 3.334 / 3.333` đồng.
- Tiền thực trả tương ứng `96.666 / 96.666 / 96.667` đồng; tổng bằng `289.999` đồng.
- Trả `A-U3` được hoàn 96.667 đồng. Phần khách giữ là `96.666 + 96.666 = 193.332` đồng.
- Đối chiếu: `193.332 + 96.667 = 289.999`. Phân bổ tiền được giữ nguyên qua hai lần giao và một lần trả.
- Chia lại tổng cho ba rồi làm tròn tùy lần có thể làm quyền hoàn một đơn vị lệch một đồng hoặc tổng phân bổ không bằng tổng đã chốt. Chỉ dùng phân bổ đã lưu.
- Yêu cầu lặp cùng nội dung trả lại cùng hồ sơ; tổng nhận trả vẫn 1, không phải 2. Nếu chưa nhận hàng thật, số nhận vẫn 0 dù yêu cầu trả đã được tạo.

</details>

### Bài 2 — Nhận đủ hàng trả nhưng không được bán lại đủ

Đơn độc lập có 4 đơn vị cùng dòng `B1`, mỗi đơn vị thực trả 150.000 đồng. Giao đợt 1 ba đơn vị, giao đợt 2 một đơn vị; cả bốn đều đã được khách nhận. Một yêu cầu trả gom một đơn vị của đợt 1 và một đơn vị của đợt 2. Kho nhận đủ 2, kiểm tra: một đơn vị bán lại được, một đơn vị hỏng thuộc trách nhiệm nhà bán. Chính sách ca B duyệt hoàn đủ cả hai. Tiền hàng đã thu 600.000 đồng, không có phí hoặc giảm khác.

Hãy xác định số đã giao lũy kế, số khách còn giữ, số nhập bán lại, số cách ly, số hoàn được duyệt và thu ròng sau hoàn thành công. Nêu điều sai trong mô tả: “Trả hai món nên số đã giao sửa còn hai và tồn bán tăng hai”.

<details>
<summary>Đáp án gợi ý bài 2</summary>

- Đã giao lũy kế 4; đã nhận trả 2; khách còn giữ 2.
- Nhập bán lại 1, cách ly 1. Không có dữ kiện tồn đầu kỳ nên chỉ kết luận biến động tồn khả dụng tăng 1, không tự điền tổng tồn cuối.
- Hoàn được duyệt `2 × 150.000 = 300.000` đồng.
- Sau hoàn thành công: `600.000 - 300.000 = 300.000` đồng thu ròng, bằng tiền hai đơn vị khách giữ.
- Mô tả đã cho sai ở cả hai vế: lịch sử giao vẫn là 4, còn “2” là số khách giữ; tồn bán chỉ tăng 1 sau kiểm tra, không tăng theo toàn bộ số nhận trả.
- Hồ sơ cần một đầu yêu cầu trả và hai dòng nguồn trỏ về hai lần giao. Hàng hỏng được hoàn theo chính sách ca nhưng không vì thế trở thành hàng bán lại được.

</details>

### Bài 3 — Hoàn đang chờ và thông báo lặp

Đơn độc lập đã thu thành công 800.000 đồng bằng một giao dịch `C-PAY`. Một quyết định hoàn cho một phần hàng có giá trị 240.000 đồng. Lệnh `C-RF1` gửi 240.000 đồng đã được nhà cung cấp tiếp nhận nhưng chưa rõ kết quả cuối. Nhân viên đề nghị gửi `C-RF2` thêm 240.000 đồng vì khách chưa thấy tiền. Sau đó kết quả thành công của `C-RF1` tới hai lần; tiếp theo một thông báo “đang xử lý” cũ tới muộn. Không có quyền hoàn khác và không có khoản thu khác.

Hãy xác định:

1. Hạn mức còn được gửi cho quyết định hoàn khi `C-RF1` chưa rõ kết quả.
2. Có được gửi ngay `C-RF2` không? Cần làm gì thay thế?
3. Tổng hoàn thành công, pending còn chiếm hạn mức và thu ròng cuối.
4. Dư địa trên khoản thu cuối có đồng nghĩa với quyền hoàn thêm không?

<details>
<summary>Đáp án gợi ý bài 3</summary>

- Hạn mức quyết định còn `240.000 - 0 - 240.000 = 0` đồng.
- Không gửi thêm `C-RF2` trong điều kiện này. Tra cứu/đối soát `C-RF1` bằng cùng khóa và tham chiếu, giữ hạn mức tới khi có kết quả đủ tin cậy. Thời gian chờ của khách không làm mất khả năng lần hoàn cũ sẽ thành công.
- Kết quả thành công lặp chỉ tạo một tác động tiền: hoàn thành công 240.000 đồng; pending còn chiếm hạn mức bằng 0.
- Thông báo pending cũ được lưu để truy vết nhưng không làm lùi kết quả thành công hoặc giữ thêm 240.000 đồng.
- Thu ròng cuối `800.000 - 240.000 = 560.000` đồng.
- Dư địa trên khoản thu là 560.000 đồng nhưng quyền hoàn của quyết định đã dùng hết; không được hoàn thêm khi chưa có quyền lợi khác được duyệt.
- Nếu thực tế `C-RF2` đã được gửi và cũng thành công, đó là một khoản hoàn vượt quyền cần xử lý, không được xóa một giao dịch thật để che sai lệch. Tình huống đó không thuộc kết quả đúng của ca C.

</details>

### Bài 4 — Tổng hợp hồ sơ và phát hiện sai nguồn

Đơn độc lập `D-ORDER` có hai dòng: `D1` gồm 2 đơn vị, mỗi đơn vị thực trả 120.000 đồng; `D2` gồm 1 đơn vị thực trả 210.000 đồng. Không có giảm hoặc điều chỉnh khác; phí giao toàn đơn 20.000 đồng không hoàn khi trả một phần. Đã thu thành công đúng 470.000 đồng bằng `D-PAY`. `D-S1` giao `D1-U1` và `D2-U1`; `D-S2` giao `D1-U2`; tất cả đều giao thành công. `D-R1` chỉ cho phép và thực nhận `D1-U2` từ `D-S2`, đã kiểm tra đạt bán lại và duyệt hoàn đủ tiền hàng. `D-RF1` đã hoàn thành công đúng mức duyệt.

Bản chiếu do một nhóm bàn giao ghi: nguồn trả là `D-S1`; số đã giao lũy kế 2; khách còn giữ 2; tiền hoàn 120.000; thu ròng 350.000; phí giao bị ghi lại thành 40.000 vì có hai lần giao. Sau đó tới một thông báo đã giao lặp của `D-S2` và một thông báo pending cũ của `D-RF1`.

Yêu cầu đầu ra:

1. Lập bảng liên kết ba đơn vị qua dòng đơn, lần giao, nhận trả, khách còn giữ và kết quả kho.
2. Chỉ ra từng trường sai trong bản chiếu và giá trị đúng; không sửa giao dịch tiền thật để ép khớp trường phí sai.
3. Đối chiếu tiền hàng ban đầu, tiền hàng còn giữ, phí giao, tiền hoàn và thu ròng.
4. Viết hai tiêu chí Cho trước–Khi–Thì xử lý hai thông báo đến sau; nêu chứng từ dùng làm bằng chứng.

<details>
<summary>Đáp án gợi ý bài 4</summary>

| Đơn vị | Lần giao nguồn | Nhận trong `D-R1` | Khách còn giữ | Kết quả kho sau kiểm tra |
|---|---|---|---|---|
| `D1-U1` | `D-S1` | Không | Có | Không nhận trả |
| `D1-U2` | `D-S2` | Có | Không | Nhập bán lại 1 |
| `D2-U1` | `D-S1` | Không | Có | Không nhận trả |

- Nguồn trả đúng là `D-S2`, vì `D1-U2` được phân bổ và giao ở lần này. Phải sửa liên kết nguồn dựa trên chứng từ, không chỉ thay câu mô tả để che mâu thuẫn.
- Đã giao lũy kế đúng là 3, không phải 2; nhận trả là 1 và khách còn giữ 2. Số 2 trong bản chiếu không sai khi dùng cho chỉ tiêu khách giữ, nhưng sai nếu dùng thay lịch sử giao.
- Phí giao đúng là 20.000 đồng cho toàn đơn, không phải 40.000. Đối chiếu: tiền hàng ban đầu `2 × 120.000 + 210.000 = 450.000`; tổng thu `450.000 + 20.000 = 470.000`; hoàn 120.000; tiền hàng giữ `120.000 + 210.000 = 330.000`; thu ròng `470.000 - 120.000 = 350.000 = 330.000 + 20.000`. Các trường hoàn và thu ròng đã cho là đúng.
- Với thông báo giao lặp: **Cho trước** chứng từ giao thành công `D-S2` đã tính 1 đơn vị; **Khi** nhận lại cùng tác động giao; **Thì** lưu dấu tiếp nhận nhưng tổng giao vẫn 3 và không xuất kho thêm. Bằng chứng là phân bổ `D1-U2` cùng giao dịch xuất/giao nguồn, không chỉ mã thông báo.
- Với pending đến muộn: **Cho trước** `D-RF1` đã đối soát thành công 120.000; **Khi** nhận trạng thái pending xảy ra trước đó; **Thì** hoàn thành công vẫn 120.000, pending còn chiếm hạn mức bằng 0 và thu ròng vẫn 350.000. Kết quả đối soát gắn `D-RF1` và `D-PAY` chứng minh sự thật tiền; thứ tự nhận thông báo không thay thế bằng chứng ấy.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao mã đơn vị phân bổ logic không đồng nghĩa với số sê-ri của món hàng vật lý?
2. Vì sao nhận trả hai đơn vị không có nghĩa tồn khả dụng bán phải tăng hai?
3. Một dòng đơn xuất hiện trong hai lần giao có nhất thiết là giao trùng không? Điều kiện nào phân biệt?
4. Tại sao dư địa trên khoản thu lớn hơn 0 vẫn chưa đủ để phê duyệt một khoản hoàn mới?
5. Điều gì xảy ra với tính đối chiếu nếu sửa số đã giao từ 5 xuống 3 sau khi nhận trả hai món?
6. Khóa của từng thông báo đã đủ chống thu/hoàn lặp chưa? Vì sao cần giữ tham chiếu giao dịch nguồn?
7. Vì sao giá hiện tại trong danh mục không quyết định tiền hoàn của đơn cũ?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–7</summary>

1. Mã logic đại diện cho phần số lượng và quyền tiền trong hồ sơ đơn, không chứng minh món vật lý đã được đánh dấu riêng. Với hàng đồng nhất, cần chứng từ và quy tắc gán nguồn nhất quán để không dùng cùng một quyền trả hai lần.
2. Nhận trả chỉ xác nhận hàng đã về; chất lượng còn cần kiểm tra. Hàng có thể chờ kiểm tra, cách ly hoặc được bán lại; chỉ phần đủ điều kiện bán lại mới tăng khả dụng, dù các phần khác có thể vẫn được hoàn theo chính sách.
3. Không. Nếu hai lần giao dùng các phân bổ không trùng nhau và tổng lượng hợp lệ không vượt lượng đã chấp nhận, đó là giao tách. Giao trùng xuất hiện khi cùng đơn vị hoặc cùng quyền số lượng được tính xuất/giao thêm lần nữa.
4. Dư địa trên khoản thu là trần dòng tiền, không phải chứng cứ phát sinh quyền lợi. Còn phải có quyết định hoàn hợp lệ, lượng hàng hoặc thành phần được duyệt và hạn mức chưa bị các lệnh đang chờ sử dụng.
5. Hồ sơ sẽ mất sự thật khách từng nhận đủ 5 và không còn mẫu số đúng để truy nguồn trả. Phải giữ giao lũy kế 5, nhận trả 2 và khách giữ 3 như ba chỉ tiêu khác nhau.
6. Chưa đủ nếu đối tác phát thông báo mới cho cùng giao dịch. Tham chiếu giao dịch cùng phạm vi tài khoản và tác động nghiệp vụ giúp nhận ra chỉ một khoản thu/hoàn thật; hai giao dịch thật khác nhau không được gộp chỉ vì trùng tiền.
7. Tiền hoàn dựa trên cam kết và phân bổ tiền thực trả đã chốt, cộng chính sách trả áp dụng cho đơn. Giá hiện tại mô tả một giao dịch tiềm năng khác; dùng nó sẽ làm mất hoặc tăng sai quyền lợi của khách ở giao dịch cũ.

</details>

## Checklist nghiệm thu

- [ ] Đối chiếu đúng 5 đơn vị nguồn và tổng tiền hàng 927.000 đồng của `OD-2411` từ phân bổ đã chốt.
- [ ] Chứng minh tổng giảm cấp đơn bằng 103.000 đồng và không phân bổ lại khi tách giao hoặc trả một phần.
- [ ] Giữ một phí giao 30.000 đồng cho toàn đơn; tổng thu cam kết là 957.000 đồng, không nhân phí theo số lần giao.
- [ ] Truy `S1` và `S2` về các đơn vị không trùng; tổng giao theo từng dòng không vượt lượng đặt đã chấp nhận.
- [ ] Giữ đúng hàng chưa xuất sau `S1`; cuốn sổ cuối chỉ có một quyền giữ chỗ thắng và yêu cầu đặt lặp không giữ thêm.
- [ ] Liên kết hai dòng của `R1` về `L2-U2` ở `S1` và `L1-U2` ở `S2`; không cấp trùng quyền nhận trả.
- [ ] Tách cho phép trả, nhận thực tế, duyệt hoàn và nhập bán lại; kết quả kho đúng là 1 bán lại và 1 cách ly.
- [ ] Giữ lịch sử đã giao 5, nhận trả 2 và khách giữ 3; không cập nhật đè một số để thay ba chỉ tiêu.
- [ ] Tính hoàn 423.000 đồng từ tiền thực trả từng đơn vị; không xét lại mã hoặc dùng giá danh mục hiện tại trong chính sách ca.
- [ ] Khi `RF1` chờ, giữ hạn mức 423.000 đồng và chặn lệnh mới vượt quyền; khi thành công, pending bằng 0.
- [ ] Gửi lặp và thông báo cũ tới muộn không tăng thu/hoàn, xuất/giao, nhận trả hoặc làm lùi sự thật đã xác nhận.
- [ ] Đối chiếu thu ròng 534.000 đồng với hàng giữ 504.000 đồng cộng phí 30.000 đồng; bản xuất chỉ chứa thông tin cần cho vai trò người xem.

## Bản bàn giao cuối của ca chính

Một bản bàn giao ngắn vẫn phải đủ chỉ đường về chứng từ. Với `OD-2411`, có thể ghi:

> Đơn được chấp nhận gồm 5 đơn vị, tiền hàng 927.000 đồng và phí giao 30.000 đồng; một khoản thu `CHG-A` thành công 957.000 đồng. Hai lần giao `S1`, `S2` đã giao đủ 5 đơn vị. Yêu cầu trả `R1` nhận `L2-U2` từ `S1` và `L1-U2` từ `S2`, tổng 2 đơn vị; bình được nhập bán lại, túi lỗi cách ly. Quyết định `AP-R1-v1` duyệt hoàn 423.000 đồng theo tiền thực trả của hai đơn vị, không hoàn phí giao và không xét lại ưu đãi phần giữ. Lệnh `RF1` đã hoàn thành công 423.000 đồng, không còn khoản hoàn đang chờ. Khách còn giữ 3 đơn vị trị giá 504.000 đồng; cộng phí giao không hoàn 30.000 đồng bằng thu ròng 534.000 đồng. Các thông báo lặp không làm tăng số giao, số nhận trả hoặc số tiền.

Đằng sau bản tóm tắt phải truy được các bảng nguồn, phân bổ và nhật ký, không chỉ có câu chữ. Dấu hiệu một hồ sơ dựng đúng là người đọc có thể đi theo hai hướng:

- **Từ một đơn vị hàng:** đã đặt ở dòng nào → được giữ và giao ở đâu → có trả không → kiểm tra ra sao → dùng quyền hoàn bao nhiêu.
- **Từ một đồng tiền hoàn:** thuộc giao dịch hoàn nào → dựa trên quyết định nào → từ dòng trả và đơn vị nào → tiền thực trả đã chốt của đơn vị ấy là bao nhiêu.

Hai lần giao không nhân đôi đơn, một lần trả không xóa lịch sử giao, và một thông báo gửi lại không được tạo thêm hàng hoặc tiền. Đó là nền tảng để hồ sơ đơn hàng hỗ trợ được cả vận hành lẫn nghiệm thu các tình huống thương mại điện tử thực tế.

## Tài liệu tham khảo

- [Shopify Admin GraphQL — Return](https://shopify.dev/docs/api/admin-graphql/latest/objects/Return): Tra cấu trúc một hồ sơ trả liên kết với đơn, nhiều dòng trả, trạng thái và các hồ sơ xử lý liên quan; dùng để đối chiếu cách tách đầu hồ sơ với dòng nguồn.
- [Stripe — Refund and cancel payments](https://docs.stripe.com/refunds): Tra hoàn một phần, giới hạn tổng hoàn trên khoản thu và các kết quả hoàn, trong đó có tình trạng chờ. Chính sách ưu đãi và hoàn phí của bài vẫn là giả định ca, không suy từ nhà cung cấp.
- [Stripe API — Idempotent requests](https://docs.stripe.com/api/idempotent_requests): Tra vai trò khóa chống lặp, nội dung yêu cầu và phạm vi bảo vệ khi gửi lại sau lỗi kết nối. Không dùng thời hạn lưu khóa của nhà cung cấp thay cho lịch sử chứng từ và kiểm soát quyền hoàn của nhà bán.
