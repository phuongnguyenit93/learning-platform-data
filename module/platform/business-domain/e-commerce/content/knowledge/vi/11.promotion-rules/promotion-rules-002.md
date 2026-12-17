# Thiết kế giảm theo số tiền, tỷ lệ và mức giảm tối đa

> **Trọng tâm:** Đặc tả giảm số tiền cố định, giảm tỷ lệ và trần tiền trên đúng tập hàng, đơn vị áp dụng và giai đoạn giao dịch. **Nguyên tắc cốt lõi:** Chỉ tính lợi ích sau khi xác định quyền và cơ sở; tiền giảm đã chấp nhận phải được phân bổ ổn định để không nhân trần, thu trùng hoặc hoàn sai từng phần.

## Mục tiêu học tập

- Phân biệt tham số cố định, tỷ lệ, trần, số giảm thô và lợi ích thực được áp dụng.
- Thiết kế riêng tập góp ngưỡng, tập hưởng và cấp trần để cách tách dòng không làm đổi quyền.
- Tính kết quả giảm, phân bổ xuống dòng/lượng và kiểm các biên ngưỡng, trần, làm tròn.
- Kiểm chứng lựa chọn hoặc thứ tự kết hợp bằng bảng quyết định và kết quả tiền có thể đối chiếu.
- Đặc tả điểm cam kết cùng các nhánh tranh quyền cuối, gửi lại, đổi giỏ và hoàn lịch sử.

## 1. Một mức giảm cần có hợp đồng, không chỉ có con số

“Giảm 100.000đ”, “giảm 12%” và “giảm 12%, tối đa 100.000đ” là ba lời hứa khác nhau. Khác biệt không chỉ nằm ở phép trừ. Nhóm triển khai còn phải biết số tiền nào được dùng làm cơ sở, những dòng nào nhận giảm, mức tối đa áp dụng cho một chiếc hay toàn giỏ, và kết quả đã chấp nhận được giữ thế nào khi khách trả một phần đơn.

Bài học tập trung vào thiết kế luật khuyến mãi của thương mại điện tử. Đầu ra cần đủ để nhóm phát triển tính được tiền ở từng dòng, nhóm kiểm thử tái hiện được ca biên và nhóm vận hành giải thích được quyền lợi đã áp dụng. Không mặc định một cấu hình của nền tảng cụ thể là chính sách chung cho mọi cửa hàng.

Sau khi phân tích, người học cần trả lời được năm câu hỏi:

1. Ai, dòng nào và lượng nào có quyền hưởng chương trình?
2. Số tiền nào dùng để xét ngưỡng, số tiền nào dùng để tính giảm?
3. Số tiền cố định, tỷ lệ và trần giảm được tính ở cấp nào?
4. Lượt dùng, tồn hàng và tổng tiền được cam kết tại điểm nào?
5. Khi hủy hoặc trả một phần, khoản được hoàn lấy từ bằng chứng lịch sử nào?

Trong các tình huống dưới đây, số tiền ghi bằng đồng Việt Nam; mọi ngưỡng, mức giảm, điều kiện trả hàng và phí giao đều là **chính sách giả định của bài tập**. Không suy ra đó là quy định pháp luật hoặc mặc định của một hệ thống đang vận hành.

## 2. Tách phạm vi xét điều kiện, phạm vi hưởng và phạm vi giới hạn

### 2.1. Ba tập có thể không trùng nhau

Một chương trình có thể xét tổng tiền hàng của cả giỏ để mở quyền dùng, nhưng chỉ giảm cho hàng của nhà bán S1. Trong tập hàng S1, một số biến thể lại bị loại. Nếu dùng một biến `subtotal` cho mọi việc, chương trình có thể vượt ngưỡng nhờ dòng không được tính hoặc phân bổ giảm vào dòng không được hưởng.

| Phạm vi | Câu hỏi cần trả lời | Ví dụ phải ghi rõ |
|---|---|---|
| Tập góp vào điều kiện | Những dòng/lượng nào được tính cho ngưỡng tiền hoặc lượng? | Chỉ hàng của S1 sau giảm trực tiếp, không tính quà và phí giao |
| Tập được hưởng | Những dòng/lượng nào được nhận số tiền giảm? | Áo và túi thuộc danh sách chương trình, không gồm dòng thẻ quà tặng |
| Đơn vị tính lợi ích | Tính số cố định hoặc tỷ lệ một lần trên đối tượng nào? | Một lần cho toàn tập hưởng trong giỏ, không lặp lại ở từng dòng |
| Đơn vị áp trần | “Tối đa” giới hạn cho đối tượng nào? | Tối đa 100.000đ cho một lần mua của khách, không phải mỗi chiếc |
| Tập phân bổ | Chia kết quả đã tính cho những dòng nào, theo cơ sở nào? | Theo tiền hàng sau giảm trực tiếp của tập hưởng |

Ví dụ: giỏ có 600.000đ hàng S1 và 500.000đ hàng S2. Luật chỉ xét và giảm cho S1, ngưỡng 900.000đ. Tổng giỏ 1.100.000đ **không đủ chứng minh** chương trình đạt ngưỡng; cơ sở đúng chỉ là 600.000đ. Nếu cửa hàng thực sự cho phép hàng S2 góp ngưỡng nhưng không nhận giảm, đó phải là một lựa chọn chính sách khác, được đặt tên và kiểm thử riêng.

### 2.2. Dòng mua phải đủ danh tính

Một dòng hưởng giảm cần gắn với sản phẩm, biến thể, nhà bán hoặc chào bán và đơn vị lượng tương ứng. Hai chiếc áo có cùng tên nhưng khác nhà bán có thể có quyền ưu đãi khác nhau. Một lốc sáu chai cũng không mặc nhiên là sáu “sản phẩm” để nhân mức giảm theo chiếc.

Khi giỏ chứa nhiều dòng cùng một biến thể, cần chốt có gộp lượng trước xét luật hay không. Nếu chỉ tách một dòng hai chiếc thành hai dòng một chiếc đã làm trần giảm nhân đôi, thiết kế đang để cách biểu diễn giỏ thay đổi quyền lợi mà chưa có chính sách cho phép.

### 2.3. Giá tham chiếu không tự trở thành cơ sở giảm

Phân biệt giá niêm yết, giá đang bán và tiền sau giảm trực tiếp. Một thẻ hiện giá gạch ngang 400.000đ, giá bán 300.000đ không có nghĩa mã giảm 10% được tính từ 400.000đ. Nếu chương trình tính từ giá bán thì giảm 30.000đ; nếu còn một giảm dòng được áp trước, cơ sở có thể thấp hơn nữa.

Cơ sở dùng trong phép tính phải có tên nghiệp vụ. Ví dụ: “tiền hàng đủ điều kiện sau giảm trực tiếp, trước mã cấp giỏ, không gồm phí giao”. Chỉ ghi “10% tổng tiền” là chưa đủ để bàn giao.

## 3. Mô hình dữ liệu tối thiểu của một luật giảm

Một bộ cấu hình nên mô tả được ý nghĩa thay vì buộc người đọc đoán từ vài trường số. Không nhất thiết dùng nguyên tên trường sau trong phần mềm, nhưng các ý nghĩa cần hiện diện trong đặc tả.

| Nhóm thông tin | Dữ liệu cần chốt | Lỗi được ngăn |
|---|---|---|
| Danh tính và phiên bản | Mã chương trình, phiên bản, thời điểm công bố | Không biết luật nào đã tạo số tiền cũ |
| Hiệu lực | Mốc bắt đầu, mốc kết thúc, múi giờ, quy tắc dấu bằng | Hai màn hình đánh giá khác nhau tại biên |
| Quyền người mua | Nhóm khách, kênh, thị trường hoặc quyền nhận mã | Có mã nhưng không có quyền vẫn được giảm |
| Phạm vi hàng | Nhà bán, chào bán, SKU, danh sách loại trừ, đơn vị bán | Giảm nhầm nhà bán hoặc nhân sai quy cách |
| Điều kiện | Ngưỡng, cơ sở xét ngưỡng, lượng tối thiểu | Dùng tổng sau giảm để tự xét chính chương trình |
| Dạng lợi ích | Số tiền cố định hoặc tỷ lệ | Vừa trừ số cố định vừa nhân phần trăm ngoài ý định |
| Tham số | Số tiền F hoặc tỷ lệ r; đồng tiền của F và trần C | Trộn đơn vị hoặc hiểu 12 là 1.200% |
| Giới hạn | Trần C và cấp áp dụng; mức nền tối thiểu bằng không | Nhân trần ở từng dòng hoặc tạo tiền hàng âm |
| Kết hợp | Được đi cùng luật nào, thứ tự hoặc cơ sở độc lập | Tính hai luật đúng riêng lẻ nhưng sai tổng |
| Phân bổ | Tập nhận, trọng số, đơn vị tiền, xử lý phần dư | Tổng dòng không khớp hoặc hoàn sai một chiếc |
| Cam kết | Điểm giữ quyền, hạn giữ, sự kiện ghi nhận dùng | Giữ mã nhiều lần hoặc đổi tiền sau nhận đơn |
| Sau mua | Căn cứ hủy/trả, bảo lưu hay điều chỉnh quyền lợi | Tự chạy lại giỏ hiện tại cho đơn lịch sử |

