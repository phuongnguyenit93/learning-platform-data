# Phân tích phân bổ khi một dòng giao thiếu hoặc thay đổi số lượng

> **Trọng tâm bài học:** Phân tích thay đổi lượng theo đúng phần cam kết, giá và nguồn thanh toán đã chốt, rồi xác định phần còn mở, được giao hoặc phải trả lại. **Nguyên tắc cốt lõi:** Giao ít chưa tự trở thành hủy; điều chỉnh hợp lệ không được viết lại lịch sử, đổi chủ một đồng phần dư hoặc tạo thêm quyền hoàn khi yêu cầu được gửi lại.

## Mục tiêu học tập

- Phân biệt thiếu khi soạn, giao nhiều đợt, hủy trước giao và chênh lệch sau nhận bằng bằng chứng cùng phạm vi lượng.
- Tính giá trị điều chỉnh từ phân bổ gốc đến đơn vị, lớp giá và từng nguồn đáp ứng, kể cả phần dư một đồng.
- Thiết kế kết quả cho thay đổi trước và sau chấp nhận mà không tính lại cam kết cũ ngoài chính sách.
- Đối chiếu nghĩa vụ còn giữ, phần đã hoàn và phần chưa rõ khi giảm lượng nối tiếp hoặc hủy nốt toàn đơn.
- Viết tiêu chí nghiệm thu bảo toàn lượng, tiền và quyền hàng khi hủy cạnh tranh bàn giao hoặc sản phẩm cuối đã thuộc khách khác.

## 1. Bắt đầu từ phần lượng bị thay đổi, không bắt đầu từ tổng tiền mới

Khách mua ba chiếc cốc cùng loại. Khi soạn hàng, kho chỉ tìm được hai chiếc đủ chất lượng. Nhân viên giảm số lượng trên đơn từ ba xuống hai, hệ thống chạy lại mã giảm toàn đơn rồi báo khách phải trả thêm vì không còn đạt ngưỡng ưu đãi. Cửa hàng đã giao ít hơn nhưng khách lại bị tăng giá phần giữ. Ở một cách xử lý khác, nhân viên hoàn nguyên giá niêm yết cho chiếc thiếu, dù khách chỉ trả giá đã được phân bổ giảm. Tổng tiền hai cách đều có thể nhìn hợp lý trên một màn hình, nhưng không còn giải thích được quyền của từng đơn vị hàng.

Bài học tập trung vào việc giữ liên hệ giữa **lượng đã cam kết, lượng được thực hiện và giá trị tiền của từng phần lượng** khi giao thiếu hoặc thay đổi số lượng. Các kiến thức lập yêu cầu, mô hình quy trình hay viết tiêu chí nghiệm thu BA cơ bản không được trình bày lại. Đích phân tích là một bộ kết quả có thể đối chiếu: món nào còn được giao, món nào đã được chấp nhận hủy, giá trị nào được giữ, giá trị nào phải hoàn và mỗi nguồn thanh toán còn phải xử lý bao nhiêu.

Cần trả lời riêng ba câu hỏi:

1. **Sự thật lượng là gì?** Đang thiếu để soạn, chỉ giao đợt đầu, đã hủy phần còn lại hay khách phản ánh thiếu sau nhận?
2. **Nghĩa vụ giá thay đổi theo chính sách nào?** Tính lại giỏ chưa chốt, giữ giá đơn vị đã cam kết hay chấp nhận một báo giá bổ sung?
3. **Tiền đã được thực hiện tới đâu?** Chưa thu, đã thu đủ, đã hoàn một nguồn hoặc còn một lần hoàn chưa rõ?

Nếu chưa xác định câu thứ nhất, sửa số lượng và chia lại tiền có thể làm mất luôn phần hàng khách vẫn đang chờ. Nếu chưa xác định câu thứ hai, một phép chia đúng vẫn có thể áp dụng sai cam kết. Nếu chưa xác định câu thứ ba, số tiền được quyền nhận lại sẽ bị nhầm với tiền đã về khách.

## 2. Phân loại “giao thiếu” và “đổi số lượng” trước khi điều chỉnh

### 2.1. Những tình huống có cùng con số nhưng khác quyền

| Tình huống quan sát | Điều đã biết | Kết luận chưa được tự suy ra | Phân bổ cần xét |
|---|---|---|---|
| Kho chỉ soạn được 2 trong 3 cốc | Có vấn đề với một đơn vị ở lần soạn này | Khách đã đồng ý bỏ chiếc thứ ba | Giữ ảnh chụp giá; lập phương án cho phần thiếu |
| Đợt đầu giao 2, đợt sau dự kiến giao 1 | Một phần được bàn giao, một phần vẫn mở | Đơn chỉ còn nghĩa vụ 2 cốc | Giá của phần mở vẫn tồn tại theo cam kết |
| Khách đồng ý nhận 2 và hủy 1 trước giao | Một quyết định giảm phạm vi đã có hiệu lực | Khoản hoàn đã thành công | Giảm nghĩa vụ đúng giá của một đơn vị bị hủy |
| Khách yêu cầu giảm 1 nhưng kho đang kiểm tra dừng | Có yêu cầu, chưa có kết luận dừng | Có thể vừa nhả hàng vừa hoàn ngay | Chặn đúng phần đang xét; chưa chốt hủy nếu chưa đủ căn cứ |
| Chứng từ bàn giao là 2 nhưng khách nói nhận 1 | Có chênh lệch bàn giao hoặc nhận hàng | Một đơn vị đặt mua đã bị hủy trước giao | Giữ hồ sơ chênh lệch; xét quyền bù, hoàn hoặc kết luận khác |
| Khách bỏ 1 trong giỏ trước khi chấp nhận giá | Nhu cầu của phiên giỏ chưa chốt đã đổi | Được giữ toàn bộ giá đơn cũ | Tính lại điều kiện theo phiên báo giá mới |
| Khách xin mua thêm 1 sau khi đơn đã chốt | Có một đề nghị tăng lượng | Đã được cấp thêm hàng, thu thêm hoặc sửa giá cũ | Lập phần tăng được chấp nhận cùng giá và nguồn đáp ứng riêng |

Không dùng từ “thiếu” như một trạng thái đủ để điều khiển cả tiền và hàng. Thiếu tồn khả dụng cho người mua mới cũng chưa chứng minh đơn đang xét thiếu hàng: lượng đó có thể đã được giữ đúng cho chính đơn. Phải kiểm nguồn, chất lượng và danh tính quyền giữ trước khi kết luận không thể thực hiện.

### 2.2. Bốn thời điểm làm thay đổi cách tính

- **Trước chấp nhận giá:** giỏ còn là đề nghị. Đổi lượng có thể đổi ngưỡng giảm, bậc giá, phí hoặc điều kiện quà; kết quả mới phải được trình bày trước khi khách chấp nhận.
- **Sau chấp nhận, trước bàn giao:** điều chỉnh theo chính sách đã cam kết và một quyết định hợp lệ về đúng lượng. Không tự coi đây là tính lại giỏ ban đầu.
- **Sau bàn giao một phần:** phần đã giao và phần còn mở có lịch sử khác nhau. Chỉ giảm phần được dừng; phần đã giao muốn trả cần quyền hậu mãi tương ứng.
- **Sau nhận hàng:** phản ánh thiếu, trả hàng hoặc yêu cầu đổi có căn cứ riêng. Không xóa chứng từ bàn giao để làm tổng lượng khớp với một nhãn mới.

Thời điểm áp dụng là thời điểm quyết định nghiệp vụ có hiệu lực, không phải lúc nhân viên mở màn hình. Một yêu cầu hủy gửi trước lúc giao nhưng được kết luận sau đó vẫn cần đối chiếu cuộc cạnh tranh theo chính sách; không mặc nhiên lấy giờ gửi để viết lại hàng đã bàn giao.

## 3. Giữ sổ lượng và sổ quyền không bị phép tính tiền viết đè

### 3.1. Những lượng cần theo dõi

Với một lớp cam kết giá của dòng hàng, đặt:

- `q0`: lượng đã được chấp nhận mua của lớp đó.
- `qG`: lượng đã bàn giao hợp lệ theo bằng chứng thực hiện.
- `qH`: lượng đã được chấp nhận hủy trước bàn giao.
- `qM`: lượng còn mở, chưa bàn giao và chưa hủy.
- `qR`: lượng đã nhận trả hoặc đã chấp nhận trả sau bàn giao, theo định nghĩa trạng thái của hồ sơ hậu mãi.

Trong ví dụ đếm theo đơn vị nguyên và không có thay đổi tăng được chấp nhận:

```text
q0 = qG + qH + qM
0 <= qR <= qG
```

`qR` là một phạm vi thuộc lượng đã giao, không phải một nhóm ngang hàng để trừ lần nữa khỏi `q0`. Đã giao 2 rồi nhận trả 1 không biến lịch sử thành chỉ giao 1. Trạng thái tiền hoàn và kết quả kiểm chất lượng hàng trả cũng không tự quyết định `qR` nếu định nghĩa đang xét là lượng đã nhận vật lý.

Các lượng còn ở mức yêu cầu, như “xin hủy 1” hoặc “đang kiểm tra dừng 1”, cần được lưu riêng với lượng đã chấp nhận hủy. Nếu dùng một cột duy nhất cho cả hai, hệ thống có thể mất quyền giao trước kết luận hoặc nhả tồn cho người khác trong lúc kiện cũ vẫn được bàn giao.

