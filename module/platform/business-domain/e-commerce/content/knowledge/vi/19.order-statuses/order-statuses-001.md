# Tách trạng thái thương mại, thanh toán, thực hiện và hậu mãi

> **Trọng tâm bài học:** Tách cam kết bán, tiến độ tiền, tiến độ thực hiện và hồ sơ hậu mãi thành bốn trục có căn cứ theo dòng hàng. **Nguyên tắc cốt lõi:** Một sự kiện chỉ xác nhận sự thật thuộc đúng đối tượng của nó; các trục phối hợp bằng điều kiện nghiệp vụ, không thay thế nhau bằng một nhãn chung.

## Mục tiêu học tập

- Phân biệt trạng thái của đơn, dòng, lần thanh toán, kiện giao và hồ sơ hậu mãi trong cùng một tình huống.
- Xác định số lượng và số tiền làm căn cứ cho từng trục, kể cả hủy hoặc trả một phần.
- Thiết kế điều kiện chuyển và quy tắc phối hợp để không giao phần đã hủy, không hoàn tiền chưa thu hoặc hoàn trùng.
- Tính và đối chiếu khoản thu, nghĩa vụ hoàn, hoàn thành công và tiền thực thu ròng từ giá trị đã phân bổ.
- Viết tiêu chí nghiệm thu cho đặt sản phẩm cuối, yêu cầu gửi lại, thông báo đến muộn và kết thúc hồ sơ hậu mãi.

## 1. Một đơn hàng có nhiều sự thật diễn ra đồng thời

Một đơn có thể đã được cửa hàng chấp nhận, đã thu đủ tiền, mới giao một phần và đang chờ duyệt yêu cầu trả một sản phẩm. Nếu chỉ có trường `status = COMPLETED`, cả khách hàng lẫn nhân viên đều không biết việc nào còn phải làm. Nếu đổi thành `RETURN_REQUESTED`, thông tin đã thu tiền và đã giao hàng lại bị che mất.

Trong thương mại điện tử, không nên bắt một chuỗi trạng thái duy nhất trả lời bốn câu hỏi khác nhau:

| Góc nhìn | Câu hỏi nghiệp vụ | Ví dụ sự thật cần giữ |
|---|---|---|
| Thương mại | Cửa hàng đã chấp nhận cam kết bán nào, phần nào bị từ chối hoặc hủy? | Đã xác nhận đơn; hủy một trong hai sản phẩm A |
| Thanh toán | Đã được phép thu, đã thu và đã hoàn bao nhiêu? | Đã thu 750.000 đồng; hoàn thành công 270.000 đồng |
| Thực hiện | Phần hàng còn hiệu lực đang được giữ, chuẩn bị, bàn giao và giao nhận ra sao? | Giữ một sản phẩm A; kiện chứa B đã giao |
| Hậu mãi | Khách đang yêu cầu gì sau mua, đã được chấp thuận gì, đã xử lý đến đâu? | Yêu cầu trả B được duyệt; kho chưa nhận hàng |

Bốn góc nhìn liên hệ với nhau bằng quy tắc, nhưng không thay thế nhau. Thanh toán thành công không tự chứng minh còn hàng. Giao thành công không tự chứng minh đã thu tiền COD. Kho nhận hàng trả không tự chứng minh khách đã nhận được tiền hoàn.

Bài này xây dựng một mô hình phân tích cho cửa hàng bán hàng vật lý qua website hoặc ứng dụng. Tên trạng thái là ví dụ để thống nhất nghiệp vụ, không phải bộ mã bắt buộc của mọi nền tảng. Trọng tâm là xác định đúng đối tượng, dữ kiện, điều kiện chuyển và quyền lợi khách hàng; không phải thiết kế một danh sách nhãn thật dài.

## 2. Chốt phạm vi và chính sách trước khi đặt tên trạng thái

### 2.1. Các giả định dùng trong bài

Để các ví dụ có thể kiểm tra được, cửa hàng giả định áp dụng các chính sách sau:

- Một đơn gồm nhiều dòng hàng; một dòng có thể có số lượng lớn hơn một. Dòng ghi nhận sản phẩm, biến thể và giá trị tại lúc đặt, không lấy giá hiện tại trong danh mục để tính lại tiền hoàn.
- Có thể hủy số lượng chưa bàn giao cho đơn vị vận chuyển. Sau bàn giao, khách đi theo quy trình chặn giao hoặc trả hàng, không ghi nhận là hủy trước giao.
- Đơn trả trước chỉ được bàn giao khi phần tiền cần thu cho hàng sắp giao đã được thu thành công theo chính sách. COD có điều kiện bàn giao khác và phải phân biệt giao hàng với thu hộ.
- Một yêu cầu trả hàng chỉ làm phát sinh khoản hoàn phải trả sau khi đạt điều kiện duyệt hoàn. Việc chấp thuận cho gửi trả chưa nhất thiết là duyệt hoàn.
- Tiền hàng đã giảm giá được phân bổ xuống từng đơn vị của từng dòng khi xác nhận đơn. Hủy hoặc trả một phần dùng giá trị phân bổ này, không tự chia đều tổng tiền giữa các dòng.
- Trong các ví dụ số tiền ở bài, tiền hàng đã gồm thuế; không có phụ phí ngoài phí giao hàng được nêu. Quy tắc phí giao hàng và khuyến mãi được ghi rõ theo từng tình huống.
- Đổi sản phẩm có thể tạo dòng hoặc đơn thay thế liên kết với dòng gốc. Bài chỉ phân tích hủy, trả và hoàn của đơn gốc; không trộn lượng giao thay thế vào lượng giao lần đầu.

Đây là giả định học tập. Khi áp dụng thực tế, BA phải chốt chính sách với các bên phụ trách bán hàng, kho, thanh toán và chăm sóc khách hàng. Không được mặc định “cứ hoàn hàng là hoàn mọi khoản phí” hoặc “đã thanh toán thì không được hủy”.

### 2.2. Đúng đối tượng trước, đúng nhãn sau

Một nhãn phải có chủ thể rõ ràng. `FAILED` của một lần thanh toán không có nghĩa toàn bộ đơn thất bại. `DELIVERED` của một kiện không có nghĩa mọi dòng của đơn đã giao. `APPROVED` của yêu cầu trả hàng không có nghĩa khoản hoàn tiền đã thành công.

| Đối tượng | Thông tin nên gắn với đối tượng | Không suy rộng trực tiếp thành |
|---|---|---|
| Đơn hàng | Cam kết thương mại và bản tổng hợp của các dòng | Mọi kiện có cùng tiến độ |
| Dòng hàng | Số lượng được chấp nhận, hủy, giao, trả; giá trị phân bổ | Một nhãn đủ cho mọi đơn vị trong dòng |
| Lần thanh toán | Phương thức, kết quả của lần thử, mã giao dịch, số tiền | Tổng số tiền còn phải thu của cả đơn |
| Khoản thu hoặc khoản hoàn | Giá trị và kết quả của một giao dịch tiền cụ thể | Trạng thái xử lý hàng vật lý |
| Lượt giữ hàng | Dòng, số lượng, nơi giữ, thời hạn và kết quả giải phóng | Khách đã thanh toán hoặc đã sở hữu hàng |
| Kiện giao | Các dòng và số lượng nằm trong kiện, tiến độ giao | Tình trạng tất cả hàng trong đơn |
| Hồ sơ hậu mãi | Dòng, lượng yêu cầu, lý do, quyết định, nghĩa vụ xử lý | Đơn gốc chưa từng được giao |

Một dòng mua ba sản phẩm có thể có một sản phẩm bị hủy, một đã giao và một đang giao. Khi đó cần dữ liệu số lượng hoặc các phần xử lý, không nên ép dòng vào đúng một trong ba nhãn này rồi mất hai sự thật còn lại.

## 3. Bản đồ bốn trục trạng thái

Có thể hình dung đơn hàng như một bộ gồm bốn phần, kèm các số liệu làm căn cứ:

```text
Đơn hàng
├── Thương mại: ĐÃ_XÁC_NHẬN
│   └── Dòng A: đặt 2, hủy 1; dòng B: đặt 1, hủy 0
├── Thanh toán: đã thu 750.000; đã hoàn 270.000; còn phải hoàn 0
├── Thực hiện: giao 1 A; giao 1 B; không còn hàng phải giao
└── Hậu mãi: hồ sơ trả 1 B đang chờ nhận hàng
```

Bản đồ tối thiểu cho từng trục:

| Trục | Một số trạng thái minh họa | Dữ kiện đi cùng để tránh hiểu nhầm |
|---|---|---|
| Thương mại | Chờ xác nhận, đã xác nhận, bị từ chối, đã hủy toàn bộ, đã đóng cam kết gốc | Lượng chấp nhận, lượng hủy, lý do, người có quyền quyết định |
| Thanh toán | Chưa thu, đang chờ kết quả, đã ủy quyền, thu một phần, đã thu đủ | Số tiền phải thu theo quyết định hiện hành, đã thu, đã hoàn, đang hoàn, nghĩa vụ hoàn |
| Thực hiện | Chưa giữ, đã giữ một phần/đủ, đang chuẩn bị, đã bàn giao một phần/đủ, đã giao một phần/đủ | Lượng theo dòng, theo kho, theo kiện; phần gặp sự cố |
| Hậu mãi | Không có hồ sơ, đang xem xét, chờ gửi/nhận hàng, chờ quyết định hoàn, đang thực hiện nghĩa vụ, đã kết thúc | Quyết định theo dòng, lượng đủ điều kiện, bằng chứng, khoản hoàn liên kết |