Một giá trị trống cần có nghĩa riêng. `C` không được khai báo có thể nghĩa là không có trần bổ sung, còn `C = 0đ` nghĩa là không có tiền giảm theo cấu hình đó. Không được chuyển cả hai về “không giới hạn”. Tương tự, chưa tìm được giá không được hiểu là dòng có giá bằng không để tiếp tục tính.

Đầu vào âm, tỷ lệ ngoài miền cho phép hoặc trần khác đồng tiền không nên được “sửa hộ” bằng cách chọn số gần nhất. Phải chặn cấu hình hoặc đưa kết quả về trạng thái cần xử lý có nguyên nhân. Quy tắc điều chỉnh giá trị âm trong một chứng từ sau mua là vấn đề khác với việc cho phép chương trình giảm âm tại lúc mua.

## 4. Thiết kế giảm một số tiền cố định

### 4.1. Công thức cơ bản

Ký hiệu:

- `F`: số tiền giảm cố định của một đơn vị áp dụng.
- `M`: giá trị tiền hàng đủ điều kiện còn có thể nhận giảm tại bước đang xét.
- `D`: số tiền giảm thực sự được áp dụng.
- `P`: phần tiền hàng còn phải trả sau chương trình.

Nếu điều kiện đã đạt và toàn bộ tập hưởng dùng chung một mức giảm:

```text
D = min(F, M)
P = M - D
```

Nếu chương trình còn khai báo một trần bổ sung `C`:

```text
D = min(F, C, M)
```

Nếu không đạt quyền hoặc điều kiện, `D = 0`, nhưng kết quả cần có lý do như chưa đạt ngưỡng hoặc không đúng nhóm khách. Trạng thái chưa đủ dữ kiện không được đánh đồng với đã kiểm tra và không đạt.

Ví dụ: giảm 100.000đ cho tập hàng 750.000đ thì `D = 100.000đ`, còn 650.000đ. Với cùng mức giảm nhưng tập hưởng chỉ còn 80.000đ, nếu chính sách cho áp và không đặt ngưỡng lớn hơn, `D = 80.000đ`, còn 0đ. Phần 20.000đ không dùng không tự thành tiền hoàn, tín dụng hoặc quyền chuyển sang phí giao.

### 4.2. Giảm cho giỏ khác với giảm cho từng đơn vị

Luật “giảm 20.000đ mỗi chiếc, tối đa ba chiếc” trên một dòng năm chiếc tạo quyền giảm cho ba chiếc, không phải giảm một lần 20.000đ cho cả dòng và cũng không phải 100.000đ. Cần xác định những chiếc được hưởng nếu một SKU có các mức giá khác nhau hoặc nếu chọn theo giá cao/thấp.

Luật “giảm 20.000đ cho mỗi dòng” có rủi ro bị nhân lợi ích khi tách dòng. Nếu ý định là giảm theo SKU đã gộp, hãy ghi “mỗi SKU đủ điều kiện trong một lần mua”, không dùng từ “dòng” như một lối tắt kỹ thuật.

### 4.3. Ngưỡng cần được kiểm tra trước lợi ích của chính luật

Giả sử giảm 100.000đ cho tiền hàng từ 500.000đ, cơ sở trước chính khoản giảm này. Một giỏ 500.000đ đạt và còn 400.000đ. Không được nhìn 400.000đ rồi kết luận giỏ mất ngưỡng, bỏ giảm, thấy giỏ lại đủ và lặp vô hạn.

Nếu ngưỡng được xét sau một chương trình giảm trực tiếp đã có trước, phải dùng cơ sở sau chương trình trước đó. Ví dụ tiền bán nền 520.000đ đã giảm trực tiếp 30.000đ; cơ sở còn 490.000đ và không đạt ngưỡng 500.000đ của mã cấp giỏ theo chính sách này.

## 5. Thiết kế giảm theo tỷ lệ

### 5.1. Phép nhân phải có cơ sở và đơn vị

Với tỷ lệ `r`, biểu diễn dưới dạng số thập phân, số tiền tính thô là:

```text
D_raw = M × r
```

Ví dụ `r = 12% = 0,12`, `M = 940.000đ`, kết quả thô 112.800đ. Không nhầm “giảm 12%” với “khách trả 12%”; số tiền còn lại trước các thành phần khác là 88% nếu không bị trần hoặc quy tắc khác tác động.

Một hợp đồng tính tỷ lệ phải nêu:

1. Tỷ lệ áp vào giá bán, tiền sau giảm dòng hay cơ sở khác.
2. Tính cho từng chiếc, từng dòng hay tổng tập hàng rồi phân bổ.
3. Tính phần trăm trước hay sau mức giảm cố định được kết hợp.
4. Làm tròn theo quy tắc nào và tại cấp nào.
5. Mức giảm không vượt phần giá trị còn có thể nhận giảm.

Tỷ lệ 100% có thể tạo tiền hàng bằng không nhưng không tự miễn phí giao hoặc bỏ kiểm tra tồn. Tỷ lệ 0% tạo lợi ích bằng không, không phải một chương trình tự động giảm tối đa. Với cấu hình thông thường, tỷ lệ nhỏ hơn 0% hoặc lớn hơn 100% cần bị từ chối; nếu nghiệp vụ có khoản hỗ trợ đặc biệt vượt giá trị hàng, phải mô hình thành quyền riêng thay vì để tiền hàng âm.

### 5.2. Cùng tỷ lệ nhưng khác cơ sở có thể cho tiền khác

Giá hàng 1.000.000đ đã có giảm trực tiếp 60.000đ. Nếu mã 10% tính trên giá bán nền thì giảm 100.000đ; nếu tính trên tiền sau giảm trực tiếp thì giảm 94.000đ. Không thể dùng nhãn “giảm thêm 10%” để thay thế quy tắc thứ tự.

Hai lần giảm 10% liên tiếp trên cơ sở còn lại cũng không phải giảm 20%: 100.000đ giảm lần đầu 10.000đ, còn 90.000đ; lần sau giảm 9.000đ, còn 81.000đ. Chỉ được cộng thành một tỷ lệ chung nếu chính sách thực sự định nghĩa các quyền theo cùng cơ sở và có cơ chế giới hạn phù hợp.

### 5.3. Giá đã gồm thuế và chưa gồm thuế

Không có một cơ sở thuế mặc định cho mọi thị trường. Đặc tả cần nêu mức tiền dùng tính khuyến mãi đã gồm hay chưa gồm thuế theo cấu hình thị trường đã được xác nhận. Các ví dụ chính trong bài dùng giá hàng đã gồm các khoản thuế giả định và không tách thêm thuế; vì vậy không cộng một khoản thuế nữa sau khi đã có tổng.

Nếu một tình huống khác dùng giá chưa gồm thuế, phải chỉ rõ khoản giảm có làm giảm cơ sở tính thuế hay không theo chính sách hợp lệ của tình huống đó. Người kiểm thử cần đối chiếu riêng giá hàng, giảm và thuế, không chỉ thấy tổng cuối khớp rồi kết luận đúng.

## 6. Kết hợp tỷ lệ với mức giảm tối đa

### 6.1. Trần giới hạn tiền giảm, không phải giới hạn tổng giỏ

Với trần `C` và quy tắc làm tròn đã chọn:

```text
D_percent = round_money(M × r)
D = min(D_percent, C, M)
P = M - D
```

Nếu không có trần bổ sung, bỏ thành phần `C`, không thay `C` bằng không. Trần và `M` phải ở cùng đồng tiền, cùng độ chính xác giao dịch. Trong bài, đồng tiền thu là VND và số tiền giao dịch là đồng nguyên; làm tròn nửa lên được dùng ở nơi ví dụ có phần lẻ.

Ví dụ “giảm 20%, tối đa 50.000đ”:

| Cơ sở M | 20% của M | Giảm thực D | Tiền hàng còn lại | Giải thích |
|---:|---:|---:|---:|---|
| 100.000đ | 20.000đ | 20.000đ | 80.000đ | Chưa chạm trần |
| 250.000đ | 50.000đ | 50.000đ | 200.000đ | Vừa chạm trần |
| 400.000đ | 80.000đ | 50.000đ | 350.000đ | Trần giữ mức giảm ở 50.000đ |
| 0đ | 0đ | 0đ | 0đ | Không sinh quyền nhận tiền từ phần trần chưa dùng |

Ở giỏ 400.000đ, tỷ lệ giảm hiệu dụng là 12,5%, dù thông số chương trình là 20%. Giao diện nên trình bày “20%, tối đa 50.000đ”, kèm số giảm thật; không hứa rằng toàn bộ giỏ luôn giảm đúng 20%.