### 3.2. Phạm vi giá của lượng tăng

Khi tăng lượng sau chốt, có thể có nhiều lớp giá trong cùng một dòng hiển thị. Ví dụ hai cốc gốc có thực trả 162.000/chiếc, còn chiếc mua thêm được chấp nhận ở mức 220.000. Giao diện có thể gộp thành “3 cốc”, nhưng dữ liệu tiền phải giữ nguồn của hai lớp; không tự thay cả ba bằng một đơn giá trung bình rồi dùng mức ấy để hoàn.

Có thể biểu diễn bằng các phần lượng logic:

| Phần lượng | Nguồn cam kết | Lượng gốc | Giá thực trả đơn vị | Khi giảm lượng phải xác định |
|---|---|---:|---:|---|
| L10-A | Phiên đơn đã chấp nhận ban đầu | 2 | 162.000 | Hủy/trả phần nào của lớp A |
| L10-B | Báo giá bổ sung đã được chấp nhận | 1 | 220.000 | Hủy/trả lớp B, không lấy trung bình |

Đây là danh tính để bảo toàn tiền, không buộc mỗi sản phẩm vật lý phải có số sê-ri. Chính sách phải chỉ rõ cách chọn phần lượng chưa xử lý khi các vật phẩm giống nhau: chẳng hạn ưu tiên phần mua thêm chưa bàn giao, hoặc một quy tắc khác đã công bố. Không để thứ tự dòng trên màn hình quyết định chiếc nào có giá hoàn cao hơn.

### 3.3. Sổ giữ hàng không phải bản sao của số lượng đặt

Giảm `qM` một đơn vị vì hủy được chấp nhận không đồng nghĩa cộng một đơn vị tốt vào khả dụng trong mọi trường hợp. Cần kết thúc đúng quyền giữ còn hiệu lực, đúng nguồn và đúng lượng. Nếu chiếc thiếu thực tế bị vỡ, kết thúc quyền của đơn không làm chiếc vỡ thành hàng đủ bán. Nếu quyền đã được giải phóng, tác vụ gửi lại không được cộng khả dụng thêm lần hai.

Ngược lại, giao đợt đầu chưa đủ ba chiếc không phải lý do giải phóng quyền của chiếc còn mở. Phần đó còn được giữ bao lâu phải theo chính sách giao sau và cam kết hiện hành, không theo việc màn hình vừa in được một phiếu giao.

## 4. Chốt hợp đồng phân bổ cho thay đổi lượng

Một câu “thiếu thì hoàn tương ứng” chưa đủ để tính. Bản đặc tả cần trả lời các điểm sau bằng chính sách cụ thể.

| Nhóm quyết định | Câu hỏi phải chốt | Vì sao ảnh hưởng kết quả |
|---|---|---|
| Điểm chốt giá | Lúc nào giá và phân bổ được khách chấp nhận? | Phân biệt phiên giỏ mới với điều chỉnh cam kết cũ |
| Phạm vi giảm riêng | Giảm riêng là theo đơn vị, theo dòng hay theo bậc lượng? | Bỏ một chiếc có thể lấy theo phân bổ cũ hoặc thay bậc trước chốt |
| Mã toàn đơn | Sau chốt có giữ giá đơn vị hay tính lại ngưỡng? | Quyết định phần được giữ và giá trị điều chỉnh |
| Phí giao, phí dịch vụ | Phí cố định theo đơn, theo kiện hay theo lượng? Khi nào được hoàn? | Phân bổ phí cho báo cáo không tự quyết định quyền hoàn phí |
| Đơn vị và phần dư | Một đồng lẻ gắn đơn vị nào? Lần giảm sau chọn phần nào? | Tránh hoàn nhiều lần lệch tổng |
| Thẩm quyền đổi lượng | Ai được chấp nhận giao sau, giao ít, thay hàng hoặc hủy? | Kho thiếu không tự thay cho lựa chọn của khách |
| Nguồn thanh toán | Phần giá trị bị giảm do nguồn nào đã đáp ứng? | Xác định hoàn số dư, thẻ hoặc nguồn khác theo đúng hạn mức |
| Lần thực hiện đang chờ | Khi hoàn chưa rõ, phần quyền nào đang được thực hiện? | Tránh vừa thử lại vừa mở hoàn chồng |
| Lượng tăng | Giá phần tăng, điều kiện mã và hạn giữ có kế thừa không? | Không dùng sự tăng lượng để âm thầm đổi giá cũ |
| Cam kết giao | Đã giao một phần có được coi toàn bộ đơn xong không? | Không xóa nghĩa vụ còn mở và trách nhiệm hậu mãi |

Bài này dùng một **chính sách giả định** để minh họa: giá thực trả từng đơn vị được giữ sau chốt; phí giao toàn đơn giữ nguyên khi vẫn giao phần còn lại, hoàn cả phí nếu hủy toàn bộ trước bàn giao; không tự thay hàng hoặc coi khách im lặng là đồng ý nhận ít. Các doanh nghiệp có thể chọn chính sách khác, nhưng phải đặt đúng chính sách vào phép tính và tiêu chí, không đổi quy tắc sau khi sự cố đã xảy ra.

Nếu chính sách yêu cầu tính lại ưu đãi sau hủy, phải đặc tả rõ các thành phần được điều chỉnh, giới hạn, thông tin khách và cách giải quyết trường hợp tiền hoàn không bằng giá đơn vị cũ. Không đưa một khoản “thu hồi mã” ngầm vào ví dụ giữ giá của bài. Hai cách là hai hợp đồng khác nhau.

Luồng quyết định dưới đây dùng để bàn giao quy tắc thay đổi lượng; các nhánh là kết quả nghiệp vụ, không phải chỉ dẫn công nghệ:

```mermaid
flowchart TD
    A["Nhận thông tin thiếu hoặc yêu cầu đổi lượng"] --> B["Xác định phiên cam kết, phần lượng và bằng chứng thực hiện"]
    B --> C{"Đã chấp nhận giá của phần đang xét?"}
    C -->|Chưa| D["Tính phiên giỏ mới và trình lại giá cùng điều kiện"]
    C -->|Rồi| E{"Là giao đợt đầu với phần còn lại vẫn được cam kết?"}
    E -->|Có| F["Giữ phần mở và thời hạn; chưa tạo hủy hoặc hoàn"]
    E -->|Không| G{"Đã có quyết định điều chỉnh hợp lệ cho đúng lượng?"}
    G -->|Chưa| H["Chặn đúng phần rủi ro; xác minh và lấy lựa chọn theo chính sách"]
    G -->|Rồi| I{"Đã bàn giao phần lượng đó?"}
    I -->|Rồi| J["Giữ lịch sử giao; xét chênh lệch hoặc quyền hậu mãi riêng"]
    I -->|Chưa| K["Chốt hủy đúng phần chưa giao; vô hiệu quyền giao và giữ liên quan"]
    K --> L["Dùng giá đơn vị, lớp giá và nguồn gốc để điều chỉnh nghĩa vụ"]
    J --> L
    L --> M{"Có khoản thật và quyền phải trả lại đủ căn cứ?"}
    M -->|Chưa| N["Chỉ sửa nghĩa vụ hợp lệ; đối chiếu tiền hoặc lệnh thu hộ riêng"]
    M -->|Có| O["Tính phần đã hoàn, đang thực hiện và phần mới theo từng nguồn"]
    O --> P["Tra lần hoàn chưa rõ; chỉ thực hiện phần còn được phép"]
    D --> Q["Lưu cùng danh tính quyết định; kiểm quyền hàng trước giao và thông tin khách"]
    F --> Q
    H --> Q
    N --> Q
    P --> Q
```

K chỉ được chốt sau phân xử với bàn giao trên hiện trạng; một lần đọc nhãn cũ không đủ bảo vệ kết quả. Với J, chỉ đi tới L khi quyền hậu mãi đã được xác minh và chấp nhận; phản ánh thiếu không tự chứng minh được hoàn. P giữ nghĩa vụ chưa xong chứ không tự gọi lệnh đã gửi là hoàn thành. Q trả kết quả của cùng yêu cầu đã nhận, không chọn đơn vị kế tiếp để xử lý lại; tìm lại hàng hoặc nhận tiền muộn cũng không tự phục hồi lượng đã hủy.

## 5. Tính điều chỉnh từ ảnh chụp giá đến phần lượng

### 5.1. Bộ số liệu xuyên suốt

Cửa hàng Mộc bán đơn `MOC-Q007`, dùng VND. Mọi khoản cần tính trong ca được nêu ở đây, không cộng thuế hoặc phí ngoài bảng.

- L10 gồm 3 cốc, giá 200.000/chiếc; giảm riêng 20.000/chiếc.
- L20 gồm 2 túi, giá 300.000/chiếc; không giảm riêng.
- Mã ORDER114 giảm cố định 114.000 khi tổng tiền hai dòng sau giảm riêng đạt ít nhất 1.000.000. Phân bổ theo tỷ trọng tiền hàng sau giảm riêng.
- Phí giao toàn đơn 30.000, không tham gia mẫu số phân bổ mã.
- Sau chốt, hủy một phần giữ nguyên giá thực trả đơn vị; không xét lại ngưỡng. Phí không hoàn khi vẫn giao phần còn lại.
- Hai nguồn thanh toán đã được ghi nhận hợp lệ: số dư thanh toán W là 264.000 và thẻ C là 792.000. Chính sách ca phân bổ mỗi phần giá trị của đơn theo tỷ lệ W 25%, C 75%; hoàn phần nào quay về đúng các phần nguồn của phần đó.