Không phải tất cả nhãn trên đều cần trở thành giá trị lưu trữ độc lập. Chẳng hạn “đã giao một phần” có thể tính từ lượng đã giao và lượng còn phải thực hiện. “Hủy một phần” có thể là nhãn phụ trên một đơn vẫn đang được xác nhận và xử lý. BA cần phân biệt dữ kiện gốc với nhãn tổng hợp để tránh hai nguồn cùng sửa một sự thật.

Các trục không hoàn toàn độc lập. Có thể yêu cầu đã thu đủ trước khi bàn giao, hoặc chặn hủy khi hàng đã bàn giao. Sự tách biệt có nghĩa mỗi trục mô tả đúng sự thật của mình, không có nghĩa bỏ các điều kiện phối hợp giữa chúng.

Sơ đồ sau biểu diễn quan hệ giữa nguồn sự kiện, bốn góc nhìn và bản tổng hợp. Các cạnh phối hợp là yêu cầu kiểm tra điều kiện, không có nghĩa sự kiện ở trục này tự ghi kết quả thành công cho trục khác.

```mermaid
flowchart TD
    E["Sự kiện đã xác minh và liên kết đúng đối tượng"] --> V["Kiểm tra quyết định hiệu lực và chống lặp"]
    V --> C["Thương mại: cam kết và lượng hủy"]
    V --> P["Thanh toán: khoản thu và khoản hoàn"]
    V --> F["Thực hiện: giữ hàng và tiến độ theo kiện"]
    V --> A["Hậu mãi: quyền trả và nghĩa vụ xử lý"]
    C -->|"Hủy hợp lệ: giải phóng đúng lượng"| F
    C -->|"Đã thu: xét nghĩa vụ hoàn"| P
    P -->|"Kiểm tra điều kiện tiền trước bàn giao"| F
    F -->|"Bằng chứng giao và nhận lại hàng"| A
    A -->|"Quyết định duyệt hoàn có căn cứ"| P
    C --> S["Tổng hợp nhãn kèm lượng và tiền"]
    P --> S
    F --> S
    A --> S
    S --> U["Khách và vận hành thấy đúng việc còn phải làm"]
```

## 4. Số lượng và số tiền là nền để tổng hợp trạng thái

### 4.1. Theo dõi số lượng trên từng dòng

Với dòng `i`, sử dụng các đại lượng sau trong phạm vi đơn gốc:

| Ký hiệu | Ý nghĩa |
|---|---|
| `Q_dat[i]` | Số lượng đặt đã được ghi nhận cho dòng |
| `Q_huy[i]` | Số lượng hủy trước bàn giao đã được chấp thuận |
| `Q_ban_giao[i]` | Số lượng đã bàn giao cho vận chuyển, tính lũy kế |
| `Q_da_giao[i]` | Số lượng đã giao thành công cho khách, tính lũy kế |
| `Q_giu[i]` | Số lượng hiện còn được giữ cho phần chưa bàn giao |
| `Q_tra_nhan[i]` | Số lượng từ đơn gốc đã nhận lại theo hồ sơ trả |

Các ràng buộc cho mô hình này:

```text
0 <= Q_huy[i] <= Q_dat[i] - Q_ban_giao[i]
0 <= Q_da_giao[i] <= Q_ban_giao[i] <= Q_dat[i] - Q_huy[i]
0 <= Q_giu[i] <= Q_dat[i] - Q_huy[i] - Q_ban_giao[i]
0 <= Q_tra_nhan[i] <= Q_da_giao[i]
```

`Q_ban_giao` và `Q_da_giao` là lịch sử lũy kế, không giảm khi nhận hàng trả. Hàng trả được theo dõi bằng đại lượng khác. Nếu khách trả một sản phẩm từng giao, không sửa lịch sử thành “chưa giao”. Nếu giao thất bại rồi kiện quay về kho mà khách chưa nhận, đó là hàng hoàn vận chuyển, không cộng vào `Q_tra_nhan` của trả sau nhận.

Cũng phải tách “kho đã nhận lại” khỏi “được đưa vào tồn bán”. Một sản phẩm đã mở hộp hoặc hư hỏng có thể đã nhận lại nhưng chưa đủ điều kiện bán. Tự tăng tồn bán ngay khi hồ sơ trả được duyệt có thể làm cửa hàng bán một sản phẩm chưa có trong kho.

Để phát hiện cam kết gốc còn dang dở, có thể dùng:

```text
Q_chua_ban_giao[i] = Q_dat[i] - Q_huy[i] - Q_ban_giao[i]
Q_chua_hoan_tat_cam_ket[i] = Q_dat[i] - Q_huy[i] - Q_da_giao[i]
```

Đại lượng thứ hai bao gồm cả hàng đang vận chuyển và hàng chưa giao. Nó không có nghĩa tất cả số lượng đó đang còn trong kho. Nếu có mất hàng hoặc giao thất bại cần hủy nghĩa vụ gốc, phải có quyết định nghiệp vụ riêng, không tự ép vào hủy trước bàn giao làm vi phạm mô hình.

### 4.2. Không lấy một trạng thái thay cho sổ nghĩa vụ tiền

Với mỗi đơn, cần biết tối thiểu:

- Tổng đã thu thành công, phân biệt với chỉ được ủy quyền thu.
- Tổng nghĩa vụ hoàn đã được phê duyệt, kể cả phần đang xử lý hoặc đã trả xong.
- Tổng đã hoàn thành công.
- Các khoản hoàn đang chờ kết quả, thất bại hoặc cần xử lý ngoại lệ.
- Phần còn phải thu theo cam kết đang có hiệu lực và quy tắc phân bổ thanh toán của cửa hàng.

Trong ví dụ một loại tiền, không có tranh chấp hay điều chỉnh đặc biệt:

```text
Tiền thực thu ròng = Tổng thu thành công - Tổng hoàn thành công
Còn phải hoàn = Tổng nghĩa vụ hoàn đã duyệt - Tổng hoàn thành công
```

Chỉ dùng công thức “còn phải hoàn” khi mọi giao dịch hoàn đều đã được liên kết đúng với nghĩa vụ của đơn và không tính trùng. Giá trị âm không phải tình huống bình thường để bỏ qua; đó là dấu hiệu cần đối soát.

Đối với trả trước đã thu đủ, giảm giá trị phải thực hiện thường tạo nghĩa vụ hoàn. Đối với COD chưa thu, hủy hàng có thể chỉ giảm tiền cần thu hộ, không có tiền để hoàn. Cùng một quyết định hủy vì vậy có hai kết quả thanh toán khác nhau.

### 4.3. Giữ nguyên căn cứ giá và ưu đãi

Giả sử một dòng mua hai sản phẩm tổng giá niêm yết 600.000 đồng, được phân bổ giảm giá 60.000 đồng. Mỗi đơn vị có giá trị sau giảm là 270.000 đồng. Khi hủy một đơn vị, không lấy 300.000 đồng để hoàn chỉ vì đó là giá niêm yết.

Nếu chính sách yêu cầu thu hồi ưu đãi khi đơn còn lại không đạt ngưỡng, phải mô tả riêng cách tính lại, khoản bị thu hồi, giới hạn khấu trừ và thông tin đã công bố cho khách. Bài này không tự áp dụng thu hồi ưu đãi. Từ trạng thái `HỦY_MỘT_PHẦN` không thể suy ra khách chắc chắn mất hoặc được giữ toàn bộ ưu đãi.

## 5. Trục thương mại: cam kết nào đang tồn tại?

### 5.1. Ý nghĩa và điều kiện chuyển

Một thiết kế tham khảo cho đơn gốc:

| Trạng thái | Ý nghĩa | Điều kiện vào và điều không được suy ra |
|---|---|---|
| Chờ xác nhận | Hệ thống đã nhận yêu cầu đặt nhưng chưa chấp nhận cam kết bán | Có mã tiếp nhận hoặc mã đơn; không đồng nghĩa giữ đủ hàng |
| Đã xác nhận | Cửa hàng chấp nhận các dòng và lượng theo chính sách | Đã kiểm tra các điều kiện xác nhận; không tự chứng minh thu đủ tiền |
| Bị từ chối | Không chấp nhận yêu cầu, ví dụ không đủ hàng | Có lý do; nếu đã phát sinh thu thì vẫn phải xử lý tiền |
| Đã hủy toàn bộ | Toàn bộ số lượng của đơn được hủy trước bàn giao | Không còn nghĩa vụ giao của đơn gốc; vẫn có thể còn nghĩa vụ hoàn |
| Đã đóng cam kết gốc | Các phần được chấp nhận đã giao hoặc được giải quyết bằng quyết định phù hợp | Không còn việc thực hiện cam kết gốc; không khóa quyền hậu mãi |

Trong mô hình bài này, hủy một phần không bắt buộc đổi trạng thái điều khiển của đơn. Đơn vẫn “đã xác nhận” nếu còn hàng phải giao, kèm `Q_huy` và nhãn phụ “hủy một phần”. Với trường hợp đơn chỉ có giao thành công và hủy trước bàn giao, có thể đóng cam kết gốc khi mọi dòng thỏa `Q_da_giao + Q_huy = Q_dat` và không còn ngoại lệ cam kết chưa xử lý.