### 6.2. Điểm chạm trần là một vùng kiểm thử

Nếu `r > 0`, điểm chạm trần theo phép tính chưa làm tròn là `M = C / r`. Ví dụ tỷ lệ 15%, trần 90.000đ có điểm chạm danh nghĩa 600.000đ. Kiểm thử cần có dưới, bằng và trên mốc, đồng thời có đầu vào làm phát sinh phần lẻ.

| M | Tính thô 15% | Sau làm tròn nửa lên | Sau trần 90.000đ |
|---:|---:|---:|---:|
| 599.990đ | 89.998,5đ | 89.999đ | 89.999đ |
| 600.000đ | 90.000đ | 90.000đ | 90.000đ |
| 600.010đ | 90.001,5đ | 90.002đ | 90.000đ |

Đừng chỉ kiểm các giá trị đẹp. Với tỷ lệ 10%, trần 10.000đ, cơ sở 99.995đ cho kết quả thô 9.999,5đ và làm tròn thành 10.000đ. Số giảm hiển thị có thể đã bằng trần trước điểm chạm danh nghĩa 100.000đ. Đó là hệ quả của hợp đồng làm tròn, không phải bằng chứng chương trình lấy sai tỷ lệ.

### 6.3. Trần theo chiếc, dòng và giỏ cho kết quả khác

Giỏ gồm ba A giá 200.000đ/chiếc và một B giá 400.000đ, tất cả đủ điều kiện; không có giảm khác, thuế tách hoặc phí. Cùng nhãn “30%, tối đa 50.000đ” nhưng ba cấp trần tạo ra:

| Cấp tính và áp trần | Kết quả giảm | Tổng giảm | Tiền hàng phải trả |
|---|---|---:|---:|
| Mỗi chiếc | Mỗi A giảm min(60.000, 50.000); B giảm min(120.000, 50.000) | 200.000đ | 800.000đ |
| Mỗi dòng sau gộp SKU | Dòng A giảm min(180.000, 50.000); dòng B giảm min(120.000, 50.000) | 100.000đ | 900.000đ |
| Toàn tập hưởng trong giỏ | min(300.000, 50.000) | 50.000đ | 950.000đ |

Cả ba có thể là chính sách hợp lệ nếu cửa hàng chọn rõ, nhưng không thể dùng thay nhau trong các màn hình. Khi chọn trần cấp giỏ, chỉ tính một kết quả 50.000đ rồi phân bổ; không cho mỗi dòng tính lại trần.

### 6.4. Trần một lần mua không phải ngân sách toàn chiến dịch

“Tối đa 100.000đ cho mỗi lần dùng” khác với “còn 100.000đ ngân sách của chiến dịch”. Cũng khác với giới hạn một lần dùng mỗi khách hoặc giới hạn số hàng được bán trong đợt. Các quyền có thể cần được giữ và ghi nhận cùng điểm chấp nhận, nhưng phải có số đo và bằng chứng riêng.

Nếu chương trình chỉ còn một lượt, hai giỏ xem trước có thể cùng hiện đủ điều kiện. Chỉ khi chấp nhận mới quyết định ai giữ được lượt cuối. Không nên hạ số tiền giảm của một khách thành phần ngân sách còn thừa một cách âm thầm nếu khách vừa xác nhận tổng cũ.

## 7. Kết hợp nhiều mức giảm và phân bổ xuống dòng

### 7.1. Thứ tự là một phần của chính sách

Trên cơ sở 100.000đ, chương trình cố định 20.000đ và tỷ lệ 10%, không có trần bổ sung:

| Chính sách đã chọn | Cách tính | Tổng giảm | Còn trả |
|---|---|---:|---:|
| Cố định trước, tỷ lệ trên phần còn lại | 20.000 + 10% × 80.000 | 28.000đ | 72.000đ |
| Tỷ lệ trước, cố định sau | 10% × 100.000 + 20.000 | 30.000đ | 70.000đ |
| Chỉ chọn một chương trình có lợi hơn | max(20.000, 10.000) | 20.000đ | 80.000đ |

Đây là ba lựa chọn khác nhau, không phải ba cách triển khai tương đương. Nếu hai luật không được kết hợp, hãy chỉ rõ lựa chọn tự động hay do khách chọn và cách giải thích khi mã mới thay mã cũ. Nếu được kết hợp, cần kiểm điều kiện kết hợp ở cả hai phía và bảo đảm tổng giảm không vượt giá trị có thể giảm.

### 7.2. Phân bổ sau khi đã tính đúng tổng lợi ích

Giảm cấp giỏ phải đi xuống dòng để xử lý hủy, trả và giải thích hóa đơn. Với trọng số là tiền hàng đủ điều kiện `M_i`:

```text
D_i_raw = D × M_i / sum(M_j)
```

Không nhất thiết mọi chương trình đều chia theo giá trị; cửa hàng có thể chọn chia theo lượng hoặc theo nhóm quyền khác. Nhưng phương pháp phải được xác định trước và áp nhất quán. Không phân bổ vào dòng bị loại chỉ để tổng khớp.

Với số tiền nguyên, một phương án của bài là lấy phần nguyên từng dòng rồi cấp các đồng còn lại theo phần dư lớn nhất; khi bằng nhau dùng khóa dòng ổn định. Sau đó lưu kết quả, không dùng vị trí hiển thị để quyết định dòng nhận dư. Các ràng buộc cần kiểm:

- Tổng giảm các dòng đúng bằng kết quả giảm cấp giỏ.
- Không dòng nào nhận giảm lớn hơn cơ sở còn có thể giảm của dòng đó.
- Dòng không đủ quyền nhận bằng không.
- Tổng tiền hàng sau giảm cộng các thành phần còn lại khớp tổng phải trả.
- Khi chia xuống từng chiếc, tổng các suất tiền vẫn bằng dòng; trả hết không dư hoặc vượt tiền.

Nếu tổng trọng số bằng không, không được chia cho không hoặc đưa toàn bộ mã vào dòng đầu tiên. Theo chính sách mẫu, số giảm thực là không vì không còn tiền hàng đủ điều kiện; cần trả lý do phù hợp. Với một giới hạn riêng ở từng dòng, phải xử lý lượng không phân bổ được theo chính sách, không tự chuyển cho dòng không đủ quyền.

## 8. Sản phẩm mẫu: tỷ lệ có trần, giảm trực tiếp và trả một chiếc

### 8.1. Dữ kiện cố định

Cửa hàng bán A đỏ cỡ M và túi B, cùng nhà bán S1, giá đã gồm thuế giả định; không cộng thêm thuế. Giỏ G1 có hai A và một B:

| Dòng | Lượng | Giá bán nền/đơn vị | Tiền hàng nền | Giảm trực tiếp |
|---|---:|---:|---:|---:|
| L-A | 2 chiếc | 300.000đ | 600.000đ | 10% tiền nền dòng, bằng 60.000đ |
| L-B | 1 chiếc | 400.000đ | 400.000đ | 0đ |
| Tổng | | | 1.000.000đ | 60.000đ |

Mã P12 áp dụng cho khách có quyền trên kênh web, giảm 12%, trần 100.000đ cho **toàn tập hưởng trong một lần mua**, ngưỡng từ 900.000đ. Tập góp ngưỡng và tập hưởng gồm cả L-A, L-B sau giảm trực tiếp, trước chính P12. Phí giao cố định 30.000đ không góp ngưỡng, không nhận mã và không hoàn trong các nhánh trả mẫu. Mã được kết hợp với giảm trực tiếp của A; không có ưu đãi khác hoặc nguồn thanh toán khác.

Phân bổ P12 theo tiền hàng sau giảm trực tiếp, đồng nguyên và phần dư lớn nhất. Với dòng hai A, khi chia mức giảm xuống chiếc, chiếc có khóa ổn định A-1 nhận đồng dư trước A-2. Khi trả sau mua, chính sách mẫu bảo lưu ưu đãi của hàng khách giữ lại, dùng thực trả đã phân bổ và không xét lại ngưỡng như giỏ mới.

### 8.2. Tính từng bước

| Bước | L-A | L-B | Tổng hoặc quyết định |
|---|---:|---:|---|
| Tiền hàng nền | 600.000đ | 400.000đ | 1.000.000đ |
| Giảm trực tiếp | 60.000đ | 0đ | 60.000đ |
| Cơ sở sau giảm trực tiếp | 540.000đ | 400.000đ | M = 940.000đ |
| Kiểm ngưỡng | | | 940.000 ≥ 900.000: đạt |
| Giảm thô của P12 | | | 940.000 × 12% = 112.800đ |
| Áp trần cấp giỏ | | | D = 100.000đ |
| Phân bổ P12 | 57.447đ | 42.553đ | Đúng 100.000đ |
| Tiền hàng sau mọi giảm | 482.553đ | 357.447đ | 840.000đ |
| Phí giao | | | 30.000đ |
| Tổng phải trả | | | 870.000đ |