| Thành phần | Giá gốc | Giảm riêng | Cơ sở chia ORDER114 | Giảm ORDER114 | Giá trị thực trả |
|---|---:|---:|---:|---:|---:|
| L10: 3 cốc | 600.000 | 60.000 | 540.000 | 54.000 | 486.000 |
| L20: 2 túi | 600.000 | 0 | 600.000 | 60.000 | 540.000 |
| Phí giao | 30.000 | 0 | Không tham gia | 0 | 30.000 |
| Tổng | 1.230.000 | 60.000 | 1.140.000 | 114.000 | **1.056.000** |

ORDER114 của L10 bằng `114.000 × 540.000 / 1.140.000 = 54.000`; L20 nhận 60.000. Mỗi cốc thực trả `(600.000 − 60.000 − 54.000) / 3 = 162.000`; mỗi túi thực trả 270.000.

Không lấy 200.000 giá niêm yết làm giá hoàn một cốc. Cũng không trừ lại 20.000 giảm riêng từ 162.000: mức 162.000 đã là kết quả sau cả hai lớp giảm.

### 5.2. Ma trận nguồn gắn với phần lượng

| Phần giá trị | Tổng thực trả | Nguồn W 25% | Nguồn C 75% |
|---|---:|---:|---:|
| Một cốc của L10 | 162.000 | 40.500 | 121.500 |
| Toàn bộ 3 cốc | 486.000 | 121.500 | 364.500 |
| Một túi của L20 | 270.000 | 67.500 | 202.500 |
| Toàn bộ 2 túi | 540.000 | 135.000 | 405.000 |
| Phí giao | 30.000 | 7.500 | 22.500 |
| Tổng đã đáp ứng | **1.056.000** | **264.000** | **792.000** |

Hai dòng “một cốc” và “toàn bộ 3 cốc” là hai mức nhìn của cùng dữ liệu, không cộng cả hai khi tính tổng. Tương tự với túi. Mỗi phần lượng bị hủy dùng đúng phần của ma trận nguồn, không tùy chọn hoàn tất cả về nguồn thuận tiện nhất.

W ở đây là nguồn thanh toán theo giá trị VND, **không phải giảm giá**. Việc dùng W 264.000 đáp ứng một phần nghĩa vụ 1.056.000; không làm nghĩa vụ giá giảm xuống 792.000. Báo cáo thu thẻ chỉ ghi 792.000, còn sổ đáp ứng đơn ghi cả W và C theo bản chất từng nguồn. Ghi hoàn W là khôi phục số dư đã dùng theo chính sách, không giả vờ có một giao dịch hoàn thẻ cho phần ấy.

### 5.3. Tính giá trị khi giảm một phần lượng

Với chính sách giữ giá đơn vị của ca, khi chấp nhận hủy 1 cốc trước giao:

```text
Giá trị điều chỉnh của cốc:        162.000
Giá trị 2 cốc còn lại:             324.000
Giá trị 2 túi còn lại:             540.000
Phí giao được giữ:                 30.000
Nghĩa vụ phần còn thực hiện:       894.000
```

Phần phải trả lại gồm W 40.500 và C 121.500, tổng 162.000. Giá trị còn được giữ theo nguồn là W 223.500 và C 670.500, tổng 894.000. Bằng chứng khoản thu và lịch sử dùng số dư gốc vẫn được giữ nguyên; điều chỉnh nghĩa vụ không sửa ngược chúng thành “chỉ từng trả 894.000”.

### 5.4. Khi mới giao đợt đầu nhưng chưa hủy

Nếu hai cốc được bàn giao, còn một cốc vẫn trong cam kết giao sau và chưa có quyết định giảm nghĩa vụ, giá trị dòng L10 vẫn 486.000. Có thể quan sát:

- Đã bàn giao L10: 2 cốc, giá trị nguồn 324.000.
- Còn mở L10: 1 cốc, giá trị nguồn 162.000.
- Chưa có quyền hoàn chỉ từ việc đợt đầu chỉ có 2 cốc.

Việc phân chia cho từng lần giao giúp biết giá trị phần nào đã thực hiện, không tự làm số phải trả của toàn đơn giảm. Nếu sau đó khách chọn bỏ chiếc còn mở và quyết định được chấp nhận, lúc ấy mới dùng 162.000 để điều chỉnh theo chính sách. Nếu cửa hàng không thể tiếp tục giao đúng cam kết, phải xử lý lựa chọn và thời hạn với khách theo chính sách, không để phần mở tồn tại vô hạn để né hoàn.

## 6. Bảo toàn phần dư khi thay đổi lượng nhiều lần

Chia đều giá trị dòng rồi làm tròn lại sau mỗi lần giảm là một nguồn lệch tiền phổ biến. Với dòng có 3 đơn vị, giá trị thực trả sau mọi giảm là đúng 100.000, không thể ghi cả ba đơn vị đều 33.333 rồi coi tổng vẫn 100.000.

Ca độc lập này dùng chính sách phân bổ đơn vị ổn định như sau:

| Vị trí logic của đơn vị | Giá trị thực trả | Nguồn W | Nguồn C |
|---|---:|---:|---:|
| U1 | 33.334 | 13.334 | 20.000 |
| U2 | 33.333 | 13.333 | 20.000 |
| U3 | 33.333 | 13.333 | 20.000 |
| Tổng | **100.000** | **40.000** | **60.000** |

Chính sách ca: khi giảm lượng trước giao, chọn từ vị trí chưa xử lý có số thứ tự lớn nhất. U1–U3 là vị trí tiền của phiên đơn đã chốt, không phải thứ tự vật phẩm trong kiện và không thay đổi khi sắp xếp màn hình.

- Lần đầu giảm 1: xử lý U3, giá trị 33.333; W 13.333, C 20.000.
- Lần hai giảm thêm 1 bằng một quyết định mới: xử lý U2, giá trị 33.333; cộng lũy kế 66.666.
- Lần ba xử lý U1: 33.334; lũy kế đúng 100.000.
- Gửi lại quyết định lần đầu vẫn trỏ U3; không được dùng U2 vì U3 đã xử lý rồi.

Nếu chỉ nhìn “hiện còn 2 chiếc, giá dòng 66.667” rồi chia lại thành hai giá mới, phần dư có thể chuyển vị trí và làm một yêu cầu cũ cho kết quả khác. Cần giữ hoặc tái tạo được cùng phân bổ nguồn của phần lượng gốc. Trả hết từng phần phải khớp cả tổng dòng lẫn từng nguồn, không chỉ tổng cấp đơn.

Khi nhiều chương trình giảm, tiền tệ hoặc lớp giá cùng tồn tại, bản đặc tả phải chỉ rõ mức làm tròn và ràng buộc tổng ở từng lớp. Không tự lấy một đồng sai lệch của nguồn thẻ để bù bằng số dư nếu chính sách nguồn không cho phép. Trong bảng trên, mỗi hàng cộng đúng giá trị đơn vị và mỗi cột cộng đúng nguồn gốc, nên nhiều lần giảm lượng vẫn giữ được cả hai bất biến.

## 7. Phân biệt tính lại trước chốt với điều chỉnh hoặc mua thêm sau chốt

### 7.1. Cùng bớt một cốc nhưng khác thời điểm

Dùng số liệu MOC-Q007, xét nhánh **chưa chấp nhận giá**. Khách bỏ một cốc trong giỏ, còn 2 cốc và 2 túi. Giảm riêng vẫn 20.000/cốc, nên cơ sở hai dòng trở thành:

```text
L10: 2 × (200.000 - 20.000) = 360.000
L20: 2 × 300.000            = 600.000
Cơ sở xét ORDER114          = 960.000
```

Phiên mới không đạt ngưỡng 1.000.000. ORDER114 không áp dụng; tổng báo giá mới là `360.000 + 600.000 + 30.000 = 990.000`. Chưa có thu trong nhánh này nên việc bỏ cốc không tự phát sinh hoàn 162.000.

Trong khi đó, nhánh **đã chấp nhận và trả đủ**, sau đó được hủy một cốc theo chính sách giữ giá có nghĩa vụ còn 894.000. Hai con số 990.000 và 894.000 không phải hai cách làm tròn cho cùng một quyết định. Chúng thuộc hai phiên và hai thời điểm cam kết khác nhau. Không được sau sự cố tùy chọn cách đem lại số có lợi cho cửa hàng hoặc cho một báo cáo.

Nếu sửa giỏ đang được tính trong lúc một yêu cầu chấp nhận phiên cũ tới, phải quyết định phiên nào thật sự được khách chấp nhận và có hiệu lực. Cùng mã yêu cầu nhưng nội dung lượng khác là xung đột nội dung, không phải bản gửi lại để ghi đè âm thầm.

### 7.2. Tăng lượng sau chốt cần một phần cam kết mới có thể truy vết

Một ca độc lập chỉ xét L10: đơn đã chấp nhận 3 cốc, mỗi cốc thực trả 162.000. Khách muốn thêm 1 cốc. Giá của phần bổ sung được cửa hàng đề nghị và khách chấp nhận là 220.000, không có giảm khác, không thêm phí giao. Phần tăng có nguồn hàng được cấp hợp lệ và được trả bằng một giao dịch mới, không lấy tiền đang dành cho hoàn.