Nếu cửa hàng muốn chỉ hiển thị “hoàn tất” sau cả thanh toán và hậu mãi, đó là một quy tắc tổng hợp khác, không nên làm thay đổi nghĩa đã giao hoặc đã đóng cam kết gốc. Tránh dùng cùng từ “đóng” với ba nghĩa: kết thúc giao hàng, hoàn tất tiền và hết quyền yêu cầu hậu mãi.

### 5.2. Quyền hủy phải tính trên phần hàng còn có thể hủy

Ví dụ dòng A đặt ba sản phẩm, một đã bàn giao, hai đang giữ trong kho. Khách yêu cầu hủy cả ba:

1. Phần một sản phẩm đã bàn giao không đủ điều kiện hủy trước giao.
2. Hai sản phẩm chưa bàn giao có thể được hủy nếu không có ràng buộc khác.
3. Cần xác nhận cho khách kết quả theo từng phần, không báo “đã hủy đơn” cho cả ba.
4. Giải phóng đúng hai sản phẩm đang giữ, cập nhật số tiền cần thu hoặc nghĩa vụ hoàn theo phần được hủy.
5. Với phần đang giao, thông báo lựa chọn chặn giao hoặc trả hàng nếu chính sách cho phép; không cam kết đã chặn giao khi chưa có xác nhận.

Yêu cầu hủy và kết quả hủy là hai sự kiện khác nhau. Trong lúc chờ xử lý, giao diện có thể ghi “đang kiểm tra yêu cầu hủy”, không được ghi “đã hủy” chỉ vì người dùng nhấn nút.

## 6. Trục thanh toán: tách lần thử, quyền thu và tiền thực tế

### 6.1. Một lần thất bại không làm cả đơn thất bại

Khách có thể thanh toán lần đầu bị từ chối, lần thứ hai thành công. Cả hai lần phải còn dấu vết, nhưng phần tổng hợp của đơn phải ghi nhận khoản thu thành công, không lấy thông báo thất bại đến muộn của lần đầu để đổi thành “chưa thanh toán”.

| Sự kiện hoặc tình trạng | Nên ghi nhận | Không được suy ra |
|---|---|---|
| Khách mở trang thanh toán | Bắt đầu một lần thử | Đã thu tiền |
| Nhà cung cấp đang xử lý | Đang chờ kết quả của lần thử | Chắc chắn thất bại vì khách đóng trình duyệt |
| Ủy quyền thành công | Được phép thu trong phạm vi được ủy quyền | Đã thu thành công hoặc đã hoàn tiền |
| Thu thành công | Một khoản tiền đã thu được xác nhận | Mọi dòng đã được giao |
| Lần thử bị từ chối | Thất bại của đúng lần thử đó | Xóa các khoản thu đã thành công ở lần khác |
| Hoàn được tiếp nhận | Đang xử lý một khoản hoàn | Khách đã nhận lại tiền |
| Hoàn thành công | Khoản hoàn đã được xác nhận thành công | Hàng trả đã nhập kho và bán được |

Với phương thức có ủy quyền rồi mới thu, hủy phần chưa thu có thể làm giảm hoặc hủy ủy quyền thay vì phát sinh hoàn. BA cần gọi đúng nghiệp vụ: hủy quyền thu chưa phải hoàn tiền đã thu.

### 6.2. Nên trình bày thu và hoàn song song

Đơn có thể “đã thu đủ” xét lịch sử thanh toán ban đầu nhưng đang có khoản hoàn do hủy hoặc trả hàng. Nếu chỉ đổi `PAID` thành `PARTIALLY_REFUNDED`, có thể mất dấu khoản hoàn còn đang nợ khách.

Một bản tổng hợp dễ kiểm tra hơn:

```text
Thu: 750.000 / 750.000 đồng đã được xác nhận
Nghĩa vụ hoàn đã duyệt: 450.000 đồng
Hoàn thành công: 270.000 đồng
Còn phải hoàn: 180.000 đồng
Khoản 180.000 đồng: đang chờ kết quả
```

Những con số này không có nghĩa hệ thống được phép tiếp tục hoàn lại 450.000 đồng. Khi xử lý lại yêu cầu, phải nhận diện nghĩa vụ và giao dịch đã có, chỉ xử lý phần chưa được thực hiện, tránh trả hai lần cho cùng một quyết định.

### 6.3. Thanh toán COD và trả trước có điều kiện khác nhau

- **Trả trước:** được phép chuẩn bị hàng chưa chắc đã được phép bàn giao. Nếu quy tắc yêu cầu thu đủ trước giao, trạng thái đủ điều kiện phải dựa trên khoản thu đã xác nhận, không dựa trên ảnh chụp chuyển khoản.
- **COD:** giao thành công và thu hộ là hai sự thật. Đơn vị vận chuyển có thể báo giao thành công trước khi có kết quả thu hộ hoặc đối soát. Không tự đổi thành “đã thanh toán” chỉ từ nhãn giao thành công nếu nguồn đó không xác nhận việc thu tiền.
- **Hủy trước giao khi chưa thu:** giảm phần cần thu; không tạo một khoản hoàn thành công giả để làm số dư về không.
- **Thu tiền sau khi đơn đã bị từ chối hoặc hết hiệu lực:** giữ nguyên sự thật đã thu, tạo ngoại lệ để xác minh và xử lý tiền theo chính sách. Không tự phục hồi đơn hoặc giao hàng khi giữ chỗ đã mất.

## 7. Trục thực hiện: không đồng nhất giữ hàng, xuất hàng và giao hàng

### 7.1. Các mốc có ý nghĩa khác nhau

| Mốc | Bằng chứng nghiệp vụ | Tác động cần xác định |
|---|---|---|
| Giữ chỗ thành công | Một lượng tồn có thể bán đã được dành cho đúng dòng | Giảm lượng còn cho người khác đặt; không có nghĩa hàng đã rời kho |
| Hết hạn giữ | Lượt giữ không còn hiệu lực | Giải phóng đúng lượng còn giữ; xử lý đơn và tiền theo chính sách |
| Chuẩn bị hàng | Kho đang lấy, đóng gói hoặc kiểm đếm | Có thể thay đổi cửa sổ được phép hủy theo chính sách đã chốt |
| Bàn giao | Đơn vị vận chuyển đã tiếp nhận đúng kiện, đúng lượng | Phần đó không còn là hàng chưa bàn giao để hủy thông thường |
| Giao thành công | Có xác nhận giao cho khách của đúng kiện/lượng | Cập nhật lịch sử giao; có thể bắt đầu cửa sổ hậu mãi theo chính sách |
| Giao gặp sự cố | Một kiện đang có lỗi hoặc chờ quyết định | Không tự biến toàn bộ đơn thành hủy |
| Hoàn vận chuyển | Hàng chưa giao cho khách quay về | Kiểm đếm hàng và xác định nghĩa vụ của cam kết gốc, không gọi là khách trả sau nhận |

Không nên tổng hợp tiến độ chỉ từ “kiện cập nhật cuối”. Một đơn có hai kiện, kiện thứ nhất giao thành công, kiện thứ hai mới bàn giao thì đơn chỉ giao một phần. Nếu kiện thứ nhất phát sinh hoàn tiền, lịch sử bàn giao của kiện thứ hai vẫn không thay đổi.

### 7.2. Hai khách cùng mua sản phẩm cuối

Giả sử còn đúng một sản phẩm A có thể bán, quy tắc là phải giữ được hàng trước khi xác nhận đơn:

1. Hai yêu cầu đặt hàng đến gần như đồng thời.
2. Chỉ một yêu cầu có quyền giữ một sản phẩm A thành công.
3. Yêu cầu còn lại không được cùng nhận xác nhận bán A chỉ vì cả hai từng nhìn thấy “còn hàng”.
4. Nếu bên thua đã phát sinh thu tiền do kết quả đến muộn, phải mở ngoại lệ thanh toán và xử lý nghĩa vụ tiền, không chuyển thành có hàng.
5. Khi bên thắng hủy và giữ chỗ được giải phóng, đó là một sự kiện mới. Không tự hứa sản phẩm cho bên thua nếu chính sách không có danh sách chờ.

Tiêu chí nghiệp vụ cốt lõi là tổng lượng giữ có hiệu lực không vượt lượng tồn dành cho bán trong cùng phạm vi kho/nguồn hàng. Nếu giữ thất bại nhưng đơn vẫn “đã xác nhận”, hệ thống đã tạo cam kết không có căn cứ, dù thanh toán chưa xảy ra.

### 7.3. Ranh giới hủy và bàn giao cần một kết quả nhất quán

Khi yêu cầu hủy và xác nhận bàn giao cạnh tranh cho cùng một sản phẩm, không thể cùng ghi nhận “hủy trước giao thành công” và “đã bàn giao hợp lệ” cho chính đơn vị hàng đó. BA cần yêu cầu có cách xác định quyết định hiệu lực, dựa trên dữ liệu nghiệp vụ được hệ thống chấp nhận chứ không chỉ thứ tự nhân viên mở màn hình.

Nếu hủy thắng, kho không được bàn giao phần đã hủy; nếu bàn giao thắng, yêu cầu hủy trước giao phải được từ chối hoặc chuyển sang quy trình phù hợp và báo rõ cho khách. Khi bằng chứng thực tế mâu thuẫn với ghi nhận, phải có ngoại lệ đối soát, không xóa một phía để báo mọi thứ hoàn tất.

