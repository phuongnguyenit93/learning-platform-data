# Tổng hợp trạng thái đơn khi chỉ một phần hàng đã được giao

> Trạng thái đơn cần cho biết phần nhu cầu nào đã được thực hiện, phần nào còn mở và ai phải xử lý tiếp. Một kiện có bằng chứng giao chỉ xác nhận phạm vi của kiện đó; không được kéo các dòng hàng, kiện hoặc vận đơn khác sang cùng kết quả.

## Mục tiêu học tập

- Phân biệt phạm vi công nhận của đơn, dòng đơn, kiện, vận đơn và chi tiết lần giao.
- Tính lượng đã giao, lượng hủy và nghĩa vụ còn mở theo phiên bản nhu cầu cùng đơn vị tính.
- Thiết kế bảng tổng hợp giữ riêng phần đã xác minh, phần tranh chấp và người xử lý tiếp.
- Kiểm chứng tác động của POD trùng, tải muộn, đổi nhãn hoặc giao thay mà không cộng kép lượng hàng.
- Đối chiếu COD thực thu với khoản đến kỳ nộp mà không dùng tiền để suy kết quả giao đủ.

## Bối cảnh và phạm vi

Một đơn hàng có thể được xuất từ hai kho, đóng thành nhiều kiện, giao qua nhiều đối tác và kết thúc bằng một tổ hợp: một phần khách đã nhận, một phần còn đi, một phần trả về và một phần được chấp thuận hủy. Nếu màn hình chỉ hiện “đã giao” sau bản tin thành công đầu tiên, bộ phận vận hành dễ ngừng theo dõi phần còn thiếu. Ngược lại, nếu chỉ lấy trạng thái xấu nhất làm trạng thái đơn, người dùng có thể không thấy phần hàng đã được nhận và khoản COD đã phát sinh.

Bài học xây dựng một cách tổng hợp theo **dòng đơn và lượng hàng đúng phạm vi**, kèm bằng chứng và thời điểm chốt. Đây là mô hình nghiệp vụ minh họa, không phải bộ trạng thái bắt buộc của mọi doanh nghiệp. Mọi mã, số tiền và chính sách trong ví dụ đều là giả định; phí dịch vụ, thuế và giảm giá không phát sinh trừ khi được nêu rõ.

## 1. Phạm vi đơn khác với phạm vi kiện và vận đơn

Trước khi tổng hợp, cần xác định bốn đối tượng:

| Đối tượng | Đại diện cho điều gì? | Có thể kết luận từ một kết quả của đối tượng này? |
| --- | --- | --- |
| Đơn hàng | Yêu cầu thương mại gồm các dòng, lượng và điều kiện đã chấp thuận | Phải đối chiếu từng dòng; không suy từ một vận đơn đại diện |
| Kiện hàng | Đơn vị vật lý được đóng gói, nhận giữ và bàn giao | Kết quả của đúng kiện; phạm vi nội dung còn phụ thuộc bản kê và mức kiểm |
| Vận đơn | Phạm vi dịch vụ vận chuyển liên kết với một hoặc nhiều kiện | Kết quả của tập kiện thuộc phạm vi đó, không mặc nhiên bao phủ toàn đơn |
| Lần giao | Một lần thực hiện có định danh, người thực hiện và phạm vi kiện | Kết quả từng chi tiết của lần giao, không đồng nghĩa đã giao mọi kiện được dự kiến |

Ví dụ, đơn có dòng A gồm 10 chiếc, đóng thành hai kiện: một kiện chứa 9 chiếc và một kiện chứa 1 chiếc. Một trong hai kiện được nhận không luôn có nghĩa đã thực hiện 50% dòng A. Nếu kiện thứ nhất được nhận, lượng tương ứng là 9 chiếc; nếu kiện thứ hai được nhận, lượng tương ứng là 1 chiếc.

Tương tự, “hai trong ba vận đơn đã giao” là chỉ báo về hồ sơ vận chuyển. Nó không trả lời khách đã nhận đủ loại hàng nào, còn thiếu lượng gì, hay vận đơn thứ ba có phải nhãn thay cho cùng phần hàng hay không.

**Đơn được tổng hợp qua quan hệ với lượng của từng dòng, không qua một chuỗi đếm số bản tin thành công.** Các số đếm kiện và vận đơn vẫn hữu ích cho vận hành, nhưng phải mang đúng nhãn và không thay thế số lượng thực hiện đơn.

## 2. Chốt mẫu số: đang so với nhu cầu nào?

### 2.1. Giữ yêu cầu ban đầu và các thay đổi đã chấp thuận

Một dòng đơn tối thiểu cần có:

- Mã dòng và mã hàng.
- Lượng ban đầu cùng đơn vị tính.
- Lượng bổ sung đã được chấp thuận, nếu có.
- Lượng được chấp thuận hủy hoặc miễn thực hiện, kèm phiên bản và phạm vi.
- Lượng tương ứng với kết quả giao đã được chấp nhận.
- Lượng vẫn cần một quyết định hoặc hành động tiếp theo.

Không giảm lượng phải thực hiện chỉ vì kho hết hàng, đối tác báo không giao được hoặc hàng đang hoàn. Các sự kiện đó phản ánh khả năng hoặc kết quả vận hành; thay đổi nghĩa vụ của đơn cần căn cứ riêng.

Trong mô hình minh họa, có thể viết:

```text
Nhu cầu hiệu lực của dòng
= Lượng ban đầu
+ Lượng bổ sung được chấp thuận
- Lượng hủy/miễn thực hiện được chấp thuận

Lượng còn mở
= Nhu cầu hiệu lực
- Lượng đang được công nhận là đã thực hiện
```

Hai phép tính chỉ có nghĩa khi cùng mã hàng, đơn vị tính, phạm vi phiên bản và quy tắc công nhận. Chúng không cho phép lấy số âm rồi tự ép về 0. Nếu lượng đã công nhận vượt nhu cầu hiệu lực, phải mở sai lệch để kiểm tra giao thừa, ghi nhận trùng, thay đổi đơn sai hoặc nhầm liên kết.

### 2.2. Không sửa mẫu số để biến giao thiếu thành giao đủ

Giả sử đơn ban đầu cần 5 chiếc, mới giao được 3 chiếc. Sau đó người có quyền chấp thuận hủy 2 chiếc còn lại. Hồ sơ có thể đủ điều kiện đóng theo chính sách vì không còn nghĩa vụ mở, nhưng kết quả vẫn phải cho thấy:

- 3 chiếc đã giao.
- 2 chiếc đã được chấp thuận hủy.
- Đơn kết thúc với kết quả hỗn hợp.

Không nên xóa lượng ban đầu rồi trình bày như thể đơn chỉ từng có 3 chiếc và đã giao đầy đủ từ đầu. Nếu cần một chỉ số “hoàn tất theo nhu cầu hiệu lực”, phải hiển thị chỉ số đó bên cạnh kết quả giao/hủy, có tên và định nghĩa rõ.

Với báo cáo lịch sử, thay đổi được chấp thuận hôm nay không tự sửa lại việc ngày hôm qua còn hai chiếc chưa có quyết định. Cần lưu cả hiệu lực nghiệp vụ lẫn thời điểm hệ thống biết đến căn cứ thay đổi.

### 2.3. Phân biệt giao lần đầu, trả hàng và thực hiện lại

Một kiện từng giao thành công rồi được khách trả lại không làm sự kiện giao ban đầu biến mất. Tùy bài toán cần theo dõi riêng:

| Đại lượng | Ý nghĩa |
| --- | --- |
| Đã giao lũy kế | Phần hàng từng có kết quả giao được chấp nhận |
| Đã nhận lại | Phần hàng đã được xác nhận thu hồi hoặc nhận hoàn sau đó |
| Kết quả thực hiện hiện hành | Phần lượng đang được công nhận theo chính sách hiện tại |
| Nghĩa vụ thực hiện lại | Phần cần giao thay hoặc giao bổ sung đã được duyệt |
| Hoàn tiền/điều chỉnh tiền | Quyết định tài chính liên quan; không suy tự động từ việc hàng đã về |

Khi giao lại hàng thay thế, phải chỉ rõ phần nghĩa vụ mà kiện thay thế thực hiện. Không cộng cả kiện cũ và kiện thay thế như hai phần nhu cầu độc lập. Việc khách trả một món sau khi đã nhận cũng khác với việc từ chối nhận kiện tại lần giao; cả bằng chứng lẫn quy tắc công nhận đều cần được xác định.

## 3. Theo dõi từ dòng đơn đến phần hàng được giao

### 3.1. Bảng liên kết đủ để truy ngược kết quả

Tên trường có thể thay đổi theo hệ thống, nhưng thông tin cần thiết gồm:

| Nhóm thông tin | Nội dung tối thiểu | Câu hỏi cần trả lời |
| --- | --- | --- |
| Dòng đơn | Đơn, dòng, mã hàng, lượng, đơn vị, phiên bản nhu cầu | Đang thực hiện yêu cầu nào? |
| Phân bổ thực hiện | Phần dòng, kho nguồn, lượng và trạng thái phân bổ | Lượng nào thuộc lần xuất nào? |
| Nội dung kiện | Mã kiện, phiên bản bản kê, phần dòng và lượng | Kiện đang mang phần nhu cầu nào? |
| Phạm vi vận đơn | Vận đơn, đối tác, tập kiện và thời gian hiệu lực | Dịch vụ nào vận chuyển phần hàng đó? |
| Chi tiết lần giao | Lần giao, kiện, kết quả, lý do và bằng chứng | Kết quả nào được thực hiện trong lượt nào? |
| Công nhận thực hiện | Phạm vi dòng/lượng được công nhận, căn cứ và người/quy tắc chấp thuận | Bao nhiêu lượng được đưa vào tổng hợp? |
| Ngoại lệ | Phần lượng, nơi giữ hàng, người xử lý, bước tiếp | Phần chưa đủ căn cứ đang chờ ai? |

Đối với dịch vụ chỉ cho phép nhận nguyên kiện, một POD hợp lệ của kiện có thể được dùng để công nhận các lượng trong bản kê đã chốt, theo chính sách của đơn. Tuy nhiên, đó không mặc nhiên là bằng chứng người giao đã mở và đếm từng món.

Nếu nội dung kiện đang tranh chấp, bản kê không có hiệu lực hoặc không nối được với đúng dòng, phải hiển thị rõ giới hạn bằng chứng. Có thể xác nhận khách đã nhận kiện nhưng vẫn giữ phần lượng thực hiện đơn ở trạng thái chờ xác minh. Không tự điền đủ lượng chỉ để hoàn thành phép cộng.

### 3.2. Một phần hàng chỉ được tính một lần

Các quan hệ thực hiện cần ngăn những tình huống sau:

- Cùng kiện được gắn vào hai vận đơn đang hiệu lực và bị cộng hai lần.
- Nhãn mới làm phát sinh một kiện logic thứ hai dù vật lý không đổi.
- Một bản tin POD được gửi lại tạo thêm kết quả công nhận.
- Kiện gốc đã tách vẫn còn toàn bộ lượng trong tổng hợp cùng các kiện con.
- Kiện thay thế được cộng thêm nhưng phần nghĩa vụ cũ chưa được đóng hoặc liên kết.
- Một đơn vị tính “thùng” được cộng trực tiếp với “chiếc”.

Khi tách hoặc gộp kiện, giữ được đường dẫn nguồn–đích và lượng theo từng dòng. Một thao tác chia một kiện 6 chiếc thành hai kiện 4 và 2 chiếc vẫn chỉ phủ 6 chiếc. Nhận kiện 4 chiếc thì công nhận tối đa phần lượng hợp lệ của kiện đó, không đồng thời công nhận thêm 6 chiếc của kiện nguồn.

Không dùng mã vận đơn làm khóa duy nhất để nhận diện phần hàng. Đối tác có thể đổi nhãn hoặc tách hồ sơ, trong khi phần nhu cầu của đơn vẫn giữ nguyên.

## 4. Quy tắc tổng hợp từ bằng chứng lên trạng thái đơn

### 4.1. Kiểm phạm vi trước, tổng hợp sau

Một chuỗi xử lý nghiệp vụ hợp lý là:

1. Xác định đơn và phiên bản nhu cầu đang xét.
2. Xác định kiện, chi tiết lần giao và phần dòng có liên quan.
3. Kiểm tra bằng chứng có đủ để chấp nhận kết quả không.
4. Xác định lượng được công nhận, không vượt phạm vi bằng chứng.
5. Khử tác động trùng và giải quyết liên kết thay thế/tách gộp.
6. Tính lại từng dòng, phần lượng còn mở và ngoại lệ.
7. Suy ra nhãn tổng hợp, giữ các kết quả hỗn hợp và phần việc tiếp theo.