| Thành phần sau khi bổ sung | Lượng | Giá trị hàng | Căn cứ giá |
|---|---:|---:|---|
| L10-A gốc | 3 | 486.000 | 162.000/chiếc đã chốt |
| L10-B bổ sung | 1 | 220.000 | Báo giá bổ sung được chấp nhận |
| Tổng hiển thị của sản phẩm | 4 | **706.000** | Hai lớp giá nguồn |

Đơn giá bình quân `706.000 / 4 = 176.500` có thể hữu ích để xem báo cáo tổng hợp, nhưng không thay căn cứ hoàn. Nếu quyết định hủy đúng chiếc bổ sung chưa giao, giá trị điều chỉnh là 220.000; nếu hủy một chiếc thuộc lớp gốc theo chính sách, giá trị là 162.000. Hai nhánh hủy này thay thế nhau, không cộng vào cùng một quyết định giảm một chiếc.

Bản đặc tả phải nêu rõ phạm vi mà khách yêu cầu giảm và quy tắc chọn lớp nếu các đơn vị giống nhau. Không để nhân viên chọn lớp giá thấp nhất sau khi khách đã trả, cũng không cho khách gửi lại cùng yêu cầu để tiêu thụ thêm một lớp khác. Khi lớp bổ sung bị hủy, hoàn nối về nguồn đã đáp ứng lớp đó; không tự hoàn từ khoản thu gốc chỉ vì cùng mã sản phẩm.

### 7.3. Tăng lượng không tự kéo dài các quyền khác

Một chiếc bổ sung còn phải đạt quyền tồn, thời hạn và điều kiện giao của riêng phần tăng. Đơn gốc có tiền không chứng minh còn hàng để bán thêm. Nếu chiếc cuối đang được giữ cho khách khác, không thể xác nhận lượng tăng chỉ vì khoản thu bổ sung đã tới; tiền được nhận trong ngoại lệ phải có hồ sơ giải quyết riêng.

Việc gộp kiện để giao chung không tự đổi lớp giá hoặc nhân phí. Ngược lại, tách một dòng thành nhiều kiện để thực hiện cũng không cấp thêm mã giảm, thêm lượng hoặc thêm quyền hoàn. Quan hệ từ phần vận hành về lượng và giá nguồn phải còn truy được sau mỗi lần tách/gộp.

## 8. Ví dụ hoàn chỉnh: thiếu một cốc sau thu, giao đúng phần còn lại

### 8.1. Đầu vào và giới hạn của ca chính

Dùng toàn bộ giỏ, giá và ma trận nguồn của MOC-Q007 ở mục 5: tổng 1.056.000, W 264.000 và C 792.000 đã đáp ứng đúng một đơn. Lúc nhận đơn, quyền giữ cho 3 cốc và 2 túi được cấp hợp lệ. Khi kiểm chất lượng trước giao, kho phát hiện 1 cốc không còn đủ điều kiện bán và không có nguồn thay thế trong phạm vi cam kết. Chưa bàn giao bất kỳ đơn vị nào.

Khách được trình bày hai lựa chọn theo chính sách mẫu: nhận 2 cốc cùng 2 túi và hủy chiếc thiếu, hoặc hủy toàn bộ trước giao. Khách **xác nhận lựa chọn nhận phần còn lại**. Quyết định chấp nhận hủy chỉ có hiệu lực sau khi xác minh phần cốc chưa bàn giao và chốt được phạm vi dừng. Cốc hỏng không được nhập lại thành hàng tốt khi kết thúc quyền giữ.

Trong bảng dưới:

- `T` là tổng giá trị thanh toán đã ghi nhận đáp ứng từ W và C của ca; không đồng nghĩa tất cả là tiền thu thẻ mới.
- `F` là giá trị đã hoàn hoặc khôi phục nguồn thành công.
- `N` là nghĩa vụ phải trả lại chưa hoàn thành, gồm cả phần chưa gửi và phần đang thực hiện.
- `D` là giá trị phần đơn cửa hàng được giữ hợp lệ theo chính sách hiện hành, gồm hàng đã hoặc còn được thực hiện và phí được giữ.

Ca không có thu thừa hoặc tiền chưa phân bổ, nên sau quyết định điều chỉnh, có thể đối chiếu `T = F + N + D`. Các ký hiệu này phục vụ bộ số liệu cụ thể; không dùng đẳng thức của ca đã đáp ứng đủ cho một đơn COD chưa thu.

### 8.2. Nhật ký tiền và lượng

Các cột lượng chỉ nói về L10 cốc. L20 luôn có 2 túi còn hợp lệ cho đến lúc được bàn giao. U3 là phần lượng cốc được chọn để hủy theo danh tính nguồn; trong ca này ba cốc có cùng giá 162.000.

| Mốc | Bằng chứng hoặc quyết định | qG | qH | qM | T | F | N | D |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| M0 | Đơn đã nhận, hai nguồn đã đáp ứng đủ; chưa giao | 0 | 0 | 3 | 1.056.000 | 0 | 0 | 1.056.000 |
| M1 | Kho xác minh 1 cốc không đủ chất lượng; đang chờ chọn phương án | 0 | 0 | 3 | 1.056.000 | 0 | 0 | 1.056.000 |
| M2 | Khách chọn nhận phần còn lại; chấp nhận hủy U3 trước giao | 0 | 1 | 2 | 1.056.000 | 0 | 162.000 | 894.000 |
| M3 | Hoàn W 40.500 thành công; hoàn C 121.500 đã gửi, chưa rõ | 0 | 1 | 2 | 1.056.000 | 40.500 | 121.500 | 894.000 |
| M4 | Kiểm hiện trạng rồi bàn giao 2 cốc và 2 túi | 2 | 1 | 0 | 1.056.000 | 40.500 | 121.500 | 894.000 |
| M5 | Có bằng chứng hoàn C 121.500 thành công | 2 | 1 | 0 | 1.056.000 | 162.000 | 0 | 894.000 |
| M6 | Cùng yêu cầu hủy, tin thu và tin hoàn được gửi lại | 2 | 1 | 0 | 1.056.000 | 162.000 | 0 | 894.000 |

M1 chưa tự giảm D hoặc hứa đã hoàn: cửa hàng đang xác minh và lấy lựa chọn, không phải đã hoàn tất điều chỉnh. Tuy nhiên biết thiếu một cốc thì không được dùng D gốc để cho giao đủ ba; phải chặn phần rủi ro trong khi xử lý.

Ở M3, `1.056.000 − 40.500 − 121.500 = 894.000` là giá trị không thuộc nghĩa vụ phải trả khách. Theo chính sách ca, phần tiền này đủ cho phần còn thực hiện; M4 không cần giả rằng hoàn thẻ đã thành công để được xét giao. Quyền hàng và chặn hiện hành vẫn phải được kiểm riêng tại mốc bàn giao.

### 8.3. Sản phẩm bàn giao cuối ca

| Phạm vi | Kết quả cần giải thích được |
|---|---|
| L10 gốc | Mua 3; hủy 1 trước giao; bàn giao 2; không còn lượng mở |
| L20 gốc | Mua 2; bàn giao 2; không hủy hoặc hoàn phần túi |
| Giá gốc của từng phần | Cốc giữ 162.000/chiếc; túi giữ 270.000/chiếc; không tính lại ORDER114 |
| Phần tiếp tục theo nguồn | W 223.500 và C 670.500, tổng 894.000 |
| Phần điều chỉnh theo nguồn | W 40.500 đã khôi phục, C 121.500 đã hoàn; tổng 162.000 |
| Phí giao | Giữ 30.000 vì vẫn giao phần còn lại, theo chính sách đã nêu |
| Quyền kho | U3 mất quyền giao; cốc hỏng không thành tồn tốt; không cấp giữ thứ hai từ tin thu |
| Thông tin khách | Đã hủy 1 cốc; giữ đúng phần còn lại; tiến độ từng nguồn phản ánh bằng chứng |

Năm quyết định làm kết quả nhất quán:

1. **Giữ phần lượng gốc:** U3 có một quyết định hủy; bản gửi lại không chuyển sang U2. Nhờ vậy một lần khách xác nhận không làm mất hai cốc.
2. **Giữ giá đơn vị sau chốt:** 162.000 được dùng cho cả giảm nghĩa vụ và nghĩa vụ hoàn; không tính lại ngưỡng để tăng giá phần khách vẫn nhận.
3. **Giữ ma trận nguồn:** W và C hoàn đúng phần đã đáp ứng U3. Hai tiến độ khác nhau không làm mất một phần quyền hoặc buộc khách nhận toàn bộ về nguồn khác.
4. **Tách tiền khỏi quyền thực hiện:** D đủ không cho kho giao U3; kết thúc quyền cốc hỏng cũng không tạo thêm tồn bán được.
5. **Tách nghĩa vụ khỏi kết quả hoàn:** sau M3 còn N 121.500 dù cửa hàng đã xử lý xong W; chỉ M5 mới kết thúc phần thẻ.

### 8.4. Những nhánh thay thế không cộng vào ca chính