## 8. Trục hậu mãi: hồ sơ trả không phải khoản hoàn

### 8.1. Tách các quyết định trong hồ sơ

Một hồ sơ trả hàng có thể đi qua các mốc sau, tùy chính sách:

```text
Khách gửi yêu cầu
    → Xem xét điều kiện
    → Chấp thuận cho gửi trả hoặc từ chối có lý do
    → Chờ gửi / chờ nhận hàng
    → Đã nhận và kiểm tra
    → Quyết định nghĩa vụ xử lý
    → Thực hiện hoàn hoặc phương án khác đã thỏa thuận
    → Kết thúc hồ sơ
```

Chuỗi trên là ví dụ cho trả hàng cần kiểm tra. Có trường hợp hoàn không cần nhận hàng, hoặc hoàn một phần do thiếu phụ kiện; phải khai báo nhánh và căn cứ riêng. Không bắt mọi hồ sơ đi qua mốc nhận hàng giả chỉ để hoàn thành luồng.

Ba quyết định cần phân biệt:

1. **Chấp thuận yêu cầu gửi trả:** khách được gửi một lượng hàng nhất định trong điều kiện đã thông báo.
2. **Chấp thuận quyền được hoàn:** xác định lượng hoặc giá trị đủ điều kiện, khoản phí được hoàn và lý do.
3. **Hoàn thành nghĩa vụ tiền:** khoản hoàn đã thành công và được liên kết với quyết định duyệt hoàn.

Một hồ sơ có thể đã được duyệt hoàn nhưng đang chờ thanh toán thực hiện. Khi đó nhãn “đã kết thúc” có thể làm đội chăm sóc khách hàng bỏ sót khoản nợ khách. Bài này chỉ kết thúc hồ sơ khi các nghĩa vụ trong phạm vi hồ sơ đã được giải quyết, hoặc có kết quả từ chối/hủy yêu cầu hợp lệ và có lý do.

### 8.2. Theo dõi từng dòng và không cho sử dụng quyền hai lần

Một đơn có ba sản phẩm đã giao, khách được chấp thuận trả một sản phẩm không có nghĩa cả ba đều đang được trả. Cần ghi rõ dòng, lượng, lý do, kết quả kiểm tra và khoản hoàn tương ứng.

Khi xét yêu cầu mới, lượng còn có thể yêu cầu trả phải trừ cả phần đã được chấp thuận đang xử lý lẫn phần đã xử lý xong, theo chính sách. Nếu chỉ trừ hàng đã nhận lại, khách có thể mở hai hồ sơ cho cùng một sản phẩm trong khi cả hai đều đang chờ gửi.

Có thể mô tả quy tắc tối thiểu như sau:

```text
Lượng đã nhận từ đơn gốc
- Lượng quyền trả đã được sử dụng hoặc đang được dành cho hồ sơ có hiệu lực
= Lượng tối đa có thể xét cho yêu cầu trả mới
```

Không lấy công thức này thay cho toàn bộ điều kiện hậu mãi. Thời hạn, loại hàng, tình trạng sản phẩm và bằng chứng vẫn có thể ảnh hưởng quyền trả. Mọi kết quả phải chỉ ra điều kiện nào áp dụng, không chỉ có nhãn “không hợp lệ”.

## 9. Sự kiện thay đổi một trục, quy tắc phối hợp tác động các trục khác

### 9.1. Ma trận tác động nghiệp vụ

| Sự kiện được xác nhận | Trục thay đổi trực tiếp | Tác động phối hợp phải xét | Điều không tự động kết luận |
|---|---|---|---|
| Đặt hàng được tiếp nhận | Thương mại | Kiểm tra giá, quyền ưu đãi, giữ hàng và khởi tạo phương thức thanh toán | Đã chấp nhận bán hoặc đã thu |
| Giữ hàng thành công | Thực hiện | Có thể đủ điều kiện xác nhận cam kết | Được bàn giao ngay bất kể tiền |
| Thu thành công | Thanh toán | Có thể mở điều kiện bàn giao phần đủ tiền | Kho có hàng hoặc đơn hết hiệu lực được phục hồi |
| Hủy một phần được duyệt | Thương mại theo dòng | Giải phóng giữ chỗ; giảm khoản cần thu hoặc tạo nghĩa vụ hoàn đúng giá trị | Khoản hoàn đã thành công |
| Bàn giao một kiện | Thực hiện | Đóng khả năng hủy thông thường với phần trong kiện | Khách đã nhận hoặc COD đã thu |
| Giao thành công | Thực hiện | Xét đóng cam kết gốc; xác định cửa sổ hậu mãi | Toàn đơn đã giao nếu còn kiện khác |
| Chấp thuận cho gửi trả | Hậu mãi | Dành quyền trả cho đúng lượng | Đã nhận hàng hoặc đã duyệt hoàn |
| Duyệt hoàn sau kiểm tra | Hậu mãi | Ghi nghĩa vụ hoàn, chuyển thanh toán thực hiện | Khách đã nhận tiền |
| Hoàn thành công | Thanh toán | Xét hoàn tất nghĩa vụ tiền của hồ sơ liên quan | Tất cả hồ sơ hậu mãi khác cũng xong |

### 9.2. Gửi lại, thông báo lặp và sự kiện đến muộn

Để tránh cùng một hành động tạo nhiều hậu quả, yêu cầu nghiệp vụ cần nêu cách nhận diện một hành động đã được xử lý. Không cần chọn công nghệ trong bài phân tích, nhưng phải kiểm chứng được những điều sau:

- Khách gửi lại cùng yêu cầu đặt hàng với cùng mã chống lặp và cùng nội dung phải nhận lại cùng kết quả hoặc cùng đơn, không tạo thêm đơn, giữ hàng hay khoản thu.
- Cùng mã chống lặp nhưng nội dung giỏ hàng khác không được âm thầm đổi đơn đã tạo. Trả kết quả xung đột rõ ràng hoặc yêu cầu một yêu cầu mới theo hợp đồng đã thống nhất.
- Thông báo thu thành công lặp cùng mã giao dịch chỉ làm tăng tổng thu một lần.
- Thông báo hoàn thành công lặp không làm giảm số dư lần thứ hai và không tự tạo một khoản hoàn khác.
- Sự kiện giao của cùng kiện được nhận lại không tăng số lượng đã giao thêm lần nữa.
- Sự kiện cũ đến sau sự kiện mới không được làm lùi trạng thái một cách máy móc. Ví dụ “đang giao” đến sau “đã giao” của cùng lượt giao không biến đơn lại thành đang giao.
- Một sự kiện bị mâu thuẫn hoặc chưa đủ liên kết đối tượng phải được giữ để xác minh, không gán vào một đơn bất kỳ chỉ vì trùng số tiền.

“Không làm lùi” cũng không có nghĩa bỏ mọi thông tin sửa sai. Nếu đối tác đính chính đã giao nhầm, cần một quyết định điều chỉnh có lý do và vết kiểm tra; không giả vờ dữ kiện ban đầu chưa từng tồn tại.

### 9.3. Nội dung tối thiểu của một quy tắc chuyển

Đối với mỗi chuyển trạng thái quan trọng, BA cần mô tả được:

| Thành phần | Ví dụ với hủy một đơn vị A |
|---|---|
| Chủ thể và phạm vi | Dòng A, một đơn vị chưa bàn giao; không phải toàn đơn |
| Ai hoặc nguồn nào xác nhận | Khách gửi yêu cầu; hệ thống/nhân viên có quyền quyết định kết quả |
| Điều kiện trước | Lượng có thể hủy còn ít nhất một; yêu cầu chưa được giải quyết |
| Kết quả trực tiếp | Tăng lượng hủy một, ghi lý do và thời điểm quyết định |
| Tác động kéo theo | Giải phóng lượng giữ tương ứng; tạo nghĩa vụ hoàn nếu đã thu |
| Điều bị chặn | Không bàn giao chính phần đã hủy; không hoàn vượt phần được duyệt |
| Kết quả khi gửi lại | Trả lại quyết định cũ, không hủy hoặc hoàn thêm |
| Bằng chứng nghiệm thu | Lượng theo dòng, khoản giữ, nghĩa vụ tiền, lịch sử quyết định và thông báo khách khớp nhau |

## 10. Tổng hợp cho khách và vận hành mà không làm mất chi tiết

### 10.1. Nhãn chính chỉ là bản tóm tắt

Một màn hình khách hàng có thể ưu tiên một nhãn chính, nhưng nên giữ nhãn phụ và chi tiết. Ví dụ:

```text
Đã giao phần hàng còn lại
Đã hủy: 1 × A
Đang xử lý trả: 1 × B
Đã hoàn: 270.000 đồng; đang hoàn: 180.000 đồng
```

Nhãn “đã hoàn tất” đứng một mình không giúp khách biết 180.000 đồng còn đang chờ. Ngược lại, “đang trả hàng” đứng một mình có thể khiến khách tưởng mọi sản phẩm đều phải gửi lại.

Nên viết quy tắc hiển thị riêng: điều kiện chọn nhãn chính, thông tin nào luôn phải hiện và hành động nào được phép. Không dùng nhãn chính để quyết định thay các điều kiện nghiệp vụ. Nút “hủy” phải kiểm tra lượng có thể hủy và quyền hiện hành, không chỉ kiểm tra màn hình có chữ “đang xử lý”.