Ví dụ “khách đã nhận một kiện” chưa đủ nếu không biết kiện nào. “Đã giao vận đơn” chưa đủ để phân bổ lượng nếu vận đơn gồm ba kiện nhưng POD chỉ xác nhận một kiện. Khi còn thiếu căn cứ, trạng thái cần phản ánh **chưa xác minh đủ phạm vi**, không tự chọn một lượng thuận tiện.

### 4.2. Trạng thái dòng nên có lượng đi kèm

Một tập nhãn minh họa:

| Điều kiện của dòng tại mốc chốt | Nhãn kết quả giao gợi ý | Thông tin phải giữ |
| --- | --- | --- |
| Chưa có lượng giao được công nhận | Chưa ghi nhận giao | Lượng đang xử lý, lý do chờ hoặc quyết định hủy |
| Có lượng giao nhưng còn nghĩa vụ mở | Đã giao một phần | Lượng giao, lượng còn mở, nơi xử lý tiếp |
| Toàn bộ nhu cầu được thực hiện bằng giao, không có kết quả hỗn hợp | Đã giao đủ | Bằng chứng bao phủ toàn bộ lượng và phiên bản |
| Có giao cùng hủy/miễn thực hiện đã duyệt, không còn nghĩa vụ mở | Kết thúc hỗn hợp | Giữ riêng lượng giao và lượng hủy |
| Kết quả đang có xung đột hoặc thiếu căn cứ trọng yếu | Cần xác minh | Phần lượng bị ảnh hưởng, không che phần đã chắc chắn |

Các nhãn trên không thay thế các chiều như nhận giữ, trả hàng, COD hoặc tranh chấp. Một dòng có thể đã có 3/5 chiếc được công nhận nhưng vẫn có tranh chấp về một trong ba chiếc; giao diện cần cho người dùng thấy phạm vi bị ảnh hưởng.

### 4.3. Tổng hợp đơn từ kết quả các dòng

Có thể dùng bảng quyết định theo thứ tự, thay vì lấy “trạng thái lớn nhất” trong danh sách:

| Điều kiện | Kết quả tổng hợp đơn |
| --- | --- |
| Không xác định được phiên bản hoặc quan hệ lượng, ảnh hưởng kết luận toàn đơn | Chưa đủ căn cứ tổng hợp; giữ các kết quả chi tiết đã xác minh |
| Chưa có phần giao nào được công nhận, còn nghĩa vụ mở | Chưa ghi nhận giao; kèm tiến độ xử lý |
| Có phần giao được công nhận và còn ít nhất một phần nghĩa vụ mở | Đã giao một phần |
| Không còn nghĩa vụ mở, toàn bộ yêu cầu thuộc phạm vi được kết thúc bằng giao | Đã giao đủ theo phiên bản đã chọn |
| Không còn nghĩa vụ mở, kết quả gồm giao và hủy/miễn thực hiện được chấp thuận | Kết thúc hỗn hợp |
| Toàn bộ yêu cầu được hủy hợp lệ, không phát sinh giao | Kết thúc không giao, lý do hủy được ghi rõ |

Cần quy định việc “có tranh chấp” được biểu diễn bằng cờ riêng hay bằng nhãn ưu tiên. Không dùng nhãn “cần xác minh” để xóa sạch thông tin phần hàng đã chắc chắn giao. Một màn hình tốt có thể hiện: **Đã giao một phần · 1 phần lượng đang xác minh**.

Nếu một kiện không giao được nhưng chưa có quyết định tiếp, đơn vẫn có nghĩa vụ mở. Việc không còn chuyến đang chạy không phải điều kiện đủ để đóng đơn.

## 5. Luồng tổng hợp và những chỗ phải dừng

```mermaid
flowchart TD
    A["Chọn đơn, phiên bản và mốc chốt"] --> B["Đọc lượng yêu cầu của từng dòng"]
    B --> C["Nối phần dòng với kiện và lần giao"]
    C --> D["Kiểm bằng chứng đúng phạm vi"]
    D --> E{"Đủ căn cứ công nhận lượng?"}
    E -->|Chưa| F["Giữ phần chưa xác minh và giao người xử lý"]
    E -->|Đủ| G["Khử trùng và kiểm liên kết nguồn thay thế"]
    G --> H["Tính lượng đã giao và lượng còn mở theo dòng"]
    F --> H
    H --> I{"Còn nghĩa vụ mở?"}
    I -->|Có| J["Hiện giao một phần hoặc chưa giao"]
    I -->|Không| K["Phân biệt giao đủ với kết thúc hỗn hợp"]
    J --> L["Đối chiếu COD và bước xử lý riêng"]
    K --> L
```

“Dừng” ở bước kiểm căn cứ không có nghĩa bỏ qua sự kiện. Bản quét hoặc POD vẫn được lưu ở trạng thái tiếp nhận phù hợp, gắn lý do chưa áp dụng. Chỉ phần kết luận chưa được phép mới bị giữ lại.

Trạng thái đơn không nên được lưu thủ công như một nhãn tách rời các dòng. Nếu nghiệp vụ cho phép hiệu chỉnh bằng người có quyền, cần lưu phạm vi hiệu chỉnh, lý do, bằng chứng, kết quả trước/sau và yêu cầu tính lại. Một thao tác chọn “đã giao” không thể thay cho việc giải quyết lượng thiếu.

## 6. Ví dụ hoàn chỉnh: hai dòng, bốn kiện và kết quả hỗn hợp

### 6.1. Dữ kiện và chính sách đã chốt

Đơn `DH-8401` có yêu cầu ban đầu:

| Dòng | Mã hàng | Lượng ban đầu | Giá tính COD mỗi chiếc |
| --- | --- | ---: | ---: |
| `L-A` | A | 6 chiếc | 100.000 đồng |
| `L-B` | B | 3 chiếc | 250.000 đồng |

Trước khi đóng gói, khách và người có quyền đã chấp thuận hủy 1 chiếc A, tạo phiên bản `DH-v2`. Nhu cầu hiệu lực để triển khai là **5 chiếc A và 3 chiếc B**, tổng COD kế hoạch **1.250.000 đồng**.

Dịch vụ giả định cho phép nhận từng kiện nhưng không mở kiện để nhận lẻ món trong một kiện. Bản kê đóng gói đã được chốt và chưa có tranh chấp. Mỗi kiện có POD riêng; COD chỉ thu cho kiện được khách chấp nhận. Phí giao hàng không nằm trong COD.