- **Khách chọn chờ chiếc còn lại:** nếu có nguồn và chính sách giao sau được chấp nhận, chiếc đó còn mở; không áp M2 hủy U3 và không tự tạo quyền hoàn 162.000. Thời hạn và trách nhiệm của phần mở phải rõ.
- **Khách chọn hủy toàn bộ trước giao:** D về 0 và tổng quyền trả lại là 1.056.000 theo chính sách hoàn cả phí. Không cộng “hoàn chiếc thiếu 162.000” với một khoản mới 1.056.000 cho cùng tiền gốc.
- **Khách phản ánh thiếu sau khi đã bàn giao đủ theo chứng từ:** đây là hồ sơ chênh lệch thực hiện, không sửa M4 thành chỉ từng giao 1 cốc. Phải xác minh phần tranh chấp và quyền bù/hoàn được chấp nhận; giữ bằng chứng thay vì dùng một phép phân bổ để quyết định sự thật hàng.

## 9. Khi một điều chỉnh mới gặp khoản hoàn đang chờ

Giả sử ca MOC-Q007 mới đến M3, chưa bàn giao; khách và cửa hàng sau đó chấp nhận hủy nốt toàn bộ phần còn lại, đồng thời dừng được việc giao. Đây là nhánh thay thế M4–M6, không phải hủy hồi tố hàng đã giao.

Tại thời điểm chốt hủy toàn bộ:

- Tổng giá trị nguồn gốc T vẫn 1.056.000.
- W đã khôi phục thành công 40.500, nên F bằng 40.500.
- Hoàn thẻ cũ 121.500 còn chưa rõ và vẫn có khả năng hoàn thành.
- D bằng 0 vì không thực hiện đơn và chính sách hoàn toàn bộ cả phí.
- Tổng còn phải trả N là `1.056.000 − 40.500 = 1.015.500`.

Phân rã N theo phần đã dành và phần mới, không cộng nghĩa vụ tổng với các phần của chính nó:

| Nguồn/phần việc | Giá trị | Cách xử lý |
|---|---:|---|
| C: hoàn cốc cũ chưa rõ | 121.500 | Giữ cùng hồ sơ; tra cứu trước khi thử lại |
| W: phần còn lại chưa khôi phục | 223.500 | Là phần điều chỉnh bổ sung được phép theo nguồn |
| C: phần còn lại chưa mở hoàn | 670.500 | Là phần điều chỉnh bổ sung, không bao gồm lại 121.500 |
| Tổng còn phải trả | **1.015.500** | Một nghĩa vụ tổng được phân rã, không ba quyền độc lập cộng thêm lần nữa |

Giá trị phát sinh **thêm** do quyết định hủy phần còn lại là 894.000, gồm W 223.500 và C 670.500. Nếu nhân viên mở lệnh thẻ mới 792.000 trong khi lần cũ 121.500 chưa rõ, tổng khả năng hoàn thẻ sẽ là 913.500, vượt nguồn thẻ 792.000. Vấn đề không được giải quyết bằng việc tạm xóa lần cũ khỏi màn hình.

Đến lúc cả ba phần được giải quyết hợp lệ, tổng khôi phục W là 264.000 và tổng hoàn C là 792.000; toàn bộ giá trị đã được trả lại, D bằng 0. Nếu một lần hoàn thất bại có kết luận, nghĩa vụ tương ứng vẫn tồn tại cho đến khi thực sự giải quyết; chỉ thay đổi phần đang được thực hiện theo căn cứ, không phát thêm một quyền nhận tiền.

Với đơn thu hộ chưa nhận tiền, một thay đổi tương tự chủ yếu làm giảm số phải thu và điều chỉnh lệnh thu cho đối tác. Không có T đã đáp ứng thì không đặt N bằng giá hàng hủy chỉ để áp bảng của đơn trả trước. Phải chờ đối tác xác nhận lệnh hiện hành trước bàn giao theo chính sách; việc gửi yêu cầu giảm số thu chưa chứng minh người giao đã áp dụng. Nếu đối tác đã thu nhầm tổng cũ, cần ghi đủ khoản thật rồi giải quyết phần vượt, không sửa lịch sử thành số đúng mong muốn.

## 10. Các cuộc cạnh tranh và chênh lệch cần phân xử

### 10.1. Hủy phần còn mở cạnh tranh với bàn giao

Cần có hai lịch kiểm thử thay thế nhau cho đúng một đơn vị:

- **Hủy có hiệu lực trước:** đơn vị mất quyền giao; lệnh kho cũ không được bàn giao đơn vị ấy. Chỉ kết thúc phần quyền chưa được tiêu thụ và tính điều chỉnh theo giá nguồn.
- **Bàn giao có hiệu lực trước:** không hủy trực tiếp cùng đơn vị như chưa từng giao. Yêu cầu tiếp theo cần xét luồng trả hoặc xử lý chênh lệch; chưa tự tạo qH và qR cho cùng một hiệu lực.

Bản đặc tả phải yêu cầu một kết quả có thể giải thích tại điểm quyết định chung. Đọc nhãn “chưa giao” trước đó không đủ nếu trong lúc kiểm tra có tác động mới. Khóa nút ở một màn hình cũng không chứng minh hai tab hoặc kho và hỗ trợ đã được phân xử.

### 10.2. Kho xác nhận thiếu rồi tìm lại được hàng

Khi chưa có quyết định điều chỉnh cuối và khách chưa chấp nhận một phương án khác, tìm lại hàng có thể là bằng chứng mới để đánh giá phương án. Khi hủy đã có hiệu lực và hoàn đã được mở, tìm lại hàng không tự khôi phục lượng hoặc hủy khoản hoàn còn có khả năng thành công.

Muốn bán lại cần một quyết định mới hợp lệ về hàng, giá và quan hệ tiền. Không dùng vừa khoản đang hoàn để bảo đảm phần mua mới vừa tiếp tục để khoản ấy hoàn thành. Tương tự, phần bổ sung chưa có quyền hàng không được dùng lượng giữ của khách khác, đặc biệt với sản phẩm cuối.

### 10.3. Thu đủ hoặc thu lần hai sau khi đã giảm lượng

Tin thu lặp của khoản cũ không ghi đè ảnh chụp lượng và giá mới. Một khoản thu thật khác cũng không làm nhu cầu mua quay về lượng ban đầu hoặc nhân đôi. Phải ghi đủ tiền thật, phân bổ theo nghĩa vụ hiện hành và tách phần vượt theo nguồn; không tự thêm một cốc để sử dụng hết tiền.

Nếu nghĩa vụ sau giảm là 894.000 nhưng nguồn cũ sau đó thu theo tổng 1.056.000, phần vượt 162.000 có căn cứ điều chỉnh. Nếu trước đó chưa có bằng chứng thu, không gọi quyền hoàn là đã thực hiện. Nếu hai khoản thu thật cùng xảy ra, mỗi khoản cần danh tính và hạn mức nguồn riêng; không giới hạn tổng trách nhiệm ở giá của một chiếc thiếu rồi bỏ tiền thu đôi còn lại.

### 10.4. Khách nhận ít hơn chứng từ

Giả sử chứng từ nói đã bàn giao 2 cốc, khách báo chỉ nhận 1. Tách ít nhất: lượng được phép giao, lượng kho bàn giao, lượng đối tác xác nhận và lượng khách phản ánh. Giá thực trả giúp tính một phương án sau xác minh, không phải bằng chứng chứng minh khách đúng hay sai.

Nếu sau điều tra chấp nhận hoàn một cốc thiếu trong kiện, liên kết quyền ấy với một phần lượng chưa được giải quyết ở hậu mãi. Không đồng thời ghi hủy trước giao và trả sau giao để được hai lần 162.000. Nếu chọn giao bù, cần quyền hàng và quyết định hậu mãi; không tự xóa giá trị bán của chiếc cũ rồi thu thêm chiếc bù. Hàng thay thế, bù phí hoặc khoản hỗ trợ khác phải được nêu thành quyền riêng có căn cứ, không trộn vào phân bổ gốc.

## 11. Tiêu chí nghiệm thu theo lượng, tiền và nguồn

Các tiêu chí dưới đây dùng chính sách giữ giá của MOC-Q007, trừ khi dòng tiêu chí nêu nhánh khác. Mỗi ca phải có ảnh chụp giá, các khoản đáp ứng nguồn và bằng chứng quyết định tương ứng.