### 10.2. Ví dụ quy tắc tổng hợp có kiểm chứng

| Dữ kiện | Kết quả tổng hợp hợp lý | Thông tin vẫn phải giữ |
|---|---|---|
| Có lượng đã giao, có lượng còn chưa giao sau khi trừ hủy | Đã giao một phần | Dòng/kiện còn lại và lý do chưa giao |
| Mọi lượng chưa hủy đều đã giao | Đã giao đủ phần hàng còn hiệu lực | Có hủy một phần hay không; tiền và hậu mãi riêng |
| Toàn bộ lượng hủy trước bàn giao | Đã hủy toàn bộ | Khoản đã thu, nghĩa vụ hoàn và tiến độ hoàn |
| Cam kết gốc đã đóng, còn hồ sơ trả đang hoạt động | Cam kết gốc đã hoàn tất; hậu mãi đang xử lý | Không đổi hàng đã giao thành chưa giao |
| Đã thu, có nghĩa vụ hoàn chưa thanh toán xong | Đã thu; còn phải hoàn số tiền cụ thể | Khoản hoàn thành công và khoản đang chờ riêng |
| Một kiện giao thành công, kiện khác báo thất bại | Giao một phần; một phần gặp sự cố | Không gộp thành thất bại toàn đơn |

Bộ phận vận hành cần thấy được ngoại lệ ngay cả khi nhãn chính đã ở trạng thái cuối. Đơn bị từ chối nhưng có tiền thu đến muộn phải vào danh sách cần xử lý tiền; đơn đã giao nhưng thiếu xác nhận thu hộ phải vào danh sách cần đối soát COD. Lọc chỉ theo trạng thái thương mại sẽ bỏ sót cả hai.

### 10.3. Quyền lợi khách hàng không được suy từ chữ “đóng”

Các câu hỏi như “còn được trả không?”, “được hoàn bao nhiêu?” và “có thể hủy phần nào?” phải tính từ dòng hàng, lịch sử giao, lượng đã dùng quyền, chính sách áp dụng tại thời điểm liên quan và giá trị đã phân bổ. Đóng cam kết giao hàng không tự làm hết thời hạn trả; đang có hồ sơ trả không tự cấp quyền hoàn tất cả phí.

## 11. Sản phẩm mẫu: hủy một đơn vị rồi trả một dòng khác

### 11.1. Dữ kiện đầu vào và căn cứ tiền

Đây là tình huống giả định độc lập, không đại diện chính sách bắt buộc của cửa hàng khác. Đơn `EC-204` có hai dòng:

| Dòng | Lượng đặt | Đơn giá trước giảm | Thành tiền trước giảm | Giảm được phân bổ | Tiền hàng sau giảm |
|---|---:|---:|---:|---:|---:|
| A | 2 | 300.000 | 600.000 | 60.000 | 540.000 |
| B | 1 | 200.000 | 200.000 | 20.000 | 180.000 |
| Tổng hàng | 3 | | 800.000 | 80.000 | 720.000 |

Phí giao hàng là 30.000 đồng. Khách đã trả trước và được xác nhận thu **750.000 đồng**. Mỗi đơn vị A được phân bổ giá trị 270.000 đồng; B là 180.000 đồng. Mã ưu đãi được phép giữ nguyên khi hủy/trả một phần, không tính lại ngưỡng. Phí giao hàng không được hoàn trong tình huống này. Không có khoản phí, thuế hay khấu trừ nào khác.

### 11.2. Diễn biến và trạng thái đúng ở từng thời điểm

| Mốc | Thương mại | Thanh toán | Thực hiện | Hậu mãi |
|---|---|---|---|---|
| T0: nhận yêu cầu | Chờ xác nhận | Chưa thu | Chưa giữ | Không có hồ sơ |
| T1: giữ đủ và xác nhận | Đã xác nhận 2 A, 1 B | Đang chờ kết quả trả trước | Đang giữ 2 A, 1 B | Không có hồ sơ |
| T2: xác nhận khoản thu | Không đổi | Đã thu 750.000 | Đủ điều kiện tiền để tiếp tục theo chính sách | Không có hồ sơ |
| T3: duyệt hủy 1 A trước bàn giao | Vẫn xác nhận phần còn lại; hủy 1 A | Có nghĩa vụ hoàn 270.000, chưa hoàn | Giải phóng 1 A; còn giữ 1 A, 1 B | Không cần hồ sơ trả cho lượng đã hủy trước giao |
| T4: hoàn 270.000 thành công | Không đổi | Đã hoàn 270.000; thực thu ròng 480.000 | Không đổi do sự kiện tiền | Không đổi |
| T5: bàn giao B trước | Không đổi | Không đổi | B đã bàn giao; A còn chuẩn bị | Không có hồ sơ |
| T6: B giao thành công | Chưa đóng vì A chưa giao | Không đổi | Đã giao 1 B; còn 1 A chưa giao | B có thể bắt đầu được xét quyền trả theo chính sách |
| T7: A còn lại giao thành công | Đóng cam kết gốc khi không còn ngoại lệ | Thực thu ròng vẫn 480.000 | Đã giao đủ phần không hủy | Chưa có hồ sơ hoạt động |
| T8: duyệt cho gửi trả B | Cam kết gốc vẫn đóng | Chưa tạo thêm nghĩa vụ hoàn chỉ từ mốc này | Lịch sử đã giao không đổi | Chờ nhận 1 B |
| T9: kho nhận B, kiểm tra đạt, duyệt hoàn | Không đổi | Tổng nghĩa vụ hoàn là 450.000; còn phải hoàn 180.000 | Nhận trả 1 B; tồn bán phụ thuộc kiểm tra nhập lại | Đang thực hiện nghĩa vụ hoàn 180.000 |
| T10: khoản 180.000 đang xử lý | Không đổi | Hoàn thành công vẫn 270.000; đang xử lý 180.000 | Không đổi | Chưa kết thúc nghĩa vụ tiền |
| T11: khoản 180.000 hoàn thành công | Không đổi | Hoàn thành công tổng 450.000; thực thu ròng 300.000 | Lịch sử giao và nhận trả giữ nguyên | Có thể kết thúc hồ sơ nếu không còn nghĩa vụ khác |

Ở T6, đơn không được báo “đã giao đủ” chỉ vì sự kiện mới nhất là giao B. Ở T8, không được báo “đã hoàn B” vì mới cho phép gửi trả. Ở T10, không được tính tổng hoàn thành công thành 450.000 đồng vì một khoản vẫn chờ kết quả.

### 11.3. Đối chiếu số lượng và tiền cuối tình huống

| Dòng | Đặt | Hủy trước bàn giao | Đã bàn giao lũy kế | Đã giao lũy kế | Nhận trả sau giao |
|---|---:|---:|---:|---:|---:|
| A | 2 | 1 | 1 | 1 | 0 |
| B | 1 | 0 | 1 | 1 | 1 |

B không có lượng “đã giao bằng 0” sau khi trả. Một đơn vị B đã thực sự giao, rồi thực sự được nhận lại. Lịch sử này cần cho đối soát giao hàng, quyền trả và xử lý khiếu nại.

Đối chiếu tiền:

```text
Thu ban đầu                         = 750.000
Hoàn do hủy 1 A                     = 270.000
Hoàn do trả 1 B                     = 180.000
Tổng hoàn thành công                = 450.000
Tiền thực thu ròng                  = 750.000 - 450.000 = 300.000
Giá trị hàng A khách giữ            = 270.000
Phí giao hàng không hoàn            =  30.000
Giá trị còn giữ theo chính sách     = 300.000
```

Số tiền khớp không đủ để kết luận mọi nghiệp vụ đều đúng: vẫn phải kiểm tra chỉ giải phóng một A, chỉ nhận trả một B, khoản hoàn không lặp và hồ sơ hậu mãi đúng người, đúng dòng. Ngược lại, số lượng khớp không đủ nếu khách vẫn còn khoản phải hoàn.

### 11.4. Bản bàn giao quy tắc và lý do thiết kế

Bộ bảng diễn biến, đối chiếu số lượng và đối chiếu tiền ở trên là sản phẩm đầu ra của ca `EC-204`. Để dùng làm đặc tả kiểm thử, bàn giao thêm bốn quyết định thiết kế sau:

| Quyết định | Vì sao chọn | Quy tắc có thể kiểm chứng |
|---|---|---|
| Giữ lịch sử giao riêng với nhận trả | B đã giao rồi mới quay về; sửa lượng giao sẽ làm sai quyền trả và bằng chứng vận chuyển | T11: B vẫn có `Q_da_giao = 1`, đồng thời `Q_tra_nhan = 1`; không còn quyền mở thêm hồ sơ trả cho chính đơn vị B đã xử lý |
| Giữ nghĩa vụ hoàn tách khoản hoàn thành công | Đội vận hành phải biết đang nợ 180.000 dù khoản hủy A đã hoàn xong | T10: tổng nghĩa vụ 450.000, thành công 270.000, đang xử lý 180.000; không kết thúc hồ sơ B chỉ từ việc gửi lệnh hoàn |
| Đóng cam kết gốc không đóng quyền hậu mãi | A và B đã được giao đủ phần không hủy ở T7, nhưng B vẫn có thể được xét trả | Cho phép xét hồ sơ B ở T8 theo chính sách, không mở lại lượng phải giao hoặc đổi lịch sử thương mại thành chưa xác nhận |
| Tính quyền lợi theo đơn vị đã phân bổ | Một A chỉ có giá trị sau giảm 270.000; dùng giá danh mục sẽ trả thừa 30.000 | Quyết định hủy A liên kết đúng một đơn vị và nghĩa vụ 270.000, không lấy toàn giá niêm yết 300.000 |