| Kiện | Kho xuất | Nội dung theo bản kê | Vận đơn | COD của kiện |
| --- | --- | --- | --- | ---: |
| `K-01` | `WH-N` | 3 chiếc A | `VD-N1` | 300.000 đồng |
| `K-02` | `WH-N` | 2 chiếc A | `VD-N1` | 200.000 đồng |
| `K-03` | `WH-S` | 1 chiếc B | `VD-S1` | 250.000 đồng |
| `K-04` | `WH-S` | 2 chiếc B | `VD-S2` | 500.000 đồng |

Kiểm bảo toàn: `3 + 2 = 5` chiếc A; `1 + 2 = 3` chiếc B; `300.000 + 200.000 + 250.000 + 500.000 = 1.250.000` đồng. Việc có ba vận đơn không làm đơn có ba phần lượng bằng nhau.

### 6.2. Nhật ký rút gọn

D1–D4 là các ngày tương đối của tình huống, không phải lịch dịch vụ có thật. Sự kiện chỉ được công nhận sau khi qua kiểm tra nêu trong bảng. Hai khoản thu ngày D1 đến kỳ nộp lúc 16:00 D1; khoản thu của K-02 đến kỳ nộp lúc 17:00 D2. Các bảng kê trong ví dụ được đối chiếu theo đúng phạm vi và kỳ đó.

| Mốc | Sự việc, bằng chứng | Kết luận được phép |
| --- | --- | --- |
| D1, 09:00 | Các bên nhận giữ xác nhận đủ bốn kiện theo bảng kê | Hàng đã vào các phạm vi vận chuyển; chưa có phần giao cho khách |
| D1, 10:00 | `LG-01`: khách nhận `K-01`, POD `P-01`, thu `THU-01 = 300.000` | Công nhận 3 chiếc A; có khoản thực thu 300.000 |
| D1, 10:15 | `LG-02`: khách nhận `K-03`, POD `P-03`, thu `THU-03 = 250.000`; thiết bị đang mất mạng | Chưa hiện kết quả ở máy chủ trước khi nhận và xác minh dữ liệu |
| D1, 10:40 | Máy chủ nhận và chấp nhận sự kiện giao `K-03` | Công nhận thêm 1 chiếc B; giữ thời điểm xảy ra 10:15 |
| D1, 10:45 | Thiết bị gửi lại cùng sự kiện `EV-G03` của `K-03` | Lưu dấu vết tiếp nhận; không cộng thêm lượng hoặc tiền |
| D1, 11:00 | `LG-03`: `K-02` chưa giao vì khách vắng | Hai chiếc A của `K-02` vẫn còn mở; lượt này không tạo lượng đã giao |
| D1, 16:00 | Quỹ xác nhận nhận 540.000 từ hai khoản đã thu tổng 550.000 | Có chênh lệch nộp 10.000; không kết luận thiếu 710.000 so với kế hoạch cả đơn |
| D2, 12:00 | `LG-04`: giao lại `K-02`, POD `P-02`, thu 200.000 | Dòng A đủ 5 chiếc theo `DH-v2`; dòng B vẫn thiếu 2 chiếc |
| D2, 13:00 | Bản tin “đang giao `K-02`” xảy ra trước 12:00 mới tới | Bổ sung lịch sử sau kiểm tra; không hạ kết quả đã giao |
| D2, 15:00 | `LG-05`: khách từ chối nguyên `K-04`, không thu tiền; chủ hàng duyệt luồng hoàn | Hai chiếc B chưa được giao; chưa ghi đã nhận hoàn |
| D2, 17:00 | Nộp đủ khoản 200.000 của `K-02` | Tổng nộp 740.000, tổng thu 750.000; chênh lệch vẫn 10.000 |
| D3 | Kho nguồn xác nhận nhận lại `K-04` theo chứng từ hoàn | Hai chiếc B đã trở về kho; nghĩa vụ đơn vẫn chờ quyết định |
| D4 | Khách chấp thuận hủy 2 chiếc B còn lại; người có quyền duyệt `DH-v3`, không giao thay | Không còn nghĩa vụ mở; đơn kết thúc hỗn hợp giao/hủy |
| D4, sau đó | Quỹ nhận bổ sung 10.000, đối chiếu đúng khoản chênh | Tổng nộp 750.000 khớp thực thu; việc chuyển trả chủ hàng vẫn là mốc riêng |

Ở D1, không được lấy một vận đơn hoàn tất `VD-S1` làm lý do đóng cả đơn. Ở D3, cả bốn kiện đều có kết quả vật lý đã xác định, nhưng đơn vẫn chưa có quyết định cho hai chiếc B chưa được khách nhận.

### 6.3. Bảng kết quả theo từng mốc

| Mốc chốt sau khi xác minh | Dòng A | Dòng B | Trạng thái/việc còn mở của đơn |
| --- | --- | --- | --- |
| D1, 10:30 | 3/5 chiếc được công nhận | Chưa ghi nhận giao trên máy chủ | Đã giao một phần; chờ dữ liệu `K-03`, xử lý A còn 2 và B còn 3 theo thông tin đang biết |
| D1, 11:10 | 3/5 | 1/3 | Đã giao một phần; còn A 2, B 2 |
| D2, 17:10 | 5/5 | 1/3 | Đã giao một phần; B 2 đang luồng hoàn, không có COD thực thu từ phần này |
| D3, sau nhận hoàn | 5/5 | 1/3 | Đã giao một phần; B 2 đã về kho, chờ quyết định thực hiện lại hay hủy |
| D4, sau `DH-v3` | Giao 5, hủy 1 so với ban đầu | Giao 1, hủy 2 so với ban đầu | Kết thúc hỗn hợp; không còn nghĩa vụ giao mở theo quyết định đã duyệt |

Dòng D1 lúc 10:30 mô tả **những gì hệ thống có đủ căn cứ ở mốc đó**, không phủ nhận sự việc 10:15 về sau được chứng minh. Khi lập báo cáo tái dựng theo sự việc, phải nêu đó là báo cáo có sử dụng dữ liệu được biết sau mốc chốt, tránh đặt cạnh báo cáo trực tuyến cũ rồi coi một trong hai là dữ liệu sai.

Không trình bày D4 như “giao thành công 9/9 chiếc”. Ban đầu có 9 chiếc; cuối cùng có 6 chiếc được giao, 3 chiếc được chấp thuận hủy ở hai thời điểm. Có thể nói mọi phần nhu cầu đã có kết quả được duyệt, nhưng không nói mọi phần đã giao.

### 6.4. Sản phẩm đầu ra: quy tắc nghiệm thu và hồ sơ phần thiếu

Một hồ sơ đơn sau D2 cần thể hiện tối thiểu:

| Nội dung | Giá trị của tình huống |
| --- | --- |
| Phiên bản nhu cầu | `DH-v2`: A 5 chiếc, B 3 chiếc |
| Kết quả giao | A 5; B 1 |
| Phần còn mở | B 2, liên kết `K-04`, `VD-S2`, kết quả `LG-05` |
| Trách nhiệm giữ hàng | Theo xác nhận bàn giao của luồng hoàn; không suy chỉ từ nhãn “chờ hoàn” |
| Người xử lý tiếp | Điều phối hoàn theo dõi nhận kho; chủ hàng xử lý quyết định thực hiện phần B còn lại |
| Bằng chứng | `P-01`, `P-02`, `P-03`; xác nhận từ chối `K-04`; quyết định hoàn |
| COD | Kế hoạch `DH-v2` 1.250.000; thực thu 750.000; đã nộp 740.000; chênh nộp 10.000 |
| Phần chưa được phép kết luận | Chưa giao đủ đơn; chưa nhận hoàn trước chứng từ D3; chưa chuyển đủ tiền cho chủ hàng |

Quy tắc có thể diễn đạt thành các tiêu chí kiểm thử:

1. **POD đúng phạm vi:** Khi `P-01` chỉ xác nhận `K-01`, lượng giao của A tăng từ 0 lên 3; B không đổi và đơn chưa đóng.
2. **Không thu trùng:** Khi nhận lại `EV-G03` với cùng nội dung và căn cứ, B vẫn ghi nhận 1 chiếc, khoản thu liên quan vẫn 250.000.
3. **Giao một phần:** Sau `P-02`, A đủ theo nhu cầu hiệu lực nhưng B còn 2; đơn vẫn mang kết quả giao một phần.
4. **Hoàn không xóa nghĩa vụ:** Khi kho nhận `K-04`, nơi giữ hàng được cập nhật; B còn mở cho đến khi có quyết định phù hợp.
5. **Hủy có phê duyệt:** Sau `DH-v3`, nghĩa vụ B còn mở về 0, nhưng kết quả giao/hủy và phiên bản cũ còn truy được.
6. **Tiền độc lập với hàng:** Chênh nộp 10.000 không làm A hoặc B bị đổi thành chưa giao; thiếu POD cũng không được bù bằng việc tiền đã nộp.

### 6.5. Vì sao chọn cách tổng hợp này?

- **Theo dòng và lượng:** Phát hiện đúng B còn thiếu dù các kiện A chiếm nhiều lượng hoặc đã hoàn tất một vận đơn.
- **Theo bản kê có hiệu lực:** Nối một POD với lượng được công nhận mà không giả định người giao đã kiểm từng món trong kiện kín.
- **Giữ phiên bản nhu cầu:** Phân biệt sự kiện hủy với việc giao đủ, không làm mất dấu lý do đơn được đóng.
- **Tách vật lý, nhu cầu và COD:** Cho phép nhận hoàn xong nhưng vẫn còn quyết định đơn, hoặc giao hàng xong nhưng còn chênh tiền.

Nhánh biên độc lập: nếu D4 không chấp thuận hủy mà yêu cầu giao thay hai chiếc B, phải tạo liên kết thực hiện lại đúng hai chiếc đó. Khi kiện thay thế giao thành công, tổng lượng thực hiện của B là 3 chiếc, không phải 5 do cộng cả phần chưa giao trong `K-04`. Không cộng nhánh giả định này vào kết quả D4 đã hủy ở tình huống chính.

## 7. Quét trùng, dữ liệu muộn và mất kết nối

### 7.1. Trùng bản gửi khác với trùng kết quả nghiệp vụ

Cùng một sự kiện từ thiết bị có thể được gửi nhiều lần khi mạng chập chờn. Không đếm số lần nhận bản tin để tăng lượng giao.

Tuy nhiên, hai mã sự kiện khác nhau cũng có thể cùng mô tả một kết quả giao. Ngoài định danh sự kiện, cần kiểm tổ hợp kiện, lần giao, phạm vi POD, thời điểm và liên kết phần lượng đã công nhận. Nếu chưa chắc đó là hai giao dịch độc lập, đưa phần nghi ngờ vào xác minh thay vì cộng ngay.

Ngược lại, không loại bỏ mọi lần quét cùng mã kiện. Một lần nhận kho, một lần xuất chuyến và một lần giao là các sự kiện khác nhau. Quy tắc chống trùng phải tránh làm mất lịch sử bàn giao thật.

### 7.2. Dữ liệu tới sau không mặc định thắng

Giữ ít nhất thời điểm sự việc và thời điểm nhận dữ liệu. Trường hợp cần phê duyệt còn phải biết thời điểm chấp thuận hoặc áp hiệu lực theo nghiệp vụ.

Bản tin “đang giao” cũ tới sau POD không khiến lượng đã giao giảm về 0. Một POD tới muộn có thể làm lượng được công nhận tăng sau xác minh; báo cáo tại mốc cũ và báo cáo đã tính lại phải có dấu thời gian khác nhau.

Nếu có bằng chứng hiệu chỉnh POD gắn nhầm kiện, việc tổng hợp có thể phải giảm lượng đã công nhận và mở lại phần nhu cầu. Đây là **hiệu chỉnh có căn cứ**, không phải chuyển lùi vô điều kiện. Giữ lịch sử trước/sau, hồ sơ sai lệch và người/quy tắc duyệt hiệu chỉnh.

### 7.3. Thiết bị mất mạng không được tự đóng đơn ở máy chủ

Thiết bị có thể lưu kết quả tạm, nhưng trạng thái tổng hợp trung tâm chỉ phản ánh các căn cứ mà trung tâm đã tiếp nhận và xử lý. Giao diện cần nói rõ “chờ đồng bộ kết quả” khi có căn cứ vận hành phù hợp, không tự coi mất kết nối là giao thất bại hay giao thành công.

Khi đồng bộ lại, kiểm từng sự kiện theo phạm vi lượng, quan hệ lần giao và phiên bản chính sách. Không gộp tất cả trạng thái trung gian thành một bản cập nhật cuối rồi mất chứng từ hoặc khoản thu liên quan.

## 8. COD: tách tiền chưa thu khỏi tiền đã thu nhưng chưa nộp

Trong đơn giao một phần, có ít nhất bốn con số khác nhau:

| Chỉ số | Căn cứ |
| --- | --- |
| COD kế hoạch | Phân bổ đã được chấp thuận cho phần nhu cầu |
| COD tương ứng phần được giao | Điều kiện thu của các kiện/phần hàng được nhận |
| COD thực thu | Giao dịch tiền có bằng chứng của bên thực thu |
| COD đã nộp/đã đối chiếu | Bảng kê và xác nhận nhận tiền theo phạm vi kỳ nộp |