| Mã | Cho trước và sự kiện | Kết quả bắt buộc |
|---|---|---|
| AC01 | L10 chỉ soạn được 2/3, chưa có kết luận phương án | Không tự giảm q0 hoặc coi chiếc còn lại đã hủy; chặn giao vượt lượng đủ điều kiện |
| AC02 | Đã chốt đủ giỏ rồi chấp nhận hủy 1 cốc | D giảm 162.000 còn 894.000; không tính lại ORDER114 |
| AC03 | Bỏ 1 cốc trước chấp nhận giá trong nhánh độc lập | Phiên mới không đạt ngưỡng, tổng 990.000; chưa có hoàn khi chưa thu |
| AC04 | Chấp nhận hủy U3, cùng yêu cầu và nội dung tới lại | qH vẫn 1; không hủy U2, không nhân nghĩa vụ 162.000 |
| AC05 | Cùng mã yêu cầu nhưng lượng hoặc phiên khác | Nhận diện xung đột; không ghi đè quyết định đã nhận bằng nội dung mới |
| AC06 | Hai cốc giao đợt đầu, chiếc thứ ba vẫn được cam kết giao sau | Giá trị 162.000 vẫn thuộc phần mở; chưa tạo hoàn chỉ từ giao đợt đầu |
| AC07 | Hủy thắng trước bàn giao U3 | U3 không được xuất theo lệnh cũ; phần còn lại được đánh giá riêng |
| AC08 | Bàn giao thắng trước yêu cầu dừng của cùng đơn vị | Không ghi hủy trước giao; chuyển đánh giá hậu mãi phù hợp, giữ lịch sử giao |
| AC09 | Hủy cốc theo ma trận W/C | Quyền nguồn là W 40.500 và C 121.500, tổng đúng 162.000 |
| AC10 | W đã hoàn 40.500, C còn chưa rõ | F 40.500, N 121.500; chưa báo hoàn xong toàn bộ hoặc phát lần thẻ mới độc lập |
| AC11 | Hủy nốt toàn đơn ở M3 trước bất kỳ bàn giao nào | D 0, N 1.015.500; phần mới 894.000 không chồng lần C cũ 121.500 |
| AC12 | Gửi lại kết thúc quyền giữ cốc hỏng | Không tăng tồn tốt hoặc nhả thêm lần nữa; đúng nguồn và lượng còn hiệu lực |
| AC13 | Dòng 100.000 có U1/U2/U3 như mục 6, giảm lần lượt | Hoàn 33.333, 33.333, 33.334; trả hết khớp tổng và từng nguồn |
| AC14 | Đổi thứ tự hiển thị hoặc tách dòng để đóng gói | Phần dư, giá và nguồn của từng phần lượng không đổi |
| AC15 | Có lớp gốc 162.000 và lớp bổ sung 220.000; hủy lớp bổ sung | Điều chỉnh 220.000 và đúng nguồn lớp bổ sung, không dùng bình quân 176.500 |
| AC16 | Khách xin tăng lượng nhưng chiếc cuối đã có người khác giữ | Chưa xác nhận phần tăng có hàng; tiền tới không giành quyền của người khác |
| AC17 | Đơn COD chưa thu giảm lượng, đối tác chưa xác nhận lệnh mới | Không tạo hoàn giả; chưa bàn giao theo lệnh thu cũ trái điều kiện ca |
| AC18 | Bản tin thu cũ tới sau khi hủy đã chốt | Không khôi phục lượng hoặc giá ban đầu; tiền thật mới nếu có được đối chiếu theo nghĩa vụ hiện hành |
| AC19 | Khách phản ánh thiếu trong kiện sau bằng chứng bàn giao | Lưu hồ sơ chênh lệch riêng; không vừa hủy trước giao vừa hoàn hậu mãi cùng đơn vị |
| AC20 | Đã giao phần còn lại nhưng hoàn thẻ chưa có kết quả cuối | Phần thực hiện có thể xong; công việc hoàn vẫn mở với người phụ trách và thông tin đúng |

Không nghiệm thu chỉ bằng tổng cuối 894.000. Một hệ thống có thể cho đúng tổng nhưng hoàn sai nguồn, hủy nhầm chiếc thứ hai hoặc cộng cốc hỏng vào tồn tốt. Kết quả cần quan sát đồng thời số lượng, giá nguồn, quyền thực hiện và các lần hoàn.

## 12. Lỗi thường gặp và cách sửa

| Lỗi hoặc biểu hiện | Hệ quả nghiệp vụ | Cách sửa cụ thể |
|---|---|---|
| Sửa số lượng đặt thành số vừa giao | Mất nghĩa vụ phần đang mở, không giải thích được giao sau | Giữ q0 và lịch sử, theo dõi qG/qH/qM riêng |
| Giao ít hơn là tự động hủy phần thiếu | Khách mất lựa chọn chờ hoặc phương án đã được cam kết | Xác minh thiếu và chốt phương án đúng thẩm quyền trước điều chỉnh |
| Sau chốt chạy lại mã như giỏ mới | Giá phần giữ tăng bất ngờ, khác cam kết | Dùng chính sách điều chỉnh sau chấp nhận và giữ phiên giá nguồn |
| Hoàn nguyên giá niêm yết | Hoàn cả tiền khách chưa trả, làm sai giá phần còn lại | Dùng giá thực trả của phần lượng sau các lớp phân bổ |
| Chia lại giá trung bình sau mỗi lần giảm | Một đồng dư đổi chỗ; trả hết vẫn lệch | Lưu vị trí tiền hoặc quy tắc ổn định từ phiên gốc |
| Lấy bình quân của lượng gốc và lượng mua thêm | Hủy sai giá lớp, sai nguồn hoàn | Giữ lớp cam kết và quy tắc chọn phần lượng khi giảm |
| Cùng yêu cầu tới lại tiêu thụ đơn vị chưa xử lý tiếp theo | Một quyết định hủy thành hai, quyền khách thay đổi | Gắn danh tính yêu cầu với chính phần lượng và kết quả đã có |
| Phân bổ phí cho báo cáo là coi phần phí ấy được hoàn | Hoàn phí sai chính sách hoặc nhân phí khi tách kiện | Xét quyền phí độc lập theo nguyên nhân và phạm vi thực hiện |
| Tổng hoàn đúng nhưng chọn nguồn tùy tiện | Hoàn vượt thẻ, mất số dư hoặc không giải thích được nguồn | Nối từng phần lượng về ma trận đáp ứng nguồn đã chốt |
| Gửi hoàn là giảm luôn N và báo khách đã nhận | Che khoản chưa xong, có thể dùng tiền phải hoàn để bảo đảm hàng khác | Chỉ chuyển nghĩa vụ sang F khi có bằng chứng thành công |
| Hủy toàn bộ sau một lần hoàn chờ rồi mở lại tổng gốc | Hai lần hoàn có thể chồng cùng tiền | Tính tổng còn phải trả, phần đang thực hiện và phần mới riêng theo nguồn |
| Kết thúc quyền cốc hỏng là tăng tồn tốt | Bán tiếp hàng không có hoặc không đủ chất lượng | Tách quyền giữ khỏi vật lý và chất lượng; nhả đúng hiệu lực còn lại |
| Tiền đủ là cho tăng lượng hoặc giao phần đã hủy | Bán sản phẩm cuối hai lần, vượt lựa chọn khách | Kiểm quyền hàng và quyết định hiện hành ngoài điều kiện tiền |
| Khách nói thiếu sau nhận thì xóa chứng từ giao | Mất bằng chứng và dễ tạo hai quyền giải quyết | Mở chênh lệch thực hiện, giữ từng nguồn chứng cứ và phạm vi hậu mãi |
| Đơn COD hủy một món cũng tạo hoàn ngay | Trả tiền chưa từng nhận hoặc bỏ lệnh thu sai | Giảm nghĩa vụ và xác nhận lệnh thu hiện hành; chỉ hoàn khi có khoản thật |
| Đóng sự cố khi giao phần còn lại xong | Không ai theo dõi hoàn chưa rõ hoặc quyền còn thiếu | Đóng từng phạm vi theo bằng chứng, giữ chủ việc cho phần chưa hoàn tất |

## 13. Bài thực hành

Tự nộp kết quả trước khi mở mục đối chiếu. Các bài là bốn bộ dữ kiện độc lập; không chuyển tiền, lượng hoặc giả định từ bài này sang bài khác.

### Bài 1. Một chiếc thiếu trước và sau chấp nhận

Giỏ có 3 áo giá 250.000/chiếc và 1 túi giá 250.000. Không giảm riêng. Mã giảm toàn đơn 100.000 áp dụng nếu tiền hàng ít nhất 900.000, phân bổ theo tỷ trọng tiền hàng. Phí giao 25.000 không tham gia giảm. Sau chấp nhận, chính sách giữ giá từng đơn vị khi hủy một phần; phí không hoàn nếu vẫn giao phần còn lại.

Xét hai nhánh thay thế:

- A: khách bỏ 1 áo trong giỏ trước chấp nhận, chưa thu.
- B: khách đã chấp nhận đủ giỏ và trả đủ bằng một khoản thẻ; trước bàn giao, kho xác minh thiếu 1 áo và khách đồng ý nhận phần còn lại, hủy chiếc thiếu. Chưa hoàn gì.

Nộp phân bổ giỏ đủ, số phải trả và quyền hoàn của từng nhánh, lượng từng trạng thái của dòng áo và ba tiêu chí chứng minh không dùng nhầm phiên giá. Giải thích thêm nếu B chỉ giao đợt đầu 2 áo nhưng vẫn cam kết giao chiếc thứ ba, chưa chấp nhận hủy, thì có được tự hoàn cùng giá trị không.

### Bài 2. Phần dư qua ba lần giảm lượng

Dòng có 3 đơn vị, tổng giá thực trả đúng 100.000 VND; không có phí hoặc điều chỉnh khác. Phân bổ gốc: U1 = 33.334 gồm W 13.334 và C 20.000; U2 = U3 = 33.333, mỗi đơn vị gồm W 13.333 và C 20.000. Cả W 40.000 và C 60.000 đã đáp ứng đủ. Chính sách giảm trước giao chọn vị trí chưa xử lý từ U3 xuống U1; tất cả đều chưa giao.

Khách có ba quyết định giảm lượng hợp lệ khác danh tính, mỗi lần 1 đơn vị. Giữa quyết định đầu và quyết định thứ hai, quyết định đầu được gửi lại; màn hình cũng đổi thứ tự dòng. Giả sử mỗi nghĩa vụ hoàn tương ứng được thực hiện thành công trước quyết định mới tiếp theo.

Nộp nhật ký giá trị điều chỉnh, số hoàn lũy kế từng nguồn và giá trị còn giữ sau mỗi tác động. Chỉ ra vì sao gửi lại không phải lần giảm thứ hai và trả hết phải khớp cả hàng lẫn cột nguồn.