Phân bổ thô P12 cho A là 57.446,8085…đ và cho B là 42.553,1914…đ. Sau lấy phần nguyên còn một đồng; A có phần dư lớn hơn nên nhận đồng đó. Không cần làm tròn độc lập ở từng dòng rồi hy vọng tổng luôn khớp.

Ở dòng A, cơ sở mỗi chiếc sau giảm trực tiếp là 270.000đ. P12 phân bổ 57.447đ được chia thành 28.724đ cho A-1 và 28.723đ cho A-2. Vì vậy:

```text
A-1 thực trả tiền hàng = 270.000 - 28.724 = 241.276đ
A-2 thực trả tiền hàng = 270.000 - 28.723 = 241.277đ
B thực trả tiền hàng   = 400.000 - 42.553 = 357.447đ
Tổng tiền hàng         = 840.000đ
Tổng gồm phí giao      = 870.000đ
```

Tổng giảm so với tiền hàng nền là 60.000 + 100.000 = 160.000đ. Không gọi riêng P12 là “giảm 160.000đ”, không tính thêm 12% một lần nữa khi sang thanh toán và không đưa 30.000đ phí giao vào cơ sở P12.

### 8.3. Chấp nhận giao dịch và giữ bằng chứng

Khách xác nhận G1 với tổng 870.000đ. Tại điểm chấp nhận, hệ thống kiểm đúng phiên bản giỏ, quyền P12, hiệu lực chương trình và lượng hàng có thể cam kết. Nếu đạt, tạo đơn O1 với các dòng, lượng, phiên bản luật, kết quả giảm trực tiếp, phân bổ P12, phí và tổng đã xác nhận.

Trong nhánh chính, O1 được thu thành công đúng 870.000đ, sau đó giao đủ. Không dùng việc mới gửi yêu cầu thu tiền làm bằng chứng đã thu. Khi sự kiện thanh toán bị gửi lại, một khoản thu thực không được biến thành hai khoản hoặc ghi nhận thêm một lần dùng mã.

### 8.4. Trả A-1 sau mua

Khách được chấp thuận trả A-1; không có khoản hoàn trước đó. Nghĩa vụ hoàn tiền hàng là 241.276đ. Đây không phải 300.000đ giá bán nền, không phải 270.000đ sau giảm trực tiếp và cũng không phải một nửa của 870.000đ.

| Thành phần sau trả | Giá trị |
|---|---:|
| Tiền hàng A-1 được hoàn | 241.276đ |
| Tiền hàng A-2 khách giữ | 241.277đ |
| Tiền hàng B khách giữ | 357.447đ |
| Phí giao giữ lại theo chính sách mẫu | 30.000đ |
| Tổng phần giữ | 628.724đ |
| Tổng phần giữ + quyền hoàn A-1 | 870.000đ |

Tạo nghĩa vụ RF1 cho O1/L-A/A-1, số tiền 241.276đ. Khi bên thanh toán chưa xác nhận, chỉ ghi đang xử lý hoặc chưa rõ kết quả. Khi nhận xác nhận thành công, ghi một khoản hoàn cho RF1; kết quả lặp không tăng lũy kế. Nếu sau đó A-2 cũng được chấp thuận trả, quyền bổ sung của A-2 là 241.277đ, không tính lại P12 từ giỏ còn B.

### 8.5. Nhánh độc lập: bỏ một A trước khi nhận đơn

Đây là một lần đánh giá giỏ mới, **không tiếp nối phép hoàn của O1**. Khách chưa có đơn, giảm lượng A từ hai xuống một. Cơ sở sau giảm trực tiếp là 270.000 + 400.000 = 670.000đ. Không đạt ngưỡng 900.000đ, P12 giảm 0đ; tổng mới gồm phí là 700.000đ.

Khách cần thấy mã không còn áp dụng và tổng mới trước xác nhận. Không lấy tổng giữ sau trả 628.724đ của O1 để tính cho giỏ này. Hai số khác nhau vì một bên chưa cam kết cần xét lại luật, một bên là giao dịch lịch sử với chính sách bảo lưu quyền lợi.

### 8.6. Bộ quy tắc đầu-cuối và bằng chứng bàn giao

Bộ dưới đây dùng nguyên dữ kiện G1/O1, không cộng các nhánh độc lập thành một lần mua. Đầu ra bàn giao gồm bảng tiền mục 8.2, các suất A-1/A-2/B, phiên bản luật và bảng chuyển tiếp này; nhóm kiểm thử phải đối chiếu được cả quyết định quyền lẫn tiền.

| Quy tắc | Given — đầu vào | When — sự kiện | Then — kết quả và bằng chứng |
|---|---|---|---|
| P-01 — Tính trước nhận | G1 có hai A, một B; khách đủ quyền P12; dữ kiện giá, phí đã đủ | Tính báo giá cho phiên bản giỏ hiện tại | Cơ sở 940.000đ đạt ngưỡng; giảm thô 112.800đ, trần một lần còn 100.000đ; trình tổng 870.000đ và thời hạn/quyền chưa được cam kết |
| P-02 — Chấp nhận | Khách xác nhận đúng G1 870.000đ; hàng, quyền mã và hiệu lực còn hợp lệ | Phân xử tại điểm nhận đơn | Tạo đúng O1, giữ đúng lượng và lượt cần thiết; lưu L-A 482.553đ, L-B 357.447đ, phí 30.000đ cùng phiên bản P12 và phân bổ 57.447đ/42.553đ; nếu không giữ đủ quyền thì không tạo cam kết thành công |
| P-03 — Gửi lại | Cùng mã yêu cầu/cùng nội dung của P-02 đã thành công | Nhận lại yêu cầu sau đó, kể cả chương trình hiện tại đã đổi | Nối cùng O1 và trạng thái thực tế; không thêm hàng giữ, lượt mã hay khoản thu. Cùng mã nhưng thay lượng được báo xung đột, không dùng xác nhận cũ |
| P-04 — Tiền thực | O1 đã nhận đúng; chưa có khoản thu thành công cho nghĩa vụ này | Nhận kết quả thanh toán thành công 870.000đ rồi nhận lặp | Ghi một khoản thu với cùng tham chiếu; không tính lại P12 hoặc tăng lần dùng. Nếu mới gửi lệnh/chưa rõ kết quả thì chưa gọi đã thu |
| P-05 — Trả một phần | O1 đã thu đủ, giao đủ; A-1 được chấp thuận trả; chưa hoàn trước đó | Lập RF1 cho đúng suất A-1 | Một nghĩa vụ 241.276đ; A-2 giữ 241.277đ, B giữ 357.447đ, phí giữ 30.000đ. Phần giữ 628.724đ cộng quyền hoàn đúng 870.000đ, không chạy lại ngưỡng |
| P-06 — Kết quả hoàn | RF1 đang mở và đã giữ quyền xử lý 241.276đ của A-1 | Nhận xác nhận thành công rồi nhận lại cùng kết quả | Lũy kế hoàn cho RF1 chỉ 241.276đ một lần. Hết thời gian chờ không chứng minh thất bại; đối soát cùng nghĩa vụ/tham chiếu trước khi thử tiếp để không chiếm hoặc hoàn lại suất đã xử lý |

**Vì sao chọn các quyết định này?**

1. **Tách quyền, phép tính và trần:** Một phép nhân có thể luôn tính được, nhưng chỉ quyền/hiệu lực hợp lệ mới cho phép dùng kết quả. Trần áp một lần ở cấp giỏ rồi phân bổ, tránh nhân 100.000đ theo số dòng.
2. **Chốt cơ sở sau giảm trực tiếp:** P12 dùng 940.000đ thay vì giá nền 1.000.000đ hoặc tổng có phí. Đây là căn cứ chung cho kiểm ngưỡng, tỷ lệ và trọng số; khác cơ sở phải là chính sách khác có tên.
3. **Lưu suất tiền nguyên ổn định:** A-1/A-2 khác nhau một đồng là hệ quả của phân bổ đã chọn. Lưu kết quả giúp trả từng chiếc và trả hết đối chiếu được, không chia lại phần dư theo thứ tự thao tác màn hình.
4. **Tách tiền dự kiến, nghĩa vụ và kết quả thực:** Tổng đã nhận bảo vệ quyền của đơn; tham chiếu thu/hoàn bảo vệ tác động một lần. Chương trình hiện tại hết hạn không xóa khoản tiền đang xử lý của giao dịch cũ.