Trong ví dụ, trước D4, 500.000 đồng của `K-04` chưa từng thu không phải tiền người giao giữ thiếu. Khoản chênh nộp là `750.000 - 740.000 = 10.000` đồng, không phải `1.250.000 - 740.000 = 510.000` đồng.

Để so sánh thực thu và thực nộp, phải cùng phạm vi khoản thu và kỳ đến hạn. Nếu một khoản chưa đến kỳ nộp, cần thể hiện là chưa đến hạn theo quy tắc, không tự gắn nhãn thiếu nộp.

Không suy COD bằng tỷ lệ số kiện đã giao. Kiện có giá trị khác nhau, có thể trả trước, có thể có phân bổ riêng theo dòng. Nếu dịch vụ không cho phép tách khoản thu, quy tắc nhận một phần cần được xử lý từ lúc chấp thuận dịch vụ, không để nhân viên tự chia tiền tại cửa giao.

Việc đóng đơn hàng và chốt đối soát cần có điều kiện riêng. Nhãn đơn nên cho biết kết quả giao/hủy; màn hình tài chính cho biết khoản nào đã thu, đã nộp, đã chuyển chủ hàng và phần sai lệch đang xử lý.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả thực tế | Cách sửa |
| --- | --- | --- |
| Có một POD thì đặt cả đơn là đã giao | Các dòng chưa xuất hoặc kiện chưa giao không còn được nhắc xử lý | Nối POD với kiện, bản kê và phần dòng; tính lượng còn mở của mọi dòng |
| Lấy số kiện thành công chia tổng kiện làm tỷ lệ thực hiện đơn | Một kiện 1 món và một kiện 9 món bị coi có trọng số ngang nhau | Hiện số kiện như chỉ số vận hành; thực hiện đơn theo lượng từng dòng |
| Lấy số tiền đã thu làm bằng chứng hàng giao đủ | Không thấy món đã trả trước, phần không thu tiền hoặc kết quả thu sai | Công nhận hàng bằng chứng giao; đối chiếu tiền ở chiều riêng |
| Hàng đã hoàn về là đơn tự kết thúc | Nhu cầu giao thay, hoàn tiền hoặc chấp thuận hủy bị bỏ quên | Tách xác nhận nhận hoàn và quyết định xử lý nhu cầu còn mở |
| Giảm lượng đặt xuống bằng lượng đã giao | Báo cáo giao đủ giả, mất lịch sử phần thiếu | Lưu phiên bản và quyết định hủy/miễn; hiển thị kết thúc hỗn hợp |
| Đổi nhãn hoặc giao thay được cộng thêm lần nữa | Lượng giao và COD vượt yêu cầu mà không phát hiện | Liên kết danh tính/nguồn thay thế, kiểm phủ cùng phần nghĩa vụ |
| Cộng chiếc, thùng và kg vào một tổng | Tổng lượng không có ý nghĩa, không so sánh được phần thiếu | Chuẩn hóa theo quy tắc đơn vị từng dòng; không cộng các đại lượng khác bản chất |
| Cho bản tin nhận sau ghi đè mọi kết luận | POD muộn, bản quét cũ hoặc sửa sai không được phân biệt | Kiểm thời điểm, quan hệ sự kiện và bằng chứng; lưu kết quả tính lại có phiên bản |

Các trường hợp “giao đủ nhưng tranh chấp”, “giao một phần và COD còn lệch” không phải lý do tạo một nhãn khổng lồ cho mọi tổ hợp. Giữ vài kết quả giao chính, lượng chi tiết và các cờ ngoại lệ có phạm vi sẽ dễ dùng hơn.

## Bài thực hành

### Bài 1. Hai kiện có lượng khác nhau

Dòng `L-X` cần 10 chiếc X. `K-X1` chứa 8 chiếc, `K-X2` chứa 2 chiếc; dịch vụ nhận nguyên kiện, bản kê hợp lệ. Chỉ `K-X2` có POD được chấp nhận. Một màn hình đề xuất hiện “đã giao 50%”.

Yêu cầu: lập kết quả dòng gồm lượng giao, lượng còn mở và nhãn; giải thích chỉ số 50% có thể dùng cho điều gì, không được dùng cho điều gì.


### Bài 2. Hoàn xong nhưng đơn chưa có quyết định

Đơn `DH-Y` có A 2 chiếc và B 2 chiếc. A được giao đủ trong `K-Y1`; `K-Y2` chứa toàn bộ B bị từ chối, không thu COD và sau đó đã được kho nguồn ký nhận hoàn. Không có phê duyệt hủy, không có chỉ dẫn giao thay. Hệ thống đề xuất đóng đơn vì không còn kiện đang trên đường.

Yêu cầu: xác định kết quả từng dòng, kết quả đơn và người cần nhận phần việc tiếp theo. Nêu hai dữ kiện có thể làm đơn được kết thúc hoặc tiếp tục thực hiện, nhưng không tự chọn thay người có quyền.


### Bài 3. POD muộn, bản tin trùng và COD

Đơn `DH-Z` gồm hai kiện độc lập, mỗi kiện thực hiện một dòng: `K-Z1` có COD 150.000, `K-Z2` có COD 450.000. Được nhận từng kiện. Máy chủ đã xác nhận `K-Z1` giao thành công và thực thu 150.000. Nhân viên nộp đúng 150.000.

Lúc 17:00, thiết bị gửi POD của `K-Z2` xảy ra 15:00 cùng khoản thu 450.000; lúc 17:03 gửi lại cùng mã sự kiện. Lúc 17:05, bản quét “đang giao `K-Z2`” xảy ra 14:00 mới tới. Tất cả đã được xác minh đúng phạm vi; khoản 450.000 đến kỳ nộp lúc 18:00.

Yêu cầu: lập kết quả đơn ở 16:30 và 17:10 theo dữ liệu máy chủ; tính thực thu, thực nộp, khoản chưa đến kỳ tại 17:10. Giải thích vì sao không ghi thu 1.050.000 hoặc kết luận thiếu nộp 450.000 tại 17:10.


### Bài 4. Sửa POD gắn nhầm và giao thay đúng phần nghĩa vụ

Đơn `DH-R` chỉ có dòng `L-R` cần 6 chiếc R, đã trả trước toàn bộ, không phát sinh COD. Bản kê hợp lệ: `K-R1` chứa 4 chiếc, `K-R2` chứa 2 chiếc. Dịch vụ nhận nguyên kiện, không có tranh chấp nội dung. Lúc 09:00, máy chủ đã chấp nhận POD của cả hai kiện và hiển thị giao đủ 6/6.