**Nhánh ngoại lệ cùng ca:** ở T10, nhà cung cấp thông báo khoản hoàn 180.000 thất bại. Khi đó tổng hoàn thành công vẫn 270.000 và còn phải hoàn vẫn 180.000; hồ sơ B tiếp tục mở, có người phụ trách xử lý tiền. Chỉ khi kết quả thất bại được xác minh là cuối cùng mới thực hiện lần thử phù hợp cho **cùng nghĩa vụ**; không nhân nghĩa vụ 180.000 thành hai khoản nợ. Nếu kết quả còn chưa rõ hoặc mâu thuẫn, phải đối soát trước khi thử tiếp để tránh hoàn hai lần. Sau một kết quả hoàn thành công hợp lệ, đưa tổng hoàn về 450.000, thực thu ròng 300.000; thông báo thành công lặp không làm thay đổi số này.

Ba tiêu chí đầu-cuối của nhánh ngoại lệ:

1. **Cho trước** khoản hoàn B đang chờ, **khi** chưa có kết quả cuối cùng, **thì** giữ nghĩa vụ và số tiền đang xử lý, không tạo thêm một khoản hoàn độc lập để “thử cho chắc”.
2. **Cho trước** thất bại cuối cùng đã xác minh và chưa có khoản khác xử lý cùng nghĩa vụ, **khi** lập lần thử thay thế, **thì** lần thử mới vẫn liên kết một nghĩa vụ 180.000, còn lịch sử thất bại được giữ lại.
3. **Cho trước** lần thay thế đã thành công, **khi** nhận lại thông báo thành công của giao dịch đó, **thì** tổng hoàn vẫn 450.000 và hồ sơ chỉ kết thúc nếu không còn nghĩa vụ khác.

## 12. Tiêu chí nghiệm thu theo rủi ro nghiệp vụ

### 12.1. Ma trận nghiệm thu theo rủi ro nghiệp vụ

Các tiêu chí sau dùng chính sách và thuật ngữ của bài. Mỗi tiêu chí kiểm tra kết quả ở nhiều trục thay vì chỉ nhìn một nhãn:

| Mã | Cho trước / Khi | Kết quả phải quan sát được |
|---|---|---|
| AC-01 | Một sản phẩm cuối; hai người đồng thời đặt; phải giữ thành công trước xác nhận | Chỉ một đơn nhận xác nhận bán sản phẩm đó; tổng giữ hiệu lực không vượt một; bên còn lại có kết quả thiếu hàng rõ ràng |
| AC-02 | Cùng mã chống lặp, cùng giỏ được gửi hai lần do mất mạng | Chỉ một đơn, một lượng giữ và không phát sinh thu trùng từ việc tiếp nhận lại; lần hai trả cùng kết quả |
| AC-03 | Mã chống lặp đã dùng cho giỏ A, khách gửi lại mã đó với giỏ khác | Không sửa âm thầm đơn cũ hoặc tạo đơn mới như thể cùng yêu cầu; trả xung đột theo hợp đồng |
| AC-04 | Một lần thu thành công được thông báo hai lần | Tổng thu chỉ tăng một lần; giữ nguyên một giao dịch gốc; không nhân đôi hàng được phép giao |
| AC-05 | Lần thử thứ hai đã thu thành công; thất bại của lần đầu đến muộn | Lần đầu vẫn thất bại, lần hai vẫn thành công; tổng hợp không đổi thành chưa thanh toán |
| AC-06 | Đơn đã bị từ chối vì mất giữ chỗ, sau đó có xác nhận thu đến muộn | Ghi khoản thu thật và ngoại lệ cần xử lý; không tự xác nhận lại hoặc bàn giao hàng không còn giữ |
| AC-07 | Dòng A trong EC-204 còn chưa bàn giao, hủy một đơn vị được duyệt | Chỉ tăng lượng hủy A một, giải phóng một A; nghĩa vụ hoàn 270.000; không hoàn 300.000 |
| AC-08 | Cùng yêu cầu hủy A được gửi lại sau khi đã duyệt | Trả quyết định đã có; không hủy thêm A và không tăng thêm nghĩa vụ hoàn |
| AC-09 | Hủy và bàn giao cạnh tranh cho cùng một đơn vị | Không cùng có kết quả hủy trước giao thành công và bàn giao hợp lệ; nhánh không được chấp nhận có lý do hoặc ngoại lệ đối soát |
| AC-10 | Chỉ B đã giao, A còn chuẩn bị trong EC-204 | Tổng hợp là giao một phần; giữ chi tiết A chưa giao; không đóng cam kết gốc |
| AC-11 | Duyệt cho gửi trả B nhưng kho chưa nhận và chưa duyệt hoàn | Hồ sơ chờ nhận; lịch sử giao giữ nguyên; không báo hoàn thành công hoặc tự tăng tồn bán |
| AC-12 | Đã có hồ sơ có hiệu lực dành quyền trả một B; gửi thêm hồ sơ cho chính B | Không chấp thuận lượng vượt quyền còn lại; giải thích phần đã được dành hoặc sử dụng |
| AC-13 | Hoàn 270.000 đã thành công; hoàn 180.000 đang chờ | Tổng đã hoàn là 270.000, còn phải hoàn 180.000; hồ sơ liên quan chưa kết thúc nghĩa vụ tiền |
| AC-14 | Thông báo hoàn 180.000 thành công đến hai lần | Tổng hoàn cuối là 450.000, thực thu ròng 300.000; không phát sinh khoản hoàn thứ ba |
| AC-15 | Đơn COD báo giao thành công nhưng nguồn chưa xác nhận thu hộ | Trục giao phản ánh đã giao; trục tiền giữ trạng thái cần xác nhận/đối soát phù hợp, không tự ghi đã thu |
| AC-16 | Thông báo đang giao của cùng lượt đến sau thông báo giao thành công | Không làm lùi lịch sử giao; ghi nhận sự kiện đến muộn theo quy tắc, không tăng lượng giao |

Bằng chứng nghiệm thu cần đủ để nối quyết định với kết quả: mã đơn, dòng, lượng, mã giữ, kiện, mã khoản thu/hoàn và hồ sơ hậu mãi liên quan. Không cần phơi bày tất cả trên màn hình khách hàng, nhưng người kiểm thử phải xác định được vì sao một nhãn tổng hợp là đúng.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Dùng một chuỗi `MỚI → ĐÃ_TRẢ_TIỀN → ĐÃ_GIAO → ĐÃ_TRẢ_HÀNG` | Trộn bốn câu hỏi vào một nhãn, không biểu diễn được giao một phần hoặc vừa đã giao vừa đang hoàn | Tách bốn trục; chẳng hạn ở T10 vẫn giữ đã giao đủ phần không hủy, đồng thời còn phải hoàn 180.000 |
| Dùng sự kiện đến cuối cùng làm trạng thái cuối cùng | Không phân biệt lần thử và thời điểm hiệu lực; thất bại của lần cũ che khoản thu mới | Gắn mã lần thử/giao dịch/kiện; thất bại của lần thử 1 không xóa khoản thu thành công của lần thử 2 |
| Chỉ lưu tổng tiền cuối, không lưu căn cứ phân bổ ưu đãi | Không giải thích được hoàn một phần; có thể hoàn theo giá niêm yết cao hơn số khách thực trả | Lưu giá và phân bổ lúc đặt; trong EC-204, hoàn một A 270.000 chứ không phải 300.000 |
| Từ chối mọi hậu mãi khi đơn đã đóng | Đồng nhất kết thúc giao với kết thúc quyền lợi, tước quyền trả còn hiệu lực | Kiểm tra cửa sổ trả, dòng và lượng quyền còn lại; T7 đóng cam kết gốc nhưng T8 vẫn xét B |
| Nhận yêu cầu hoàn là ghi hoàn thành công | Lẫn quyết định nợ tiền với kết quả giao dịch; báo khách đã nhận tiền dù giao dịch chưa xong | Tách nghĩa vụ, giao dịch đang xử lý và thành công; T10 hiển thị đã hoàn 270.000 và đang hoàn 180.000 |
| Hủy một phần nhưng giải phóng toàn bộ giữ chỗ | Cập nhật theo đơn thay vì theo lượng; hàng còn phải giao mất bảo đảm | Hủy một A chỉ giải phóng một A; giữ nguyên phần của A còn lại và B, kiểm lại tổng lượng giữ |
| Trả hàng làm giảm lượng đã giao lịch sử | Ghi đè sự thật đã xảy ra, dễ cho dùng quyền trả lần nữa | B đã giao một và nhận trả một phải có hai đại lượng riêng; trừ quyền đã dùng khi xét hồ sơ mới |
| Đổi mọi sự cố thành một nhãn “lỗi” | Không ghi nghĩa vụ hoặc bên chịu trách nhiệm, bỏ sót tiền dù đơn đã kết thúc giao | Ghi ngoại lệ theo trục và liên kết đối tượng; khoản thu đến muộn của đơn bị từ chối phải có hồ sơ xử lý tiền, không phục hồi đơn |