### Bài 3. Cùng một sản phẩm nhưng hai lớp giá và hai khoản thu

Đơn gốc có 2 tai nghe, giá thực trả đã chốt 180.000/chiếc; phụ kiện 120.000; phí giao 20.000. Tổng 500.000 đã thu bằng C-A. Sau đó khách chấp nhận mua thêm 1 tai nghe giá 230.000, không có giảm khác hoặc phí tăng; phần bổ sung có nguồn hàng hợp lệ và đã thu riêng bằng C-B 230.000. Tất cả chưa bàn giao. Giá gốc và giá phần bổ sung được giữ theo chính sách sau chốt.

Xét hai yêu cầu hủy thay thế nhau: X hủy đúng 1 tai nghe thuộc lớp gốc; Y hủy đúng tai nghe bổ sung. Các món còn lại vẫn giao, phí 20.000 không hoàn. Không có khoản hoàn trước đó.

Nộp bảng nghĩa vụ gốc, phần tăng, nguồn đáp ứng và giá trị sau hủy của từng nhánh. Tính mức bình quân của riêng tai nghe để minh họa vì sao không lấy nó làm giá hoàn. Viết bốn tiêu chí bao phủ chọn lớp, nguồn hoàn, gửi lại và quyền hàng khi tăng lượng.

### Bài 4. Hủy nốt khi một nguồn hoàn chưa rõ

Đơn độc lập đã được hai nguồn đáp ứng đủ 900.000: W 300.000 và C 600.000. Một phần hàng 180.000 được chấp nhận hủy trước giao; ma trận nguồn của phần đó là W 60.000 và C 120.000. W đã khôi phục thành công 60.000; C 120.000 đã yêu cầu nhưng kết quả chưa rõ. Giá trị phần còn lại là 720.000. Chưa bàn giao phần nào.

Sau đó khách được chấp nhận hủy toàn bộ phần còn lại và kho đã dừng được. Theo chính sách ca, không thực hiện đơn thì hoàn toàn bộ 900.000, gồm phí; không giữ khoản nào. Không có khoản thu, hoàn hoặc điều chỉnh khác.

Nộp tổng còn phải trả, phần đang được thực hiện và phần phát sinh mới theo W/C. Nhận xét đề xuất mở một lần hoàn thẻ mới 600.000 “cho gọn”. Viết bốn tiêu chí nghiệm thu về chuyển phạm vi, nguồn, trạng thái chưa rõ và tác động lặp.

## 14. Gợi ý tự đối chiếu bài thực hành

<details>
<summary>Tự đối chiếu Bài 1: cùng giảm một chiếc nhưng khác phiên</summary>

Giỏ đủ có tiền hàng 1.000.000, đủ mã. Dòng áo nhận giảm 75.000, còn 675.000, tương đương 225.000/áo. Túi giảm 25.000, còn 225.000. Cộng phí 25.000, tổng giỏ đủ là **925.000**.

Nhánh A: tiền hàng phiên mới là 2 × 250.000 + 250.000 = 750.000, không đạt ngưỡng 900.000. Không có mã, cộng phí thành **775.000**. Chưa thu nên chưa có hoàn. Dòng áo của phiên được chấp nhận mới nếu khách tiếp tục chỉ có 2, không phải lấy q0 = 3 của một cam kết chưa phát sinh.

Nhánh B: giá áo hủy là **225.000**. Nghĩa vụ còn giữ là 2 × 225.000 + 225.000 túi + 25.000 phí = **700.000**. Thu lịch sử 925.000, nghĩa vụ hoàn chưa thực hiện 225.000. Sau quyết định trước giao, dòng áo có q0 = 3, qH = 1, qG = 0, qM = 2; khi giao xong phần còn lại thì qG = 2, qH = 1, qM = 0. Không sửa q0 thành 2 để xóa lịch sử.

Ba tiêu chí: (1) A không giữ mã 100.000 khi cơ sở chỉ còn 750.000; (2) B không xét lại ngưỡng để tăng giá phần nhận, quyền hoàn đúng 225.000; (3) cùng quyết định hủy của B tới lại không hủy chiếc thứ hai hoặc mở thêm hoàn. Giá 775.000 trước chốt và 700.000 sau điều chỉnh không mâu thuẫn vì thuộc hai hợp đồng giả định khác nhau.

Nếu chỉ giao đợt đầu 2 áo và vẫn cam kết chiếc thứ ba, chưa có hủy, nghĩa vụ vẫn 925.000. Dòng áo có qG = 2, qM = 1, qH = 0 sau bàn giao đợt đầu; chưa tự tạo hoàn 225.000. Phải theo dõi phần mở theo thời hạn và phương án đã chấp nhận, không tuyên bố toàn bộ đã thực hiện xong.

</details>

<details>
<summary>Tự đối chiếu Bài 2: giữ phần dư và danh tính của lượng</summary>

| Tác động | Đơn vị được xử lý mới | Hoàn tăng thêm | W đã hoàn lũy kế | C đã hoàn lũy kế | Giá trị còn giữ |
|---|---|---:|---:|---:|---:|
| Quyết định đầu | U3 | 33.333 | 13.333 | 20.000 | 66.667 |
| Gửi lại quyết định đầu | Không có | 0 | 13.333 | 20.000 | 66.667 |
| Quyết định thứ hai | U2 | 33.333 | 26.666 | 40.000 | 33.334 |
| Quyết định thứ ba | U1 | 33.334 | 40.000 | 60.000 | 0 |

Tổng hoàn 100.000 gồm đúng W 40.000 và C 60.000. Ba đơn vị bị hủy bởi ba quyết định mới, không phải bốn lần chỉ vì có thêm một lần nhận tin. Đổi thứ tự dòng không đổi giá trị U1/U2/U3 hoặc vị trí đã xử lý.

Nếu phần mềm thay cả ba đơn vị bằng 33.333, trả hết chỉ 99.999. Nếu mỗi lần lại chia phần còn lại mà không giữ quan hệ về gốc, một yêu cầu đã chốt có thể đổi kết quả. Dấu vết đúng gồm danh tính quyết định, phạm vi đơn vị logic, giá trị và phần nguồn đã tiêu thụ.

</details>

<details>
<summary>Tự đối chiếu Bài 3: hoàn theo lớp, không theo bình quân</summary>

Đơn gốc bằng 180.000 × 2 + 120.000 + 20.000 = **500.000**, được C-A đáp ứng. Phần tăng 230.000 được C-B đáp ứng, tổng nghĩa vụ sau tăng là **730.000**. Giá trị riêng tai nghe là 360.000 + 230.000 = 590.000; bình quân 590.000 / 3 = 196.666,666… chỉ là chỉ số tổng hợp, không phải giá cam kết của bất kỳ lớp nào.

| Nhánh thay thế | Phần bị hủy | Giá trị điều chỉnh | Nguồn hoàn | Nghĩa vụ còn lại |
|---|---|---:|---|---:|
| X | 1 tai nghe gốc | 180.000 | C-A | 550.000 |
| Y | Tai nghe bổ sung | 230.000 | C-B | 500.000 |

X giữ một tai nghe gốc 180.000, một tai nghe bổ sung 230.000, phụ kiện 120.000 và phí 20.000, tổng 550.000. Y trở về phần hàng gốc trị giá 500.000. Không áp cả X và Y để trả lời một yêu cầu chỉ giảm một chiếc; nếu khách thực sự hủy cả hai, phải có phạm vi và quyết định tương ứng.

Bốn tiêu chí mẫu: (1) yêu cầu chỉ rõ lớp nguồn hoặc áp đúng quy tắc chọn đã chấp nhận, không tự chọn lớp hoàn thấp nhất; (2) X không dùng C-B và Y không dùng C-A ngoài chính sách; (3) cùng quyết định tới lại giữ cùng lớp và không hủy chiếc tiếp theo; (4) phần tăng chỉ được nhận cam kết khi có quyền hàng hợp lệ, thu C-B không tự cấp sản phẩm cuối đang thuộc người khác. Lệnh hoàn mới gửi chưa phải bằng chứng số đã hoàn thành công.

</details>

<details>
<summary>Tự đối chiếu Bài 4: phần mới không chồng phần đang hoàn</summary>

Sau quyết định hủy toàn bộ, D = 0, tổng đã đáp ứng T = 900.000 và đã khôi phục F = 60.000. Tổng còn phải trả N = **840.000**. Trong N đã có C 120.000 đang được thực hiện nhưng chưa rõ; phần phát sinh mới do hủy phần còn lại là **720.000**.

| Phần còn phải xử lý | W | C | Tổng |
|---|---:|---:|---:|
| Lần cũ chưa rõ | 0 | 120.000 | 120.000 |
| Phần mới của quyết định hủy nốt | 240.000 | 480.000 | 720.000 |
| Còn phải trả theo nguồn | **240.000** | **600.000** | **840.000** |

C còn phải trả 600.000 là tổng gồm lần cũ 120.000 và phần mới 480.000. Nó không cho phép mở thêm một lệnh độc lập 600.000 trong khi lần cũ còn có thể thành công: khi ấy khả năng hoàn thẻ là 720.000, vượt nguồn thẻ 600.000. Tra cứu và điều phối lần cũ, chỉ mở phần còn được phép theo cùng các nghĩa vụ và hạn mức. Sau khi xong toàn bộ, W được khôi phục tổng 300.000, C được hoàn tổng 600.000; phần W 60.000 đã xong không bị ghi lại lần hai.