Lúc 10:00, người có quyền chấp nhận hồ sơ hiệu chỉnh `HC-01`: POD của `K-R2` đã gắn nhầm người nhận, phải rút công nhận 2 chiếc; `K-R2` đã được thu hồi về kho theo xác nhận thực nhận. POD của `K-R1` vẫn hợp lệ. Chủ hàng yêu cầu giao thay đúng phần 2 chiếc còn mở, không tăng nhu cầu và không hủy dòng. Kiện thay thế `K-R3` chứa 2 chiếc, liên kết với nghĩa vụ bị mở lại của `K-R2`; kiện gốc không còn được giao tiếp. Lúc 14:00, POD mới của `K-R3` được chấp nhận đúng phạm vi. Lúc 14:05 thiết bị gửi lại cùng POD; lúc 14:10 một bản tin “đã giao K-R2” cũ đến muộn, không có bằng chứng mới.

Yêu cầu: lập bảng kết quả lúc 09:00, 10:10 và 14:15, gồm nhu cầu, lượng được công nhận, lượng còn mở và nhãn đơn. Đề xuất bốn quy tắc nghiệm thu bảo toàn phần nghĩa vụ, liên kết giao thay, lịch sử hiệu chỉnh và tiền; nêu vì sao không công nhận 8 chiếc hoặc ghi nhận một khoản COD.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **Bài 1 — Hai kiện có lượng khác nhau.** Dòng có 2/10 chiếc được công nhận và còn 8 chiếc mở, nên vẫn là giao một phần. Con số 1/2 kiện đã giao có thể hiện như chỉ số kiện, không thay cho thực hiện dòng. Kết luận này dựa trên bản kê và quy tắc công nhận nguyên kiện đã nêu, không mặc định đã mở kiểm 2 chiếc.

2. **Bài 2 — Hoàn xong nhưng đơn chưa có quyết định.** A đã giao đủ, B chưa giao và còn 2 chiếc mở. Đơn đã giao một phần; phần B đã về kho không đồng nghĩa nghĩa vụ đã kết thúc. Cần chuyển chủ hàng/đầu mối được giao quyền quyết định. Một quyết định hủy hợp lệ có thể cho kết thúc hỗn hợp; một chỉ dẫn giao thay hợp lệ mở quá trình thực hiện tiếp. Cả hai cần đúng phạm vi và căn cứ.

3. **Bài 3 — POD muộn, bản tin trùng và COD.** 16:30 máy chủ chỉ đủ căn cứ một kiện, đơn giao một phần. 17:10 cả hai phần được công nhận nên kết quả giao đủ theo phạm vi đã cho. Thực thu là 600.000, đã nộp 150.000, còn 450.000 chưa đến kỳ nộp; bản gửi lại không tạo thêm khoản thu. Bản quét 14:00 không kéo lùi POD 15:00. Chỉ sau khi đến kỳ và kiểm bảng kê phù hợp mới đánh giá nghĩa vụ nộp còn thiếu.

4. **Bài 4 — Sửa POD và giao thay.** Kết quả theo dữ kiện máy chủ đã chấp nhận tại từng mốc:

   | Mốc | Nhu cầu L-R | Lượng được công nhận | Còn mở | Nhãn đơn |
   | --- | ---: | ---: | ---: | --- |
   | 09:00 | 6 chiếc | 6 chiếc | 0 chiếc | Giao đủ theo dữ kiện đã chấp nhận lúc đó |
   | 10:10 | 6 chiếc | 4 chiếc | 2 chiếc | Đã giao một phần; phần mở liên kết HC-01 |
   | 14:15 | 6 chiếc | 6 chiếc | 0 chiếc | Giao đủ; 2 chiếc sau cùng do K-R3 thực hiện |

   Ở 10:10, thu hồi được kiện không chứng minh khách đã nhận 2 chiếc, nên phần lượng bị rút công nhận trở lại nghĩa vụ mở. Ở 14:15, K-R3 phủ đúng 2 chiếc đó, không tạo dòng nhu cầu mới. Bản tin cũ của K-R2 không thắng hồ sơ hiệu chỉnh được chấp nhận, còn bản gửi lại POD của K-R3 không phải giao thêm.

   Bốn quy tắc nghiệm thu: **(a)** sau HC-01, chỉ phần 2 chiếc của K-R2 bị rút công nhận; K-R1 vẫn giữ 4 chiếc; **(b)** POD của K-R3 chỉ được công nhận tối đa 2 chiếc thuộc phần nghĩa vụ thay thế, đồng thời ngăn K-R2 tiếp tục phủ phần đó; **(c)** xem được kết quả 09:00 và hồ sơ trước/sau HC-01, không xóa POD sai khỏi lịch sử hoặc sửa báo cáo cũ mà không ghi phiên bản; **(d)** không tạo khoản COD vì dịch vụ đã trả trước và không có nghiệp vụ thu hộ. Nếu phát hiện một khoản tiền chưa rõ nguồn, phải lập hồ sơ xác minh riêng, không tự gán vào lượng giao.

</details>

## 9. Câu hỏi cần chốt với đơn vị vận hành

Khi đưa mô hình vào yêu cầu thực tế, cần trả lời các câu hỏi cụ thể thay vì chỉ thống nhất tên trạng thái:

- Kết quả nhận nguyên kiện có được dùng công nhận toàn bộ nội dung bản kê không? Khi có tranh chấp nội dung thì phần lượng nào bị giữ lại?
- Ai có quyền chấp thuận hủy phần chưa giao, thay đổi lượng và quyết định giao thay?
- Khi một đơn có nhiều đơn vị tính, báo cáo tổng quan muốn đo số dòng, lượng từng dòng hay giá trị? Tên chỉ số đã nói đúng điều đó chưa?
- Thời điểm nào một phiên bản nhu cầu được chốt cho báo cáo? Có cần xem lại kết quả theo thông tin được biết ở mốc cũ không?
- Giao lại và giao thay liên kết với phần nghĩa vụ gốc bằng cách nào để không đếm kép?
- Đơn kết thúc hỗn hợp có còn việc thu hồi hàng, bồi hoàn hoặc đối soát tiền không? Việc đó xuất hiện ở đâu và ai chịu xử lý?
- Nếu phát hiện POD gắn sai đơn sau khi đã tổng hợp, cơ chế hiệu chỉnh và mở lại phần lượng cần có bằng chứng gì?
- Khách, điều phối, kho và đối soát cần thấy phần chi tiết nào? Không hiển thị cho mọi vai trò một nhãn “hoàn tất” có nghĩa khác nhau.