Một bộ trạng thái tốt không phải bộ có nhiều mã nhất. Nó cho phép trả lời chính xác: cửa hàng đang hứa gì, khách còn nợ hoặc được nhận lại bao nhiêu, phần hàng nào ở đâu và hồ sơ nào còn việc phải làm.

## Bài thực hành

Bốn bài dưới đây độc lập, không cộng dồn số lượng hoặc số tiền giữa các bài. Mức độ tăng từ phân loại sự kiện và chống lặp, đến tính lượng/tiền, rồi thiết kế quy tắc cho ngoại lệ đồng thời. Tự làm phần đề trước khi mở phần đối chiếu.

### Bài 1. Gửi lại yêu cầu mua sản phẩm cuối

**Dữ kiện:** Cửa hàng còn một sản phẩm X có thể bán. Đơn trả trước chỉ được xác nhận sau khi giữ hàng thành công và chỉ bàn giao sau khi thu thành công. Khách An gửi yêu cầu với mã `REQ-A`, lượng một, được giữ thành công nhưng chưa thấy phản hồi vì mất mạng. An gửi lại cùng mã, cùng nội dung. Khách Bình gửi yêu cầu riêng cho một X và không giữ được. Một thông báo thu 500.000 đồng cho Bình đến sau khi yêu cầu của Bình đã bị từ chối. Cửa hàng không có chính sách tự đặt hàng chờ.

**Yêu cầu:** Nêu kết quả tiếp nhận lại của An, kết quả thương mại và thực hiện của Bình, sự thật thanh toán phải giữ, cùng hai điều không được làm. Không cần chọn công nghệ khóa tồn hoặc tích hợp thanh toán.

<details>
<summary>Tự đối chiếu bài 1</summary>

- An nhận lại cùng kết quả/đơn gắn với `REQ-A`; chỉ có một lượng giữ X. Gửi lại không tạo đơn hay khoản giữ mới.
- Bình vẫn bị từ chối trong tình huống đã nêu, không có lượng giữ và không đủ điều kiện giao. Không tự biến yêu cầu của Bình thành hàng chờ.
- Khoản thu 500.000 đồng đến muộn vẫn là một sự thật thanh toán cần ghi nhận, liên kết và đối soát. Với yêu cầu đã bị từ chối, phải xử lý tiền theo chính sách đã phê duyệt, thay vì xóa dấu khoản thu.
- Không xác nhận bán X cho cả An và Bình; không phục hồi Bình chỉ từ thông báo tiền. Cũng không thông báo “đã hoàn” khi chưa có kết quả hoàn thực tế.
- Bằng chứng kiểm tra gồm một đơn/kết quả duy nhất của An, một lượng giữ hiệu lực, kết quả từ chối của Bình và khoản thu đến muộn có ngoại lệ theo dõi.

</details>

### Bài 2. Giao một phần, COD chưa thu và hủy phần còn lại

**Dữ kiện:** Đơn COD có dòng C gồm ba sản phẩm, giá trị phải trả 120.000 đồng mỗi sản phẩm, không giảm giá và không phí giao hàng. Một C đã bàn giao, hai C còn giữ trong kho. Khách yêu cầu hủy hai C còn lại và được duyệt trước bàn giao. Sản phẩm đã bàn giao sau đó giao thành công. Nguồn xác nhận giao không bao gồm xác nhận thu hộ; chưa có nguồn nào khác xác nhận đã thu tiền.

**Yêu cầu:** Tính lượng hủy, lượng đã giao, lượng giữ còn lại, khoản cần thu theo đơn sau hủy. Có phát sinh tiền hoàn không? Được hiển thị “đã thanh toán” và “hủy toàn bộ” không?

<details>
<summary>Tự đối chiếu bài 2</summary>

- `Q_dat = 3`, `Q_huy = 2`, `Q_ban_giao = 1`, `Q_da_giao = 1`, `Q_giu = 0`. Hai lượng giữ đã được giải phóng khi hủy, không phải ba.
- Giá trị cần thu của phần không hủy là `1 × 120.000 = 120.000` đồng. Không có khoản thu thành công nào được xác nhận nên chưa có căn cứ tạo khoản hoàn tiền đã thu.
- Không gọi là hủy toàn bộ. Đúng hơn là đã giao đủ phần hàng còn hiệu lực, kèm hủy hai C; cam kết gốc có thể đóng nếu không còn ngoại lệ theo chính sách.
- Không ghi đã thanh toán chỉ từ xác nhận giao. Cần chờ xác nhận thu hộ/đối soát đúng nguồn và giữ cảnh báo chưa rõ kết quả thu.
- Việc đóng cam kết giao không được xóa nghĩa vụ xác minh 120.000 đồng cần thu.

</details>

### Bài 3. Trả một phần với giảm giá phân bổ và khoản hoàn lặp

**Dữ kiện:** Đơn đã thu đủ có dòng D mua hai sản phẩm, mỗi sản phẩm trước giảm là 250.000 đồng; dòng E mua một sản phẩm 500.000 đồng. Giảm giá đơn 100.000 đồng được phân bổ theo giá trị trước giảm: D nhận 50.000 đồng, E nhận 50.000 đồng. Phí giao hàng 20.000 đồng không hoàn. Mọi hàng đã giao. Khách trả một D, đã nhận và kiểm tra đạt; cửa hàng duyệt hoàn đúng giá trị sau giảm của đơn vị D, không thu hồi ưu đãi. Một khoản hoàn theo quyết định này được thông báo thành công hai lần với cùng mã giao dịch.

**Yêu cầu:** Tính khoản thu ban đầu, số tiền được hoàn, tổng hoàn thành công và tiền thực thu ròng. Nêu lịch sử giao/nhận trả của D sau khi xong và điều kiện kết thúc hồ sơ.

<details>
<summary>Tự đối chiếu bài 3</summary>

- Trước giảm: `2 × 250.000 + 500.000 = 1.000.000` đồng. Sau giảm còn 900.000 đồng; cộng phí 20.000 đồng, đã thu ban đầu **920.000 đồng**.
- D sau phân bổ giảm: `500.000 - 50.000 = 450.000` đồng cho hai sản phẩm, nên một D được hoàn **225.000 đồng**. E sau giảm có giá trị 450.000 đồng.
- Hai thông báo cùng một mã giao dịch chỉ ghi thành công một lần. Tổng hoàn là **225.000 đồng**, không phải 450.000 đồng. Thực thu ròng là `920.000 - 225.000 = 695.000` đồng.
- Kiểm tra chéo: một D khách giữ 225.000 + một E 450.000 + phí không hoàn 20.000 = 695.000 đồng.
- Lịch sử dòng D vẫn có hai đã giao, một đã nhận trả; không sửa thành chỉ giao một. Lượng nhập lại tồn bán phụ thuộc kết quả kiểm tra nhập kho, không suy từ khoản hoàn.
- Hồ sơ có thể kết thúc khi khoản hoàn 225.000 đồng đã thành công và mọi nghĩa vụ khác trong hồ sơ đã được giải quyết. Trùng thông báo không tạo thêm quyền hoàn hoặc thêm lượng trả.

</details>

### Bài 4. Thiết kế kết quả khi hủy cạnh tranh với bàn giao

**Dữ kiện:** Đơn `EC-RACE` đặt hai M, mỗi M có giá trị phải trả 150.000 đồng; không giảm giá, không phí và không thuế cộng thêm. Đã thu trả trước đủ 300.000 đồng. Một M đã bàn giao trong kiện K1, một M đang giữ để chuẩn bị kiện K2. Khách gửi yêu cầu `CANCEL-2` hủy đúng M của K2, cùng lúc kho gửi xác nhận bàn giao K2. Chính sách chỉ cho hủy trước bàn giao. Xét riêng hai nhánh: **H** là quyết định hủy được hệ thống chấp nhận có hiệu lực trước; **G** là bàn giao được chấp nhận trước. Sau đó khách gửi lại `CANCEL-2` cùng nội dung; nhà cung cấp gửi lại xác nhận khoản thu 300.000 với cùng mã giao dịch. Chưa có khoản hoàn nào được thực hiện, chưa M nào được xác nhận giao thành công và không có hồ sơ trả.

**Yêu cầu:** Lập bảng hai nhánh, mỗi nhánh có bốn trục, `Q_huy`, `Q_ban_giao`, `Q_giu`, nghĩa vụ hoàn và thực thu ròng. Viết ba tiêu chí nghiệm thu cho cạnh tranh, gửi lại và bằng chứng thực tế mâu thuẫn. Không chọn công nghệ khóa hay thiết kế API.

<details>
<summary>Tự đối chiếu bài 4</summary>

| Nội dung | Nhánh H: hủy có hiệu lực trước | Nhánh G: bàn giao có hiệu lực trước |
|---|---|---|
| Thương mại | Hủy một M; cam kết một M còn lại chưa đóng vì chưa giao | Không hủy trước giao được M của K2; hai M vẫn thuộc cam kết còn phải giao |
| Thanh toán | Thu thành công 300.000; nghĩa vụ hoàn 150.000, thành công 0; thực thu ròng vẫn 300.000 | Thu thành công 300.000; chưa có căn cứ nghĩa vụ hoàn; thực thu ròng 300.000 |
| Thực hiện | K1 đã bàn giao; chặn bàn giao M đã hủy của K2 | K1 và K2 đã bàn giao; xử lý yêu cầu khách theo phương án sau bàn giao nếu được phép |
| Hậu mãi | Chưa có hồ sơ trả; hoàn do hủy không cần dựng hồ sơ hàng đã giao giả | Chưa có hồ sơ trả; yêu cầu hủy bị từ chối không tự tạo hồ sơ trả đã duyệt |
| Số lượng | `Q_dat = 2`, `Q_huy = 1`, `Q_ban_giao = 1`, `Q_giu = 0`, `Q_da_giao = 0` | `Q_dat = 2`, `Q_huy = 0`, `Q_ban_giao = 2`, `Q_giu = 0`, `Q_da_giao = 0` |