**Ngoại lệ cần xử lý trọn đường:** Giả sử G1 vẫn hiện 870.000đ nhưng lượt P12 cuối đã được đơn khác giữ trước điểm chấp nhận. Không được nhận O1 theo tiền giảm mà thiếu quyền, cũng không tự thu 970.000đ vì bỏ mã. Trả kết quả chưa thể tiếp tục theo báo giá cũ, bỏ mọi giữ tạm không còn dùng của lần thử đó theo chính sách, trình lại A sau giảm trực tiếp 540.000đ + B 400.000đ + phí 30.000đ = 970.000đ. Chỉ một xác nhận mới với quyền hiện hành mới được tạo cam kết; nếu khách không đồng ý thì kết thúc, không có đơn/thu mới. Nếu kết quả nhận đơn ban đầu chưa rõ, phải tra định danh trước, không coi đó là thất bại chắc chắn để tạo một lần mua khác.

## 9. Vòng đời của một kết quả giảm

### 9.1. Tính thử không phải đã giữ quyền

Một giỏ có mã hợp lệ đang hiển thị chưa chắc đã được giữ hàng hoặc lượt mã. Cần xác định rõ sự kiện nào giữ, sự kiện nào chấp nhận và sự kiện nào ghi dùng. Nếu có giữ tạm, lưu mã giữ, phạm vi, lượng quyền và hạn; hết hạn xử lý đúng một lần.

Không đồng nhất thời hạn báo giá với thời hạn giữ tồn hoặc thời hạn thanh toán. Một quyền giữ giá còn hạn không tạo thêm tồn; một thông báo tiền đến muộn không tự phục hồi đơn đã hết quyền. Nếu không thể tiếp tục đơn nhưng tiền đã thực sự đến, ghi nhận tiền và xử lý nghĩa vụ tương ứng, không im lặng bỏ qua.

### 9.2. Luồng đánh giá có thể giải thích

```mermaid
flowchart TD
    A["Nhận phiên bản giỏ và ngữ cảnh mua"] --> B{"Đủ giá, quyền và dữ kiện bắt buộc?"}
    B -- "Chưa đủ" --> C["Trả trạng thái cần bổ sung, chưa cam kết tiền"]
    B -- "Đủ" --> D["Xác định tập góp ngưỡng và tập hưởng"]
    D --> E{"Đạt điều kiện và hiệu lực?"}
    E -- "Không" --> F["Giảm bằng không kèm lý do đã kiểm chứng"]
    E -- "Có" --> G["Tính số cố định hoặc tỷ lệ theo đúng cơ sở"]
    G --> H["Áp trần đúng cấp và giới hạn giá trị hàng"]
    H --> I["Phân bổ, xử lý phần dư và đối chiếu tổng"]
    F --> J["Trình tổng, ưu đãi và điều kiện cho khách"]
    I --> J
    J --> K{"Khách xác nhận đúng phiên bản và giữ được quyền?"}
    K -- "Không" --> L["Làm mới, giải thích thay đổi hoặc kết thúc"]
    K -- "Có" --> M["Lưu đơn và phân bổ lịch sử, tác động đúng một lần"]
    M --> N["Theo dõi thu, hủy hoặc hoàn theo bằng chứng thực"]
```

Sơ đồ không yêu cầu thu tiền trước khi có một đơn hợp lệ; nó chỉ xác định điểm bảo toàn kết quả tiền. Các bước giữ quyền và nhận đơn cần có cách phân xử nhất quán để không tạo đơn giảm giá mà không giữ được quyền cần thiết.

### 9.3. Chiếc cuối và lượt giảm cuối

Ca độc lập: một A giá 300.000đ còn một chiếc; chương trình 10%, trần 50.000đ, không ngưỡng và không phí. Hai khách cùng xem tổng 270.000đ. Chỉ tối đa một yêu cầu được chấp nhận với một chiếc. Yêu cầu thua không được bị thu 270.000đ rồi coi việc hoàn sau là luồng thành công bình thường.

Nếu chỉ còn một lượt mã nhưng tồn đủ hai chiếc, cũng cần phân xử quyền mã riêng. Khách không giữ được lượt phải được thông báo và xác nhận tổng mới nếu muốn mua không mã; không tự chuyển từ 270.000đ sang 300.000đ rồi thu tiền.

### 9.4. Khách gửi lại và phản hồi cũ

Cùng mã yêu cầu đặt hàng và cùng nội dung đã thành công phải nối về kết quả cũ, không tạo thêm đơn, giữ thêm hàng hay ghi dùng mã lần hai. Cùng mã nhưng đổi lượng hoặc mã giảm là xung đột nội dung cần xử lý rõ, không coi là một lần tiếp tục đã được chấp nhận.

Khi khách sửa giỏ từ phiên bản 4 sang 5, kết quả tính P12 của phiên bản 4 đến muộn không được ghi đè tổng của phiên bản 5. Khi một yêu cầu đặt hàng trước đó có kết quả chưa rõ, cần tra và đối soát theo định danh trước khi phát sinh ý định mua mới có thể làm trùng tác động.

## 10. Bảng quyết định và bộ tiêu chí nghiệm thu

### 10.1. Bảng quyết định rút gọn

| Mã | Điều kiện đã biết | Kết quả cần quan sát |
|---|---|---|
| Q01 | Cùng F, r và C nhưng thiếu nhóm khách bắt buộc | Chưa xác định quyền; không trình giá có điều kiện như giá chắc chắn |
| Q02 | Không thuộc tập hàng hưởng, dù toàn giỏ đạt ngưỡng | Dòng đó nhận giảm bằng không, không nhận phân bổ |
| Q03 | F lớn hơn giá trị còn có thể giảm | Giảm đến giới hạn M; phần không dùng không thành tiền trả khách |
| Q04 | Tỷ lệ chưa chạm trần | Dùng kết quả tỷ lệ sau làm tròn theo hợp đồng |
| Q05 | Tỷ lệ vượt trần cấp giỏ | Chỉ một D bằng C rồi phân bổ, không lặp trần từng dòng |
| Q06 | C không được khai báo khác với C bằng 0 | Cách tính phản ánh đúng hai ý nghĩa, không dùng chung một nhánh mặc định |
| Q07 | Hai luật không được kết hợp | Áp chính sách lựa chọn đã công bố, giải thích mã bị thay |
| Q08 | Tập phân bổ rỗng hoặc không có cơ sở dương | Không chia cho không, không đẩy tiền vào dòng bất kỳ |
| Q09 | Giỏ đổi trước chấp nhận làm mất ngưỡng | Tính lại và yêu cầu xác nhận phần thay đổi phù hợp |
| Q10 | Đơn đã nhận, chương trình hiện tại thay đổi | Giữ căn cứ cũ để thu và xử lý quyền lợi đã cam kết |
| Q11 | Một nghĩa vụ hoàn chưa rõ kết quả | Giữ dấu vết và quyền đang xử lý, không tạo nghĩa vụ mới để thử lại |
| Q12 | Gửi lại cùng ý định/nội dung | Trả kết quả tương ứng, không nhân tác động hàng, mã hoặc tiền |

### 10.2. Mười tám tiêu chí kiểm chứng trọng tâm

1. **Đúng cấp hàng:** Cho cùng sản phẩm ở S1 và S2, khi chương trình chỉ cho S1, dòng S2 không được hưởng hoặc góp ngưỡng ngoài chính sách.
2. **Đúng đơn vị:** Cho một lốc gồm sáu chai, khi luật áp cho một lốc, hệ thống không nhân F sáu lần chỉ vì dữ liệu có lượng chai quy đổi.
3. **Đúng ngưỡng:** Với ngưỡng 500.000đ theo cơ sở đã chọn, 499.999đ không đạt; 500.000đ và 500.001đ đạt nếu các điều kiện khác giống nhau.
4. **Đúng cơ sở tỷ lệ:** Với giỏ nền 1.000.000đ đã giảm trực tiếp 60.000đ, luật 10% sau giảm trực tiếp tạo 94.000đ trước trần, không phải 100.000đ.
5. **Đúng giới hạn cố định:** Với F 100.000đ và M 80.000đ đủ quyền, giảm tối đa 80.000đ, tiền hàng không âm và không phát sinh khoản trả 20.000đ.
6. **Đúng điểm trần:** Với 20%, C 50.000đ, các cơ sở 100.000đ, 250.000đ và 400.000đ cho số giảm 20.000đ, 50.000đ và 50.000đ.
7. **Đúng cấp trần:** Bộ dữ liệu ba A và một B ở mục 6.3 tạo đúng 200.000đ, 100.000đ hoặc 50.000đ tùy chính sách được chọn; tách dòng không tự đổi chính sách.
8. **Đúng giá trị trống:** Không có C không bị hiểu thành C 0đ; thiếu giá không bị hiểu là hàng miễn phí.
9. **Đúng kết hợp:** Với 100.000đ, F 20.000đ trước 10% còn 72.000đ; không trả 70.000đ trừ khi đã chọn chính sách tương ứng khác.
10. **Đúng tổng phân bổ:** P12 của G1 giảm đúng 100.000đ, L-A nhận 57.447đ, L-B 42.553đ; tổng dòng không lệch tổng giỏ.
11. **Đúng tiền nhận đơn:** Khách xác nhận G1 870.000đ; nếu mọi quyền giữ được, đơn lưu cùng tổng và căn cứ, không tính P12 thêm lần nữa lúc thu.
12. **Đúng đổi giỏ:** Nhánh bỏ một A trước nhận đơn của G1 tạo tổng 700.000đ và thông báo mất P12; phản hồi cũ không ghi đè.
13. **Đúng lịch sử sau mua:** O1 trả A-1 theo chính sách mẫu tạo quyền hoàn 241.276đ, phần giữ 628.724đ, không xét lại ngưỡng 900.000đ.
14. **Đúng phần dư theo lượng:** Nếu sau đó trả A-2, số tiền bổ sung của A-2 là 241.277đ; tổng hoàn tiền hàng A không vượt 482.553đ.
15. **Đúng chiếc cuối:** Trong ca độc lập một A ở mục 9.3, hai khách cùng đặt chỉ tối đa một chiếc được cam kết, không có khoản thu mới cho yêu cầu thua.
16. **Đúng lượt mã cuối:** Tồn đủ nhưng lượt cuối đã được khách khác giữ thì không âm thầm tăng tổng của người thua; mua tiếp cần xác nhận phù hợp.
17. **Đúng gửi lại:** Cùng mã yêu cầu và cùng nội dung đã thành công trả cùng đơn, không thêm lần giữ hoặc lần dùng; đổi nội dung với mã cũ được nhận diện.
18. **Đúng trạng thái tiền:** RF1 mới lập chưa được gọi là đã hoàn; xác nhận thành công lặp không nhân khoản hoàn hoặc giải phóng thêm quyền của lượng đã trả.