Các câu trả lời phải được thể hiện trong bảng quyết định, phạm vi dữ liệu và tiêu chí nghiệm thu. Tên “giao một phần” chỉ là kết quả hiển thị cuối cùng của các quy tắc đó.

## Câu hỏi tự kiểm tra

1. Vì sao 1/2 kiện đã giao không luôn có nghĩa đã thực hiện 50% đơn?
2. Hai chiếc chưa giao được chấp thuận hủy có làm số chiếc đã giao tăng lên không? Đơn nên kết thúc như thế nào khi phần còn lại đã giao?
3. Một POD xác nhận khách nhận kiện kín cho phép kết luận gì về lượng bên trong, và cần giữ giới hạn bằng chứng nào?
4. Khi mọi kiện đã giao hoặc hoàn về kho, điều kiện nào còn có thể ngăn đóng đơn?
5. Bản tin “đang giao” đến sau POD khác thế nào với hồ sơ hợp lệ rút công nhận POD?
6. Tiền chưa thu của phần khách từ chối và tiền đã thu nhưng chưa nộp có cùng ý nghĩa đối soát không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Kiện có thể chứa lượng khác nhau hoặc nhiều dòng khác đơn vị tính. Tỷ lệ kiện chỉ là tiến độ xử lý đơn vị vật lý; phải nối bản kê và POD với lượng từng dòng để tính mức thực hiện nhu cầu.
2. Không. Lượng giao vẫn giữ theo bằng chứng; hủy chỉ giảm nghĩa vụ mở khi có căn cứ và thẩm quyền. Nếu có cả phần giao và phần hủy, ghi kết thúc hỗn hợp và giữ lượng ban đầu, lượng giao, lượng hủy cùng phiên bản.
3. Có thể công nhận lượng trong bản kê đã chốt nếu quy tắc nhận nguyên kiện cho phép và không có tranh chấp. Không vì thế kết luận nhân viên đã mở kiểm từng món; nếu bản kê hoặc phạm vi nhận bị nghi ngờ, giữ rõ phần lượng cần xác minh.
4. Phần nhu cầu chưa giao có thể chưa được chấp thuận hủy hoặc chưa có quyết định giao thay. Nhận hoàn chỉ kết thúc một công đoạn vật lý; chủ hàng/người có quyền còn phải giải quyết nghĩa vụ của dòng, còn COD theo dõi riêng.
5. Bản tin cũ bổ sung lịch sử, không tự đảo kết quả đã có căn cứ. Hồ sơ rút công nhận là quyết định hiệu chỉnh với bằng chứng và phạm vi rõ, có thể làm giảm lượng được công nhận và mở lại phần nhu cầu; phải lưu kết quả trước/sau và người duyệt.
6. Không. Phần chưa thu chưa tạo ra khoản tiền người giao đang giữ. Chênh nộp phải đối chiếu các khoản thực thu cùng phạm vi và kỳ đến hạn; khoản đã thu nhưng chưa đến hạn nộp cũng không tự mang nhãn thiếu nộp.

</details>

## Checklist nghiệm thu

- [ ] Mỗi dòng giữ được lượng ban đầu, đơn vị tính và các thay đổi được chấp thuận theo phiên bản.
- [ ] Mỗi lượng được công nhận truy ngược được đến đúng kiện, bản kê có hiệu lực, lần giao và POD.
- [ ] Bảng kết quả tách lượng đã giao, lượng hủy và nghĩa vụ còn mở; không dùng một cột thay cho ba khái niệm.
- [ ] Nhãn tổng hợp chỉ ghi giao đủ khi bằng chứng bao phủ toàn bộ phần cần thực hiện, không suy từ kiện đi nhanh nhất.
- [ ] Kiện hoàn về nhưng chưa có quyết định cho phần nhu cầu vẫn tạo phần việc với người xử lý tiếp.
- [ ] Gửi lại cùng POD không tăng lượng hoặc tiền; bản tin cũ đến muộn không ghi đè kết quả đã được xác minh.
- [ ] Tách/gộp, đổi nhãn và giao thay có liên kết nguồn–đích để cùng phần nghĩa vụ không được phủ hai lần.
- [ ] Hiệu chỉnh POD lưu bằng chứng, thẩm quyền, phạm vi và kết quả trước/sau; báo cáo ghi rõ mốc dữ liệu.
- [ ] COD kế hoạch, thực thu, đã nộp và chênh đến hạn được đối chiếu riêng, không dùng tỷ lệ kiện để phân tiền.
- [ ] Người dùng thấy phần đã chắc chắn, phần cần xác minh và bước tiếp mà không phải đoán từ nhãn “hoàn tất”.

## 10. Ghi nhớ

Tổng hợp đơn bắt đầu từ **nhu cầu từng dòng và lượng được công nhận đúng phạm vi**, đi qua quan hệ kiện–vận đơn–lần giao và kết thúc bằng bằng chứng có thể truy ngược. Nhận một kiện, hoàn một kiện, hủy phần nhu cầu và chốt khoản tiền là các mốc khác nhau.

Một kết quả tốt vừa nói được phần đã chắc chắn, vừa giữ được phần còn mở với người và bước xử lý tiếp. Đóng đơn không được làm mất dấu phần đã hủy; dữ liệu muộn không được xóa lịch sử; bản tin trùng không được tạo thêm lượng hoặc tiền.

## Tài liệu tham khảo

- [GS1 — EPCIS Standard](https://ref.gs1.org/standards/epcis/2.0.1/): tra cứu mô hình sự kiện, thời điểm phát sinh/ghi nhận và liên kết đối tượng với giao dịch nghiệp vụ. Các nhãn trạng thái đơn, bảng lượng và quy tắc COD trong bài là mô hình minh họa riêng.
- [GS1 — What is a Logistics unit and how is it identified?](https://support.gs1.org/support/solutions/articles/43000734289-what-is-a-logistics-unit-and-how-is-it-identified-): đối chiếu vai trò định danh đơn vị logistics khi nối hàng vật lý với thông tin; không dùng số định danh kiện để thay cho lượng thực hiện từng dòng đơn.
- [UNECE — White Paper on Integrated Track and Trace for Multimodal Transportation](https://unece.org/info/Trade/CEFACT/pub/364129): tham khảo bài toán nối thông tin theo dõi xuyên chuỗi nhiều bên; không phải nguồn ban hành chính sách giao/hủy của tình huống.