Thực thu ròng nhánh H chưa giảm còn 150.000 chỉ vì đã duyệt hủy: phải có khoản hoàn thành công mới giảm. Gửi lại `CANCEL-2` trả cùng quyết định theo từng nhánh, không hủy thêm M ở K1. Thông báo thu lặp không tăng thu lên 600.000 vì đó vẫn là cùng một giao dịch.

Ba tiêu chí có thể dùng để đối chiếu bài làm:

1. **Cho trước** hai thao tác cạnh tranh cho M của K2, **khi** chốt kết quả hiệu lực, **thì** chỉ có nhánh H hoặc G hợp lệ cho nghiệp vụ hủy trước giao; không có `Q_huy = 1` cùng `Q_ban_giao = 2` trên dòng đặt hai M.
2. **Cho trước** kết quả đã chốt, **khi** nhận lại yêu cầu hủy và xác nhận thu trùng, **thì** số lượng, nghĩa vụ hoàn và tổng thu không tăng; kết quả trả về liên kết quyết định/giao dịch cũ.
3. **Cho trước** nhánh H đã chốt nhưng có bằng chứng K2 thực tế đã rời kho, **khi** phát hiện mâu thuẫn, **thì** ghi ngoại lệ theo đơn, dòng, kiện và quyết định; có người chịu trách nhiệm xác minh/chặn giao hoặc điều chỉnh phù hợp. Không âm thầm ghi thêm bàn giao hợp lệ để làm sai bất biến, cũng không xóa bằng chứng thực tế nhằm báo ca đã xong.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “đã xác nhận đơn” không đủ để kết luận “được bàn giao hàng” trong mô hình trả trước?
2. Một đơn không còn hàng phải giao nhưng còn khoản hoàn đang chờ có nhất thiết phải mở lại cam kết thương mại không? Cần giữ thông tin gì?
3. Vì sao không nên coi trạng thái `FAILED` của một lần thử thanh toán là trạng thái tiền của toàn đơn?
4. Khác biệt giữa “chấp thuận cho gửi trả” và “duyệt hoàn” ảnh hưởng việc kết thúc hồ sơ như thế nào?
5. Vì sao tổng hợp “đã giao đủ” nên xét lượng không hủy, nhưng vẫn phải giữ lượng đặt ban đầu và lượng hủy?
6. Không cho sự kiện cũ làm lùi trạng thái có đồng nghĩa được bỏ mọi thông tin đính chính từ đối tác không?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Xác nhận đơn trả lời cửa hàng đã chấp nhận cam kết bán; bàn giao còn phụ thuộc phần hàng đang có hiệu lực, giữ chỗ và điều kiện thu tiền đã chốt. Khoản ủy quyền hay lần thanh toán đang xử lý chưa thay thế xác nhận thu khi chính sách yêu cầu thu trước.
2. Không nhất thiết. Cam kết giao gốc có thể đã đóng, còn thanh toán phải giữ nghĩa vụ, số đã hoàn và khoản đang chờ; hồ sơ hậu mãi liên quan chưa kết thúc nếu nghĩa vụ tiền thuộc hồ sơ còn dang dở. Mở lại lượng phải giao chỉ để biểu diễn nợ tiền sẽ trộn trục.
3. Một đơn có thể có nhiều lần thử, trong đó lần khác đã thu thành công. Phải giữ kết quả từng lần và tổng hợp khoản thu/hoàn thực tế; một thất bại không xóa tiền thật đã thu ở lần khác.
4. Cho gửi trả xác định khách được gửi lượng hàng nào; duyệt hoàn xác định nghĩa vụ tiền sau căn cứ kiểm tra hoặc nhánh không cần nhận hàng đã công bố. Cả hai vẫn chưa chứng minh tiền đã hoàn thành công, nên chỉ kết thúc khi mọi nghĩa vụ trong phạm vi đã giải quyết.
5. Phần đã hủy hợp lệ không còn phải giao, nên yêu cầu giao toàn lượng đặt sẽ làm đơn không bao giờ hoàn tất. Giữ lượng đặt và lượng hủy giúp giải thích vì sao lượng giao ít hơn ban đầu mà vẫn đúng, đồng thời kiểm tra quyền và nghĩa vụ tiền.
6. Không. “Đến muộn” và “đính chính có căn cứ” khác nhau: thông báo cũ lặp không tự ghi đè kết quả mới, còn đính chính phải qua xác minh, quyết định điều chỉnh và vết kiểm tra. Bỏ mọi đính chính có thể giữ một kết quả sai dù đối tác đã cung cấp bằng chứng sửa sai.

</details>

## Checklist nghiệm thu

- [ ] Mỗi nhãn nêu rõ thuộc đơn, dòng, lần thử, khoản thu/hoàn, kiện hay hồ sơ hậu mãi; không suy rộng trạng thái con thành toàn đơn.
- [ ] Bốn trục thể hiện được đồng thời giao một phần, hủy một phần và còn nghĩa vụ hoàn, không buộc chọn một sự thật duy nhất.
- [ ] Lượng hủy, bàn giao, giao thành công, giữ hiệu lực và nhận trả đáp ứng các bất biến theo dòng; có ca kiểm chứng không dùng tổng đơn để che sai lệch.
- [ ] Đã phân biệt ủy quyền, thu thành công, nghĩa vụ hoàn, hoàn đang xử lý và hoàn thành công bằng số tiền cùng bằng chứng liên kết.
- [ ] Giá trị hủy/trả dùng căn cứ giá và phân bổ lúc đặt; phí, thuế và quy tắc giữ hoặc thu hồi ưu đãi được khai báo đủ để tính lại.
- [ ] Hai người mua sản phẩm cuối chỉ tạo tổng lượng giữ hợp lệ không vượt tồn dành cho bán; thu đến muộn không tự phục hồi đơn thiếu hàng.
- [ ] Yêu cầu đặt/hủy gửi lại cùng nội dung không tạo thêm đơn, lượng hủy hoặc nghĩa vụ; cùng mã nhưng nội dung khác có kết quả xung đột rõ ràng.
- [ ] Thông báo thu/hoàn/giao lặp cùng đối tượng không cộng tiền hoặc lượng lần hai; sự kiện cũ và đính chính được xử lý có phân biệt.
- [ ] Cạnh tranh hủy và bàn giao có đúng một quyết định hiệu lực cho cùng đơn vị; bằng chứng thực tế mâu thuẫn vào luồng đối soát.
- [ ] Ca COD tách xác nhận giao khỏi xác nhận thu hộ; chưa có nguồn xác nhận tiền thì không ghi đã thanh toán hoặc hoàn tiền giả.
- [ ] Trả hàng giữ lịch sử giao, trừ quyền trả đã dành/đã dùng và không tự tăng tồn bán trước kiểm tra nhập lại.
- [ ] Đóng cam kết gốc không xóa quyền hậu mãi; hồ sơ liên quan chỉ kết thúc khi mọi nghĩa vụ đã giải quyết, kể cả khoản hoàn thất bại còn phải xử lý.

## Ghi nhớ

Khi phân tích một đơn bất kỳ, hãy đọc lần lượt bốn câu: **cam kết thương mại còn gì; tiền đã thu/đang nợ ra sao; từng phần hàng đang ở đâu; hậu mãi còn nghĩa vụ nào**. Sau đó mới chọn nhãn tổng hợp. Nếu không thể giải thích nhãn bằng lượng theo dòng, căn cứ giá và sự kiện đúng đối tượng, mô hình trạng thái đó chưa đủ để vận hành hoặc nghiệm thu.

## Tài liệu tham khảo

Các hệ thống có tên và phạm vi trạng thái khác nhau. Dùng các nguồn chính thức dưới đây để đối chiếu cách tách đối tượng và tiến độ; không coi bộ tên trạng thái của một nền tảng là chính sách mặc định cho bài học. Các liên kết dẫn trang gốc tài liệu để tra cứu theo tên chủ đề, tránh phụ thuộc đường dẫn trang con có thể đổi.

1. [Shopify Help Center](https://help.shopify.com/) — Tra cứu nhóm **Orders**, các chủ đề order status, payment status, fulfillment status, returns và refunds để so sánh trạng thái đơn với tiến độ tiền, giao hàng và hậu mãi.
2. [Stripe Documentation](https://docs.stripe.com/) — Tra cứu **PaymentIntents lifecycle**, **separate authorization and capture**, **refunds** và **webhooks** để phân biệt lần thử, quyền thu, tiền đã thu, hoàn đang xử lý và kết quả được thông báo.
3. [WooCommerce Documentation](https://woocommerce.com/documentation/) — Tra cứu **Managing orders**, **Order statuses** và **Refunding orders** để nhận diện quy ước trạng thái của một nền tảng và kiểm tra điểm cần bổ sung khi phân tích giao hoặc hoàn một phần.