Mỗi bằng chứng nghiệm thu cần kèm phiên bản giỏ, ngữ cảnh quyền, phiên bản luật và các thành phần tiền. Một ảnh chụp chỉ có tổng cuối không đủ để chứng minh trần áp đúng hoặc phần dư được phân bổ đúng dòng.

## Lỗi thường gặp và cách sửa

| Nhầm lẫn | Hậu quả | Cách sửa trong đặc tả |
|---|---|---|
| Gọi mọi dạng giảm là một trường “discount” | Không biết số tiền là tham số, số thô hay kết quả thực | Tách dạng lợi ích, tham số và kết quả đã áp dụng |
| Dùng tổng cuối giỏ để xét mọi ngưỡng | Phí hoặc nguồn trả tiền làm thay đổi quyền không đúng | Định nghĩa cơ sở xét cho từng chương trình |
| Giảm tỷ lệ từ giá gạch ngang | Tăng sai lợi ích hoặc thu sai tiền | Ghi rõ giá bán/cơ sở sau bước nào được dùng |
| Mỗi dòng tự áp trần cấp giỏ | Giỏ nhiều dòng được nhân nhiều lần mức tối đa | Tính tổng lợi ích một lần rồi phân bổ |
| F không dùng hết được chuyển thành tiền khách nhận | Hoàn tiền chưa từng thu, tổng hàng âm | Giới hạn ở M và chỉ có quyền chuyển dư nếu được mô hình riêng |
| Chỉ so mức phần trăm để chọn chương trình tốt nhất | Bỏ qua trần và tập hưởng khác nhau | Tính kết quả hợp lệ trên đúng ngữ cảnh rồi mới so |
| Hai ưu đãi được cộng mà không xét quyền kết hợp | Tạo tổng cửa hàng không định bán | Chốt tổ hợp hợp lệ và thứ tự/cơ sở của từng luật |
| Làm tròn từng phần nhưng không đối chiếu tổng | Lệch một đồng ở đơn hoặc hoàn nhiều lần | Chọn tổng nguồn, quy tắc dư và suất tiền ổn định |
| Giữ báo giá đồng nghĩa giữ tồn/lượt mã | Khách thấy đủ điều kiện nhưng đơn vượt quyền | Phân biệt quyền và điểm phân xử, xử lý thiếu quyền trước cam kết |
| Gửi lại yêu cầu thì chạy như lần mua mới | Nhân đơn, tồn giữ và lần dùng chương trình | Nối định danh cùng nội dung và tra kết quả chưa rõ |
| Trả hàng sau mua thì chạy lại giỏ mới | Thu hồi ưu đãi ngoài chính sách, hoàn sai thực trả | Dùng dòng/lượng và phân bổ lịch sử của đơn đã nhận |
| Gửi yêu cầu hoàn được coi là đã hoàn | Khách nhận thông tin sai, vận hành dễ thử lại thành hoàn trùng | Theo dõi nghĩa vụ, yêu cầu, tham chiếu và kết quả thực tế riêng |

## Bài thực hành

### Bài 1. Chọn số tiền thực, không chọn nhãn hấp dẫn nhất

Bốn giỏ độc lập dùng cùng một đồng tiền VND. M đã là tiền hàng đủ điều kiện; không có giảm khác, thuế tách hoặc phí. Hai chương trình không được kết hợp. Chương trình F giảm cố định theo bảng; chương trình R giảm theo tỷ lệ có trần. Ngưỡng áp cho cả hai theo M trước chính khoản giảm. Nếu được chọn tự động, chọn số giảm thực lớn hơn; nếu bằng nhau báo hai kết quả tương đương về tiền, không tự suy ra quyền khác cũng tương đương.

| Giỏ | M | F | Tỷ lệ R | Trần R | Ngưỡng |
|---|---:|---:|---:|---:|---:|
| V1 | 200.000đ | 50.000đ | 20% | 30.000đ | 0đ |
| V2 | 80.000đ | 100.000đ | 25% | 30.000đ | 0đ |
| V3 | 500.000đ | 60.000đ | 15% | 80.000đ | 500.000đ |
| V4 | 499.999đ | 60.000đ | 15% | 80.000đ | 500.000đ |

Yêu cầu:

1. Tính số giảm và tiền còn trả của từng phương án trong từng giỏ.
2. Xác định phương án được chọn theo chính sách tự động.
3. Giải thích vì sao V2 không tạo quyền nhận thêm tiền; vì sao V4 không được dùng R dù 15% vẫn tính được bằng máy tính.
4. Nêu hai đầu vào cấu hình cần chặn thay vì tự sửa cho “chạy được”.

<details>
<summary>Tự đối chiếu bài 1</summary>

1. V1: F giảm 50.000đ, còn 150.000đ; R thô 40.000đ nhưng trần 30.000đ, còn 170.000đ. V2: F chỉ giảm 80.000đ, còn 0đ; R giảm 20.000đ, còn 60.000đ. V3: F giảm 60.000đ, còn 440.000đ; R giảm 75.000đ, còn 425.000đ. V4: cả hai không đạt ngưỡng, giảm 0đ, còn 499.999đ.
2. Chọn F cho V1 và V2, chọn R cho V3. V4 không có phương án áp được trong hai chương trình này. Việc cả hai cùng cho số giảm bằng không không chứng minh khách đã dùng hai chương trình.
3. V2 chỉ có 80.000đ giá trị nhận giảm; phần F còn dư 20.000đ không phải tiền đã thu để hoàn. V4 không đạt điều kiện cơ sở M từ 500.000đ; tính ra một tích số không cấp quyền áp dụng chương trình.
4. Ví dụ: tỷ lệ âm hoặc lớn hơn miền được cho phép; trần bằng USD nhưng M bằng VND chưa có hợp đồng quy đổi. Cũng có thể chọn giá thiếu, F âm hoặc cơ sở ngưỡng không xác định. Kết quả phải chỉ rõ lỗi, không thay bằng số mặc định làm khách mua sai.

</details>

### Bài 2. Một nhãn, ba cấp trần

Giỏ độc lập có ba A giá 200.000đ/chiếc ở một dòng sau gộp SKU và một B giá 400.000đ. Cả hai dòng cùng nhà bán, đều góp điều kiện và hưởng; không ngưỡng, không giảm khác, không thuế tách và không phí. Chương trình giảm 30%, trần 50.000đ. Hãy so ba chính sách: áp trần mỗi chiếc; áp trần mỗi dòng sau gộp; áp trần cho toàn giỏ. Khi chọn cấp giỏ, phân bổ theo giá trị hàng và bảo lưu ưu đãi cho phần giữ lại sau mua.

Yêu cầu:

1. Tính tổng giảm và tiền trả theo ba chính sách.
2. Với chính sách cấp giỏ, tính phân bổ cho A/B và thực trả của mỗi A.
3. Đơn theo chính sách cấp giỏ đã thu đủ, giao đủ. Một A được chấp thuận trả, chưa hoàn lần nào. Tính quyền hoàn và phần tiền hàng giữ lại.
4. So với nhánh độc lập chưa nhận đơn, khách bỏ một A rồi xác nhận giỏ mới. Tính tổng mới và giải thích vì sao không lấy phần tiền giữ sau trả để thay cho tổng này.

<details>
<summary>Tự đối chiếu bài 2</summary>