Bốn tiêu chí mẫu:

1. Hủy nốt trước giao làm D = 0 nhưng không đổi lịch sử T = 900.000 hoặc F = 60.000.
2. Phần mới đúng W 240.000 và C 480.000, không dùng tổng N 840.000 làm một lệnh đơn nguồn.
3. Lần C 120.000 chưa rõ được giữ theo hồ sơ và tra cứu; chưa báo đã hoàn hoặc cấp một quyền 120.000 mới.
4. Gửi lại quyết định hủy nốt, kết quả W hoặc tin hoàn C không tăng giá trị nguồn hay nhả thêm quyền hàng đã kết thúc.

</details>

## 15. Câu hỏi tự kiểm tra

1. Vì sao qR không được cộng ngang hàng với qG, qH và qM khi kiểm tổng lượng đã cam kết?
2. Vì sao tính lại giỏ trước chốt và hủy một đơn vị sau chốt có thể cho hai giá phần giữ khác nhau mà không phải lỗi làm tròn?
3. Một bảng phân bổ phí theo đơn vị có đủ chứng minh hủy đơn vị ấy phải hoàn cả phần phí không? Cần thêm căn cứ nào?
4. Vì sao cùng mã yêu cầu nhưng lượng hoặc lớp giá khác không phải một bản gửi lại được phép ghi đè kết quả cũ?
5. Đã hoàn thành công một nguồn nhưng nguồn còn lại chưa rõ thì những kết luận nào chưa được đưa ra cho khách và cho kho?
6. Kho tìm lại được món sau khi hủy đã chốt có tự cho phép giao món đó hoặc dùng lại tiền đang hoàn để bảo đảm mua thêm không?

<details>
<summary>Mở đáp án 6 câu hỏi tự kiểm tra</summary>

1. qR nằm trong phạm vi đã bàn giao qG theo định nghĩa của bài, không phải lượng mới bên ngoài cam kết. Đã giao 2 rồi nhận trả 1 vẫn có lịch sử qG = 2; cộng qR thêm vào đẳng thức q0 sẽ đếm trùng. Tiến độ hoàn và chất lượng hàng nhận lại còn cần bằng chứng riêng.
2. Trước chốt phải kiểm lại điều kiện của phiên giỏ mới, chẳng hạn mất ngưỡng ORDER114. Sau chốt, chính sách của ca giữ giá đơn vị đã cam kết nên giảm đúng phần lượng gốc. Hai kết quả khác thời điểm và hợp đồng; không được tùy chọn cách có lợi sau khi biết kết quả.
3. Không. Phân bổ giải thích khoản phí quy thuộc phần nào, còn quyền giữ hoặc hoàn phụ thuộc chính sách, nguyên nhân và mốc dịch vụ. Phí giao cố định vẫn có thể được giữ khi giao phần còn lại trong ca, nhưng hủy toàn bộ trước giao lại có chính sách khác; phải nêu nhánh đang áp dụng.
4. Danh tính yêu cầu cũ gắn nội dung, phiên và phần lượng đã nhận. Đổi lượng hoặc lớp là xung đột hoặc một thay đổi mới cần được chấp nhận, không phải lý do viết lại kết quả. Nếu ghi đè, cùng một ý định có thể hủy thêm đơn vị hoặc chuyển nguồn hoàn ngoài cam kết.
5. Chưa báo đã hoàn đủ hoặc xóa phần nghĩa vụ của nguồn còn chờ; cũng không dùng tiền đang phải trả để chứng minh phần khác đủ tiền. Kho vẫn kiểm lượng còn hợp lệ, chặn hiện hành và phần tiền được giữ theo chính sách; một kết quả hoàn không cấp lại quyền giao đơn vị đã hủy.
6. Không. Hủy có hiệu lực đã kết thúc quyền cũ; tìm thấy hàng chỉ tạo thêm dữ kiện để xem xét một thỏa thuận mới. Cần nguồn hàng đủ điều kiện, lựa chọn hợp lệ và quan hệ tiền an toàn; lần hoàn cũ còn có thể thành công thì cùng tiền không đồng thời bảo đảm phần mua thêm. Không lấy hàng đã thuộc khách khác.

</details>

## 16. Checklist nghiệm thu

- [ ] Phân loại thiếu khi soạn, giao đợt đầu, hủy và chênh lệch sau nhận trước khi sửa lượng hoặc nghĩa vụ.
- [ ] Giữ q0 và bằng chứng thực hiện; đối chiếu q0 = qG + qH + qM theo lớp, còn qR nằm trong qG và có định nghĩa trạng thái rõ.
- [ ] Chốt phiên giá, chính sách ngưỡng, phí và điều chỉnh; thử riêng nhánh trước chấp nhận và hủy sau chấp nhận.
- [ ] Tái lập giá từng đơn vị từ giảm riêng, giảm toàn đơn và phần dư gốc; đổi thứ tự hiển thị không thay quyền tiền.
- [ ] Lượng tăng có lớp giá, nguồn tiền và quyết định được chấp nhận riêng; không lấy bình quân để hoàn tùy tiện.
- [ ] Xác minh và chốt đúng lượng chưa giao; hủy cạnh tranh bàn giao chỉ có một kết quả hiệu lực cho cùng đơn vị.
- [ ] Kết thúc đúng quyền giữ còn hiệu lực; cốc hỏng hoặc quyền đã nhả không được cộng thêm vào tồn tốt từ tác vụ lặp.
- [ ] Nối mỗi phần bị điều chỉnh về nguồn đã đáp ứng; tổng hoàn từng nguồn không vượt phần quyền cùng hạn mức nguồn.
- [ ] Hủy nốt sau hoàn một phần tính rõ F, N, phần đang thực hiện và phần mới; không mở lại tổng nguồn trong khi lần cũ chưa rõ.
- [ ] Gửi lại cùng quyết định giữ cùng phần lượng và kết quả; cùng mã khác nội dung được nhận diện xung đột, không hủy đơn vị kế tiếp.
- [ ] Với COD chưa thu, sửa nghĩa vụ và lệnh thu được xác nhận thay vì tạo hoàn giả; tiền thật đến muộn không phục hồi sản phẩm cuối.
- [ ] Đối chiếu cả tiền, lượng, thông tin khách và việc còn mở trước khi đóng; giao phần còn lại xong không che khoản hoàn đang chờ.

## 17. Bản bàn giao phải giữ được cùng một câu chuyện sau mọi thay đổi

Một phân tích hoàn chỉnh phải cho người hỗ trợ, kho, thanh toán và người kiểm thử cùng giải thích được: khách đã chấp nhận mua lượng nào ở giá nào; điều gì thực sự đã giao, đã hủy hoặc còn mở; phần giá trị bị điều chỉnh thuộc đơn vị và nguồn nào; khoản nào đã hoàn thành và khoản nào vẫn đang được giải quyết.

Nên bàn giao tối thiểu bốn sản phẩm liên kết:

- Ảnh chụp giá cùng chính sách về ngưỡng, phân bổ, phí, làm tròn và điều chỉnh sau chốt.
- Nhật ký lượng và quyền theo từng lớp cam kết, có liên hệ đến bằng chứng bàn giao, quyết định hủy và hồ sơ chênh lệch.
- Bảng nghĩa vụ, nguồn đáp ứng, phần được giữ, phần phải trả và các lần hoàn đang có khả năng tác động.
- Bộ ca thay thế nhau trước/sau chốt, hủy/bàn giao, giao sau/hủy phần mở và tiền đến khi nguồn hàng đã thay đổi.

Trước khi kết luận một phương án đã xong, hãy thử giải thích lại nó sau khi có một bản gửi lại, một lần hoàn mất phản hồi và một thay đổi lượng mới. Nếu phải xóa lịch sử, thay giá đơn vị bằng số bình quân tiện dùng hoặc lấy lại sản phẩm cuối của người khác để làm tổng khớp, bản phân bổ chưa bảo toàn được cam kết.

## 18. Tài liệu tham khảo

Các tài liệu dưới đây giúp đối chiếu cách nền tảng biểu diễn lượng, tiền và tiến độ. Chính sách giữ giá, chọn phần lượng và nguồn hoàn của các ca trong bài là giả định đã nêu, không được suy thành hành vi mặc định của mọi nền tảng.

1. [Shopify GraphQL Admin — orderEditSetQuantity](https://shopify.dev/docs/api/admin-graphql/latest/mutations/orderEditSetQuantity): Tra điều chỉnh lượng trong phiên sửa đơn và lựa chọn nhập lại hàng; dùng để tách sửa lượng, lưu thay đổi và tác động tồn thay vì coi chúng là một nhãn tức thời.
2. [Shopify GraphQL Admin — RefundLineItem](https://shopify.dev/docs/api/admin-graphql/latest/objects/RefundLineItem): Tra quan hệ phần hoàn với dòng gốc, lượng, giá trị và chi tiết nhập lại; dùng kiểm yêu cầu giữ dấu vết phần lượng nguồn khi xử lý từng phần.
3. [Stripe Documentation — Refund and cancel payments](https://docs.stripe.com/refunds): Tra hoàn một phần, nhiều lần hoàn theo khoản gốc, giới hạn tổng và trạng thái chưa hoàn tất; dùng đối chiếu nguồn cùng phần đang thực hiện trước khi mở thêm một lần hoàn.