1. Trần mỗi chiếc: ba A mỗi chiếc giảm 50.000đ, B giảm 50.000đ, tổng giảm 200.000đ và còn 800.000đ. Trần mỗi dòng: A giảm 50.000đ, B giảm 50.000đ, tổng 100.000đ và còn 900.000đ. Trần cả giỏ: 30% của 1.000.000đ là 300.000đ nhưng chỉ giảm 50.000đ, còn 950.000đ.
2. Cấp giỏ chia 50.000đ theo A 600.000đ và B 400.000đ: A nhận 30.000đ, B nhận 20.000đ. Dòng A thực trả 570.000đ, mỗi chiếc 190.000đ; B thực trả 380.000đ.
3. Quyền hoàn tiền hàng một A là 190.000đ. Phần giữ gồm hai A 380.000đ và B 380.000đ, tổng 760.000đ. Hoàn cộng giữ bằng 950.000đ. Chỉ ghi đã hoàn sau bằng chứng kết quả thành công; không thêm quyền do thông báo lặp.
4. Giỏ mới có A 400.000đ và B 400.000đ, tổng trước chương trình 800.000đ. 30% là 240.000đ, trần vẫn 50.000đ, tổng mới 750.000đ; phân bổ 25.000đ cho mỗi dòng. Đây là đánh giá mới trước cam kết, khác giao dịch cũ đã phân bổ 30.000đ cho ba A. Sau mua không được tự dịch chuyển giảm của chiếc đã trả sang phần khách giữ ngoài chính sách.

</details>

### Bài 3. Từ quyền dùng mã đến lịch sử hoàn của từng dòng

Giỏ độc lập G3 có hai A giá 250.000đ/chiếc và một B giá 300.000đ, cùng nhà bán S1. Giá đã gồm thuế giả định, không cộng thuế tách. A được giảm trực tiếp 10%, B không được giảm trực tiếp. Mã R15 giảm 15%, trần 100.000đ cấp giỏ, ngưỡng 700.000đ xét sau giảm trực tiếp và trước R15; cả A/B đều góp ngưỡng và hưởng. Phí giao cố định 20.000đ, không nhận mã và không hoàn trong ca mẫu. Phân bổ R15 theo cơ sở sau giảm trực tiếp. Chính sách sau mua bảo lưu ưu đãi phần giữ lại. Không có nguồn thanh toán khác.

Yêu cầu:

1. Tính cơ sở ngưỡng, giảm thô, giảm thực, phân bổ, thực trả từng dòng và tổng phải trả.
2. G3 thành đơn O3 đã thu đủ và giao đủ; một A được chấp thuận trả. Tính quyền hoàn và phần tiền giữ lại. Nêu cách xử lý khi bên thanh toán trả kết quả hoàn thành công hai lần.
3. Trong nhánh độc lập chưa có O3, khách bỏ một A rồi mới đặt. Tính tổng mới và thông tin cần khách xác nhận.
4. Ca độc lập khác chỉ còn một A giá 250.000đ, giảm trực tiếp 10%; chương trình riêng giảm thêm 10%, trần 50.000đ, không ngưỡng và không phí, tồn khả dụng một. Hai khách cùng đặt và một khách gửi lại yêu cầu thành công. Viết kết quả hàng/tiền được phép, đồng thời nêu cách xử lý nếu mã yêu cầu cũ bị dùng với lượng khác.

<details>
<summary>Tự đối chiếu bài 3</summary>

1. A nền 500.000đ, giảm trực tiếp 50.000đ, còn 450.000đ; B 300.000đ. M 750.000đ đạt ngưỡng. R15 thô 112.500đ, áp trần còn 100.000đ. Chia A 60.000đ, B 40.000đ. A thực trả 390.000đ, mỗi chiếc 195.000đ; B 260.000đ. Tiền hàng 650.000đ, cộng phí 20.000đ, tổng 670.000đ. Tổng giảm từ nền 800.000đ là 150.000đ, trong đó R15 chỉ chiếm 100.000đ.
2. Quyền hoàn một A là 195.000đ. Phần giữ gồm A còn lại 195.000đ, B 260.000đ và phí 20.000đ, tổng 475.000đ; cộng quyền hoàn bằng 670.000đ. Hai kết quả thành công của cùng nghĩa vụ chỉ ghi một khoản hoàn, giữ cùng tham chiếu; không cộng thành 390.000đ. Khi chưa rõ kết quả phải đối soát nghĩa vụ đang mở, không sinh một khoản hoàn khác để thử.
3. Trước cam kết, một A còn cơ sở 225.000đ và B 300.000đ, M 525.000đ không đạt 700.000đ. R15 bằng không; tổng có phí là 545.000đ. Thông báo giảm lượng làm mất R15, trình đúng các thành phần và nhận xác nhận tổng mới, không tự lấy 475.000đ của nhánh hoàn sau mua.
4. Sau giảm trực tiếp A còn 225.000đ; giảm thêm 10% là 22.500đ, chưa chạm trần, nên tiền trả 202.500đ. Chỉ tối đa một đơn vị được chấp nhận với tổng 202.500đ; yêu cầu thua không có cam kết hàng hoặc khoản thu mới. Gửi lại cùng mã/cùng nội dung của yêu cầu đã thành công trả cùng kết quả, không giữ hoặc thu lần hai. Cùng mã nhưng thay lượng bị nhận diện xung đột; nếu khách muốn mua khác phải đi qua ý định mới và kiểm quyền hiện hành, không tận dụng xác nhận cũ.

</details>

### Bài 4. Thiết kế lựa chọn có lợi nhất nhưng không vượt phạm vi

Đây là ca độc lập G4, giá bằng VND đã gồm thuế giả định; không cộng thuế tách. Nhà bán S1 có X giá 120.001đ/chiếc, giỏ mua hai X; mỗi X giảm trực tiếp đúng 10.001đ. S1 còn có một Y giá 159.998đ, không giảm trực tiếp. Nhà bán S2 có một Z giá 100.000đ, không giảm. Phí giao cố định 20.000đ không được giảm và không hoàn trong ca này; không có nguồn thanh toán khác.

Khách đủ quyền chọn một trong hai mã, không được kết hợp: F giảm cố định 50.000đ hoặc R giảm 15%, trần 60.000đ cho toàn lần mua. Cả hai chỉ xét ngưỡng và giảm cho X/Y của S1 **sau giảm trực tiếp**, ngưỡng từ 350.000đ; Z không góp ngưỡng và không nhận giảm. Hệ thống chọn mã có số giảm thực lớn hơn. Làm tròn tỷ lệ nửa lên đến đồng; phân bổ mã theo tiền đủ điều kiện bằng phần dư lớn nhất, đồng hạng theo khóa dòng ổn định. Sau nhận đơn bảo lưu ưu đãi phần giữ; phân bổ X xuống hai chiếc bằng nhau nếu chia hết.

Yêu cầu:

1. Tính cơ sở ngưỡng, hai số giảm hợp lệ và mã được chọn; lập bảng phân bổ X/Y/Z, thực trả từng dòng và tổng gồm phí. Chứng minh không nhân trần ở hai dòng.
2. Ca cấu hình độc lập có M = 500.000đ, đủ quyền, chỉ xét R 15%: so kết quả khi không khai báo trần, khi trần 60.000đ và khi trần 0đ. Nêu dữ kiện nào còn phải lưu để không nhầm cấu hình trống với số không.
3. G4 đã nhận, thu đủ và giao đủ; một X được chấp thuận trả, chưa hoàn trước đó. Tính quyền hoàn và phần giữ. So với nhánh độc lập chưa nhận đơn, khách bỏ một X rồi mới đặt, giữ nguyên các dữ kiện khác; tính tổng mới và yêu cầu xác nhận.
4. Viết hai tiêu chí Given–When–Then: một cho kết quả tính giỏ cũ đến muộn sau khi bỏ X, một cho kết quả hoàn của cùng nghĩa vụ bị gửi lại. Chỉ rõ thời điểm nào mới được báo đã hoàn.

<details>
<summary>Tự đối chiếu bài 4</summary>

1. X nền 240.002đ, giảm trực tiếp 20.002đ, cơ sở còn 220.000đ; Y 159.998đ. M đúng là 379.998đ, đạt 350.000đ, không phải 479.998đ có Z. F giảm 50.000đ. R thô 56.999,7đ, làm tròn 57.000đ, dưới trần 60.000đ. Chọn R; chỉ tính một tổng giảm 57.000đ. Phân bổ thô cho X khoảng 33.000,174đ và Y khoảng 23.999,826đ: lấy phần nguyên rồi cấp đồng dư cho Y, được X 33.000đ, Y 24.000đ, Z 0đ. X thực trả 187.000đ, mỗi X 93.500đ; Y 135.998đ; Z 100.000đ. Tiền hàng 422.998đ, phí 20.000đ, tổng 442.998đ. Nếu chọn F thì tổng 449.998đ; R thấp hơn đúng 7.000đ vì so lợi ích thực trên cùng tập quyền.
2. Không khai báo trần: 75.000đ; trần 60.000đ: 60.000đ; trần 0đ: 0đ. Cả ba cùng có phép nhân thô 75.000đ nhưng khác giới hạn bổ sung. Lưu rõ có/không cấu hình trần, giá trị, đồng tiền, cấp trần và phiên bản; không biến thiếu C thành C bằng không hoặc ngược lại. Số giảm bằng không không tự chứng minh không có quyền hoặc đã ghi dùng mã.
3. Quyền hoàn một X là 93.500đ, không phải giá nền 120.001đ. Phần giữ gồm X 93.500đ, Y 135.998đ, Z 100.000đ và phí 20.000đ, bằng 349.498đ; cộng quyền hoàn đúng 442.998đ. Nhánh trước nhận đơn còn X sau giảm trực tiếp 110.000đ và Y 159.998đ, M = 269.998đ nên cả F/R không đạt ngưỡng. Tổng mới 269.998 + 100.000 + 20.000 = 389.998đ. Phải báo cả hai mã không còn áp, trình lại thành phần và lấy xác nhận mới, không lấy phần giữ của giao dịch cũ làm báo giá.
4. **Phản hồi cũ:** Given khách đã chuyển từ G4 có hai X sang phiên bản mới một X, When kết quả 442.998đ của phiên bản cũ đến sau, Then không ghi đè tổng mới 389.998đ hoặc quyền mã của phiên bản mới; kiểm lại đúng phiên bản khi chấp nhận. **Hoàn lặp:** Given một nghĩa vụ hoàn cho đúng X có giá trị 93.500đ, When kết quả thành công có cùng tham chiếu đến hai lần, Then chỉ ghi một khoản hoàn 93.500đ, không tăng lượng trả hoặc mở lại quyền đã dùng. Mới lập/gửi yêu cầu không phải đã hoàn; chỉ báo đã hoàn sau bằng chứng thành công có thật, còn chưa rõ thì theo dõi và đối soát cùng nghĩa vụ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao trần 100.000đ không cho biết chương trình áp tối đa bao nhiêu lần hoặc cho bao nhiêu chiếc?
2. Khi số giảm bằng không, cần phân biệt những nguyên nhân nào để giải thích đúng cho khách và vận hành?
3. Tại sao 10% rồi 10% không mặc nhiên là 20%, và khi nào có thể cộng tỷ lệ?
4. Vì sao tách một dòng thành hai dòng không nên tự nhân trần cấp giỏ?
5. Vì sao chương trình vừa hết hạn không làm thay đổi khoản hoàn của một đơn đã nhận trước đó?
6. Điều gì xảy ra nếu chỉ đối chiếu tổng đơn mà không lưu phân bổ giảm tới dòng/lượng?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Trần giới hạn tiền của một đơn vị áp dụng; số lần dùng, cấp chiếc/dòng/giỏ, lượng hưởng và ngân sách là các giới hạn khác cần được đặc tả riêng. Một trần không thay được mọi quyền đó.
2. Có thể đã kiểm tra không đạt điều kiện, tập hưởng không còn giá trị dương, tỷ lệ/trần cấu hình bằng không, hoặc thiếu dữ kiện chưa thể kết luận. Cần trạng thái và lý do riêng; không biến chưa xác định thành từ chối chắc chắn hay ghi dùng thành công.
3. Nếu lần sau tính trên phần còn lại, cơ sở đã giảm nên hai lần 10% chỉ giảm tổng 19%. Chỉ cộng tỷ lệ khi chính sách xác định quyền trên cùng cơ sở, được kết hợp và có giới hạn/đối chiếu phù hợp.
4. Cấp trần là toàn lần mua chứ không phải số dòng kỹ thuật. Phải tính lợi ích một lần trên tập hàng đủ quyền và phân bổ, nếu không khách tách dòng có thể nhận nhiều tiền giảm ngoài ý định.
5. Hoàn bám giao dịch đã chấp nhận, chính sách sau mua và thực trả lịch sử của đúng lượng, không dùng chương trình dành cho lần mua mới. Hết hiệu lực mới không xóa nghĩa vụ đang có hoặc cho phép thu hồi ưu đãi ngoài chính sách.
6. Các phép sai có thể bù nhau cho cùng tổng; đến lúc trả một chiếc không biết chiếc đó thực trả bao nhiêu, dễ chia lại phần dư và hoàn quá/thiếu. Cần lưu phân bổ ổn định cùng phiên bản luật và hoàn lũy kế để chứng minh cả tổng lẫn từng quyền.

</details>

## Checklist nghiệm thu

- [ ] Mỗi luật ghi dạng lợi ích, tham số, đồng tiền, miền hợp lệ và ý nghĩa giá trị trống/số không.
- [ ] Tách riêng tập góp ngưỡng, tập hưởng và tập phân bổ theo SKU, chào bán, nhà bán và đơn vị lượng.
- [ ] Ngưỡng nêu cơ sở trước/sau giảm nào; có dữ liệu dưới, bằng và trên mốc, không tự xét vòng quanh chính khoản giảm.
- [ ] Trần ghi đúng cấp chiếc/dòng/giỏ; ca gộp/tách dòng chứng minh không nhân lợi ích ngoài chính sách.
- [ ] Có ca tỷ lệ chưa chạm, đúng chạm và vượt trần, gồm trường hợp làm tròn chạm trần sớm.
- [ ] Giảm cố định/tỷ lệ không vượt giá trị còn được giảm; phần chưa dùng không tự thành tiền khách nhận.
- [ ] Luật kết hợp hoặc lựa chọn có lợi nhất dùng đúng quyền, thứ tự và cơ sở, không chỉ so nhãn phần trăm.
- [ ] Phân bổ xuống dòng/lượng khớp tổng nguồn; dòng bị loại nhận không, phần dư theo khóa ổn định.
- [ ] Tổng trình cho khách có phí và mọi thành phần cần thiết; thiếu dữ kiện không bị hiển thị thành 0đ chắc chắn.
- [ ] Ca chiếc cuối/lượt mã cuối kiểm riêng tồn, quyền giữ, điểm chấp nhận và xác nhận mới nếu tổng đổi.
- [ ] Gửi lại cùng ý định không tạo thêm đơn, giữ, lần dùng hoặc tiền; phản hồi cũ không thắng phiên bản giỏ hiện hành.
- [ ] Hoàn từng phần bám thực trả lịch sử, quyền đang xử lý và lũy kế; chưa có kết quả thực không báo đã hoàn.

## 11. Kết luận và gói bàn giao

Giảm cố định quyết định một số tiền có giới hạn bởi phần hàng được hưởng; giảm tỷ lệ quyết định phép nhân trên một cơ sở; trần quyết định phần nào của lợi ích thô thực sự được áp dụng. Để ba khái niệm làm việc đúng trong thương mại điện tử, phải chỉ rõ cấp áp dụng, quyền kết hợp, phân bổ và thời điểm cam kết.

Một gói bàn giao đủ dùng gồm hợp đồng luật có phiên bản, bảng phạm vi góp ngưỡng/nhận giảm, công thức và thứ tự, bộ dữ liệu biên, phân bổ tới dòng/lượng và các kết quả nghiệp vụ quan sát được. Các tình huống cần có cả tiền trước nhận đơn lẫn quyền lợi sau mua: tranh chiếc cuối, tranh lượt mã cuối, gửi lại yêu cầu, thay giỏ và trả một phần. Tổng cuối đúng là cần thiết, nhưng chỉ khi lần về đúng căn cứ của từng dòng thì cửa hàng mới có thể thu đúng và hoàn đúng.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để đối chiếu thuật ngữ và các loại quyết định, không thay thế hợp đồng giả định P12/G4 của bài. Đặc biệt, cơ sở ngưỡng, trần tiền, cách chia đồng dư và chính sách bảo lưu sau mua phải được cửa hàng chốt riêng, không suy toàn bộ từ một nền tảng.

1. [Shopify Help Center — Amount off discounts](https://help.shopify.com/en/manual/discounts/discount-types/percentage-fixed-amount) — Tra dạng giảm cố định/tỷ lệ, phạm vi hàng và điều kiện mua tối thiểu khi đọc một cấu hình nền tảng.
2. [Shopify Help Center — Combining discounts](https://help.shopify.com/en/manual/discounts/discount-combinations) — Tra lớp giảm sản phẩm/đơn/phí giao và quyền kết hợp; đối chiếu vì sao hai mức giảm có thể không cùng được áp.
3. [Shopify Help Center — Discount codes FAQ](https://help.shopify.com/en/manual/discounts/discounts-faq) — Tra sự khác nhau giữa mã giảm, giá bán và giới hạn sử dụng; đặt câu hỏi về hiệu lực và quyền mã đang giữ.
4. [Stripe Docs — Refund and cancel payments](https://docs.stripe.com/refunds) — Tra hoàn một phần, giới hạn hoàn theo giao dịch gốc và trạng thái kết quả để không đánh đồng gửi lệnh với đã hoàn.
