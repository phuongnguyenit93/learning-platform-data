# Ước lượng lượng hàng theo điểm nhập, tuyến và giờ chốt

> **Trọng tâm bài học:** Ước lượng số kiện theo điểm nhập, tuyến, lượt xuất và cửa sổ đến để nhận diện đỉnh tải còn kịp xử lý. **Nguyên tắc cốt lõi:** Tách lượng tiếp nhận khỏi lượng đủ điều kiện xuất, giữ các phần dự báo không chồng lấn và công khai khoảng thiếu năng lực thay vì ép nhu cầu bằng sức chở.

## Mục tiêu học tập

- Phân biệt số đơn, số kiện duy nhất, số lượt tiếp nhận và số lần giao khi xác định nhu cầu.
- Thiết lập một dòng dự báo có điểm nhập, tuyến, lượt xuất, cửa sổ thời gian, giờ chốt và phiên bản dữ liệu.
- Tính lượng tiếp nhận, lượng dự kiến đủ điều kiện xuất và tồn cuối ca từ các phần không chồng lấn.
- Kiểm chứng tác động của quét trùng, đồng bộ muộn, đổi tuyến, giao một phần và ngoại lệ COD đến tập kiện được đếm.
- So sánh nhu cầu với năng lực từng tuyến, giải thích kịch bản bất định và viết tiêu chí nghiệm thu kiểm tra được.

Một tổng số như “ngày mai có 12.000 đơn” chưa đủ để kho và bộ phận điều vận chuẩn bị. Hàng có thể dồn vào một điểm nhập trong 30 phút cuối ca, tập trung vào một tuyến đã gần đầy hoặc đến sau thời điểm còn kịp xử lý. Cùng một tổng lượng hàng, hai cách phân bố theo nơi nhận, tuyến đi và thời gian có thể tạo ra hai kết quả vận hành rất khác nhau.

Bài này hướng dẫn phân tích nhu cầu hàng hóa đầu vào để trả lời ba câu hỏi: **bao nhiêu kiện đến đâu, thuộc tuyến nào và còn kịp chuyến nào?** Phạm vi là hàng bán lẻ thông thường, các kế hoạch tiếp nhận và vận chuyển được phép, minh bạch. Mục đích của ước lượng là chuẩn bị năng lực và công bố giới hạn phục vụ, không phải thay đổi lịch sử quét hoặc làm đẹp tỷ lệ đúng hạn.

## 1. Xác định đúng thứ cần đếm trước khi tính

### Không dùng lẫn đơn hàng, kiện hàng, vận đơn và lần giao

| Đối tượng | Ý nghĩa trong bài toán lượng hàng | Sai lệch nếu dùng thay cho số kiện |
|---|---|---|
| Đơn hàng | Yêu cầu mua hoặc gửi hàng của khách; có thể tách thành nhiều kiện | Một đơn ba kiện chỉ được đếm thành một đơn, làm thấp nhu cầu xử lý vật lý |
| Kiện hàng | Đơn vị vật lý được nhận, quét, phân loại và xếp chuyển | Là đơn vị chính của ví dụ; vẫn cần thêm khối lượng, thể tích nếu chúng giới hạn năng lực |
| Vận đơn | Chứng từ hoặc mã theo dõi theo quy ước của đơn vị vận chuyển | Quan hệ với kiện không mặc nhiên là một-một; phải có bảng liên kết và hiệu lực của mã |
| Lần giao | Một lần thực hiện giao cho người nhận của kiện hoặc nhóm kiện | Một kiện giao lại có nhiều lần giao nhưng không tự tạo thêm kiện mới tại điểm nhập |

Ví dụ: một đơn có ba kiện, trong đó hai kiện giao thành công, kiện còn lại được hẹn giao lại. Số đơn vẫn là một, số kiện là ba. Số lần giao tăng theo hoạt động thực tế; không được lấy số lần giao để dự báo số kiện mới sẽ vào kho. Chỉ khi kiện thực sự quay về và được tiếp nhận vào một luồng hoàn hoặc một đợt xử lý mới thì mới xuất hiện nhu cầu tương ứng ở luồng đó.

Đơn vị đếm cơ sở phải được ghi trong mọi bảng kết quả: `kiện`, `kg`, `m³`, hay `lượt xử lý`. Với hàng cồng kềnh, dự báo 400 kiện không chứng minh một chuyến còn chỗ. Cần giữ riêng tổng kiện, tổng cân nặng và tổng thể tích; một hệ số “kiện quy đổi” chỉ dùng khi đã thống nhất cách tính và phạm vi áp dụng.

### Hai chỉ tiêu khác nhau nhưng thường bị nhập làm một

- **Lượng tiếp nhận:** số kiện dự kiến thực sự đi vào điểm nhập trong khoảng thời gian. Chỉ tiêu này phục vụ bàn nhận hàng, quét mã, cân đo và vị trí chờ.
- **Lượng dự kiến đủ điều kiện đi chuyến:** số kiện dự kiến có thể đưa vào một lượt xuất cụ thể. Chỉ tiêu này phục vụ phân loại, lập bảng kê bàn giao và chuẩn bị sức chở.

Kiện đến muộn vẫn gây công việc tiếp nhận hôm nay dù dự kiến đi chuyến ngày mai. Ngược lại, hàng tồn từ hôm trước tạo nhu cầu đi chuyến hôm nay nhưng không phải hàng tiếp nhận mới hôm nay. Hai chỉ tiêu phải đối chiếu được, không ép chúng bằng nhau.

## 2. Chọn độ chi tiết: điểm nhập × tuyến × lượt xuất × cửa sổ thời gian

Một dòng dự báo nên có tối thiểu:

```text
ngày vận hành
điểm nhập
hướng luồng: đi / hoàn / trung chuyển nếu có
phiên bản tuyến và lượt xuất dự kiến
giờ chốt, múi giờ
cửa sổ hàng đến
đơn vị đo
thời điểm chụp dữ liệu và thời điểm lập dự báo
số thực nhận / phần đã biết chưa đến / phần ước lượng thêm
kịch bản, giả định và phiên bản kết quả
```

**Điểm nhập** là nơi phát sinh lần tiếp nhận vật lý nằm trong phạm vi đang dự báo: quầy nhận, cửa nhận tại kho hoặc điểm gom, tùy quy trình. Không mặc nhiên dùng địa chỉ tạo đơn làm điểm nhập. Hàng đã tạo đơn tại cửa hàng A nhưng giao thẳng đến kho B cần được gán theo nơi dự kiến thực sự nhận hàng.

**Tuyến** phải được định nghĩa bằng nghiệp vụ: tuyến từ đâu đến đâu, phục vụ vùng nào, có trung chuyển không, thuộc ngày nào và chuyến nào. “Tuyến Đông” có ba chuyến trong ngày thì chỉ nhóm theo tên tuyến là chưa đủ. Cần khóa lượt xuất, chẳng hạn `R-DONG / ngày D / chuyến 19:00`.

**Cửa sổ thời gian** nên đủ nhỏ để thấy đỉnh nhận hàng nhưng đủ dữ liệu để ước lượng. Có thể dùng 30 phút ở điểm đông hàng, một giờ ở điểm thưa. Nếu chỉ biết tổng hai giờ thì không nên chia đều thành tám khoảng 15 phút rồi trình bày như dữ liệu quan sát được.

Khi tổng hợp nhiều điểm nhập, phải chốt ranh giới. Một kiện đi từ điểm gom A sang kho B có thể tạo một lượt nhận tại A và một lượt nhận tại B. Cộng hai lượt này phù hợp để tính công việc của mạng lưới, nhưng không phải hai kiện hàng duy nhất. Báo cáo cần ghi rõ đang đếm **kiện duy nhất** hay **lượt tiếp nhận theo điểm**.

### Giờ chốt là một quy tắc nghiệp vụ, không chỉ là một cột thời gian

Cùng một lượt xuất có thể có các mốc khác nhau:

| Mốc | Câu hỏi cần xác định |
|---|---|
| Chốt nhận từ khách | Sau thời điểm nào khách không còn được hứa đi lượt xuất này? |
| Chốt sẵn sàng xuất | Đến thời điểm nào kiện phải phân loại xong và có đủ thông tin bàn giao? |
| Chốt bảng kê | Khi nào danh sách bàn giao ngừng nhận thay đổi thông thường? |
| Xe rời điểm | Khi nào phương tiện thực sự đi? Có cho phép thay đổi sau chốt bảng kê không? |

Bài này dùng **giờ chốt sẵn sàng xuất** để tính lượng dự kiến đủ điều kiện đi chuyến. Không được suy ra rằng xe chạy lúc 19:30 thì mọi kiện nhận trước 19:30 đều kịp đi.

Gọi `C` là giờ chốt sẵn sàng xuất và `L` là thời gian cần cho nhận, kiểm tra, phân loại và hoàn tất bàn giao. Mốc nhận dùng để ước lượng là:

```text
mốc nhận dự kiến còn kịp = C - L
```

`L` phải có cơ sở theo điểm, tuyến, ca và kiểu hàng. Dùng thời gian xử lý trung bình có thể đánh giá quá lạc quan khi hàng dồn cuối ca. Nếu dùng một phân vị thời gian xử lý từ lịch sử thì phải nêu rõ tập dữ liệu và cách chọn; kết quả vẫn có sai số.

Đây là **mốc lập kế hoạch**, không tự trở thành quy tắc từ chối hàng. Kiện nhận sau mốc ước lượng nhưng đã hoàn tất thực tế trước `C` vẫn có thể đủ điều kiện nếu quy trình cho phép. Ngược lại, nhận sớm không bảo đảm được xuất nếu còn thiếu thông tin, bị giữ xử lý hoặc chưa hoàn thành công đoạn bắt buộc.

### Luồng lập dự báo theo một lần chụp dữ liệu

```mermaid
flowchart TD
    A["Chụp dữ liệu và phiên bản lịch tuyến"] --> B["Chuẩn hóa mã kiện, đợt nhận và sự kiện"]
    B --> C{"Bằng chứng và tuyến đã đủ rõ?"}
    C -->|"Chưa"| D["Gắn cờ chờ xác minh hoặc chưa phân tuyến"]
    C -->|"Đủ"| E["Tách tồn, thực nhận, đã biết chưa đến và phần chưa biết"]
    E --> F["Áp mốc nhận lập kế hoạch và loại trừ một lần"]
    F --> G["Tính lượng đủ điều kiện dự kiến theo lượt xuất"]
    F --> H["Giữ hàng dự kiến không kịp trong lượng tiếp nhận"]
    G --> I["So sánh từng giới hạn năng lực đã xác nhận"]
    H --> J["Đối chiếu lượng nhận, lượng xuất và tồn"]
    I --> J
    D --> J
    J --> K["Phát hành phiên bản và chuyển ngoại lệ cho người có thẩm quyền"]
```

Nhánh chờ xác minh không được xóa khỏi báo cáo chất lượng dữ liệu hoặc tùy tiện đưa vào một tuyến. Bản phát hành phải cho biết phần nào đã được tính, phần nào còn chưa đủ cơ sở để đưa vào lượng đủ điều kiện.

## 3. Chuẩn hóa dữ liệu nguồn để không dự báo từ số đếm sai

Dữ liệu thường cần ghép từ kế hoạch lấy hàng, bảng kê dự kiến, nhật ký quét tại điểm nhập, tồn chờ xử lý, bảng tuyến theo thời gian và lịch xuất. Mỗi nguồn cho biết một phần khác nhau của sự thật.

| Nguồn | Thông tin có thể sử dụng | Điều không được mặc nhiên suy ra |
|---|---|---|
| Đơn hoặc vận đơn mới tạo | Ý định gửi, người gửi, dự kiến số kiện | Kiện đã tồn tại vật lý hoặc chắc chắn đến trong ca |
| Bảng kê dự kiến có danh sách kiện | Lượng đã được khai báo, điểm nhận và giờ đến dự kiến | Tất cả kiện đã được bàn giao thực tế |
| Nhật ký quét nhận hợp lệ | Bằng chứng tiếp nhận theo phạm vi quy trình | Mỗi dòng quét là một kiện mới |
| Tồn chờ theo kiện | Nhu cầu xử lý và xuất còn lại tại thời điểm chụp | Toàn bộ tồn sẽ đi tuyến hoặc lượt xuất đang xét |
| Kế hoạch tuyến, chuyến | Đích dự kiến và giờ chốt có hiệu lực | Mọi kiện của vùng đó đều được phép đi khi đang có ngoại lệ |
| Bằng chứng giao hàng và bảng kê COD | Xác định kiện đã giao, đang hoàn hoặc có ngoại lệ đối soát | Một trạng thái tài chính tự động làm thay đổi vị trí vật lý của kiện |

Với mã vận đơn có thể đổi hoặc một vận đơn chứa nhiều kiện, phải quy về mã kiện và đợt tiếp nhận ổn định trước khi cộng. Không đưa số tiền COD vào cột lượng kiện. Nếu quy trình yêu cầu giữ một kiện vì ngoại lệ COD, cần quy tắc giữ rõ ràng và đối tượng bị giữ cụ thể; không tự loại mọi kiện cùng đơn hoặc cùng khách.

### Các quy tắc chuẩn hóa ảnh hưởng trực tiếp đến kết quả

1. **Quét trùng:** cùng một sự kiện được gửi lại do thiết bị mất mạng không làm tăng lượng nhận. Ưu tiên khóa sự kiện duy nhất; nếu nguồn không có khóa đáng tin, quy tắc nhận diện bản lặp phải được nghiệp vụ xác nhận và đánh dấu phần chưa chắc chắn.
2. **Quét lại hợp lệ:** hai lần quét khác nhau của một kiện có thể là hai thao tác thật. Không xóa toàn bộ sự kiện trùng mã kiện. Chỉ tiêu kiện nhận dùng một lần nhận hợp lệ cho mỗi đợt tiếp nhận; chỉ tiêu lượt xử lý có thể ghi nhận các thao tác hợp lệ khác.
3. **Cập nhật sai thứ tự:** thông báo phân loại đến hệ thống trước thông báo nhận không tự tạo kiện thứ hai. Cần đối chiếu trình tự nghiệp vụ, thời điểm phát sinh và bằng chứng bàn giao.
4. **Mất kết nối:** tách `occurred_at` là thời điểm nghiệp vụ xảy ra và `ingested_at` là thời điểm hệ thống nhận dữ liệu. Khi thời gian thiết bị không đáng tin, gắn cờ cần xác minh thay vì ép kiện về trước giờ chốt.
5. **Đổi tuyến:** dùng tuyến được xác nhận có hiệu lực cho lượt xuất dự kiến. Việc đổi tuyến phải trừ ở tuyến cũ và cộng ở tuyến mới trong cùng phiên bản tính, không làm tăng tổng mạng lưới.
6. **Giao một phần và hoàn:** trạng thái đơn hàng không thay cho trạng thái từng kiện. Chỉ kiện còn cần xử lý tại điểm đó mới được đưa vào tập dự báo tương ứng; kiện đã có bằng chứng giao hợp lệ không còn là tồn chờ xuất đi của kho.
7. **Đổi mã, tách hoặc gộp kiện:** cần quan hệ trước-sau. Không cộng đồng thời mã cũ đã hết hiệu lực và toàn bộ mã mới như các kiện độc lập còn hoạt động.

Ví dụ tại `DI-Q7`, kiện `K-101` có sự kiện nhận lúc 13:52, được đồng bộ lúc 13:53 và bị gửi lại lúc 14:02 với cùng mã sự kiện. Số kiện nhận tăng một, không tăng hai. Kiện `K-102` được nhận thực tế lúc 13:58 nhưng mất mạng đến 14:20 mới đồng bộ. Bản dự báo lập lúc 14:00 chưa thể biết sự kiện này từ hệ thống. Bản 14:30 có thể bổ sung nó vào thực nhận nếu bằng chứng thời gian hợp lệ, đồng thời bỏ nó khỏi phần “đã biết nhưng chưa đến” nếu trước đó đã nằm trong bảng kê dự kiến.

Không được sửa ngược bản dự báo 14:00 bằng thông tin chỉ xuất hiện lúc 14:20 rồi dùng bản đã sửa để chứng minh dự báo cũ chính xác. Phải giữ phiên bản hoặc ít nhất lưu được đầu vào và thời điểm quan sát tương ứng.

## 4. Ước lượng theo từng phần thay vì cộng một tỷ lệ tăng trưởng vào tổng

Tại thời điểm chụp `t`, với một điểm nhập, tuyến và lượt xuất cụ thể, có thể phân rã như sau:

```text
F = B + R + U + E - X
```

Trong đó, tất cả đại lượng cùng đơn vị kiện:

- `B`: tồn từ trước ngày vận hành đang được dự kiến đưa vào lượt xuất này.
- `R`: kiện mới đã nhận trong ngày đến thời điểm `t`, đang được dự kiến cho lượt xuất này.
- `U`: kiện đã biết danh tính hoặc đã có cam kết đủ căn cứ, chưa nhận, dự kiến đến và xử lý kịp lượt xuất.
- `E`: lượng đến và xử lý kịp còn lại chưa nằm trong ba phần trên, ước lượng từ mẫu lịch sử và các tín hiệu vận hành.
- `X`: số kiện trong `B + R + U + E` cần loại khỏi lượt xuất vì chưa đủ điều kiện, hủy, đổi tuyến hoặc lý do đã xác định; mỗi kiện hoặc phần ước lượng chỉ bị trừ một lần.
- `F`: lượng dự kiến đủ điều kiện đi lượt xuất, **trước khi áp giới hạn sức chở**.

Các tập phải không chồng lấn. Một bảng kê có 100 kiện, trong đó 40 kiện đã nhận thì phần chưa nhận tối đa của bảng kê là 60, không phải 100. Nếu 10 kiện trong 60 dự kiến đến quá muộn thì không đưa 10 kiện đó vào `U` của lượt xuất này. Chúng vẫn thuộc dự báo lượng tiếp nhận và nhu cầu chuyển sang lượt sau.

Có hai cách biểu diễn loại trừ hợp lệ: giữ lượng gộp và trừ `X`, hoặc lọc ngay từ đầu rồi báo lượng thuần. Không dùng cả hai cho cùng một kiện. Trong cách biểu diễn lượng gộp, `X` cần truy được về tập đã bao gồm; không dùng một con số trừ tùy ý để ép lượng dự báo bằng sức chở.

### Cách lấy phần chưa biết `E`

Một cách khởi đầu khi dữ liệu còn ít:

1. Chọn những ngày so sánh có cùng điểm nhập, lịch tuyến và ngày trong tuần phù hợp.
2. Dựng lại thời điểm chụp tương đương, ví dụ 14:00 của từng ngày lịch sử.
3. Đếm lượng thực nhận sau 14:00 có thể kịp chuyến, nhưng **loại phần đã biết tại 14:00** để tránh học lại `U`.
4. Chia theo cửa sổ giờ đến; lấy mức đại diện như trung vị hoặc trung bình sau khi giải thích các ngày bất thường.
5. Điều chỉnh khi có căn cứ: lịch lấy hàng bổ sung đã xác nhận, chiến dịch của người gửi, ngày nghỉ, sự cố hoặc thay đổi giờ chốt.
6. Ghi riêng phần điều chỉnh và nguyên nhân. Không nhân cùng một tác động ở cả mức toàn điểm và mức từng tuyến rồi cộng lại.

Nếu dữ liệu lịch sử không đủ để tách phần đã biết và chưa biết, có thể dự báo **toàn bộ lượng còn đến** từ lịch sử rồi dùng bảng kê như tín hiệu kiểm chứng. Khi đó không cộng thêm `U` lên toàn bộ lượng còn đến ấy. Cần chọn một cách phân rã nhất quán, không ghép hai phương pháp khiến cùng một nhu cầu bị tính hai lần.

Không có lịch sử cùng tuyến thì có thể khởi tạo từ tuyến hoặc điểm tương đồng, nhưng phải đánh dấu ước lượng khởi tạo và lý do tương đồng. Không tự gọi đó là dự báo có độ tin cậy cao. Các kế hoạch mới nên được cập nhật dày hơn khi xuất hiện quét nhận thật.

### Không phân bổ theo tỷ trọng khi chưa kiểm tra thời gian

Nếu tổng dự kiến của điểm là 1.000 kiện và lịch sử tuyến Đông chiếm 50%, phép chia 500 kiện chỉ là điểm xuất phát. Phải kiểm tra 500 kiện đó đến lúc nào. Một lô 200 kiện đến sau mốc còn kịp chuyến có thể tăng công việc nhập kho mà không tăng lượng đi chuyến Đông đang xét.

Các tổng theo điểm, tuyến và cửa sổ phải đối chiếu được. Khi cộng các dự báo chi tiết, phần chưa xác định tuyến nên nằm ở nhóm “chưa phân tuyến”, không được tự chia hết chỉ để bảng có tổng đẹp.

## 5. Sản phẩm mẫu: dự báo đầu-cuối tại điểm nhập DI-Q7

### Bối cảnh và quy ước

Đây là dữ liệu giả định phục vụ học tập. `DI-Q7` tiếp nhận hàng bán lẻ thông thường đến hết ca 20:00 ngày D. Bản dự báo được lập lúc **14:00 ngày D, múi giờ Asia/Ho_Chi_Minh**. Điểm này có ba lượt xuất cần xem xét; các kiện trong bài đã được quy về mã kiện duy nhất và luồng đi.

| Tuyến, lượt xuất ngày D | Giờ chốt sẵn sàng xuất `C` | Thời gian xử lý dùng để lập kế hoạch `L` | Mốc nhận dự kiến còn kịp `C - L` |
|---|---:|---:|---:|
| R-NAM | 18:00 | 45 phút | 17:15 |
| R-DONG | 19:00 | 60 phút | 18:00 |
| R-TAY | 20:00 | 45 phút | 19:15 |

Thời gian xử lý trên là giả định của bài, không phải định mức phổ quát. Hàng đến sau mốc ước lượng được xếp vào nhóm dự kiến không kịp lượt xuất để chuẩn bị phương án, nhưng quyết định xuất thực tế vẫn căn cứ trạng thái sẵn sàng và quy trình đã thống nhất.

Bảng đầu vào tại 14:00:

| Tuyến | `B`: tồn đầu ngày | `R`: mới đã nhận | `U`: đã biết còn đến kịp | `E`: ước lượng thêm kịp | `X`: loại trừ |
|---|---:|---:|---:|---:|---:|
| R-NAM | 20 | 280 | 40 | 80 | 10 |
| R-DONG | 60 | 420 | 60 | 120 | 15 |
| R-TAY | 30 | 200 | 50 | 100 | 5 |
| **Tổng** | **110** | **900** | **150** | **300** | **30** |

Trong ví dụ này, 30 kiện loại trừ đều đã có trong `B + R`, hiện phải giữ để xử lý thông tin và chưa được xác nhận đủ điều kiện xuất. Chúng chưa bị trừ ở bước lấy `B`, `R`; không có kiện bị trừ hai lần. Các kiện này vẫn hiện diện vật lý tại điểm nhập. Không có lượt xuất nào trong ba lượt đang xét đã rời điểm trước 14:00.

Riêng `U = 60` của R-DONG được tính từ một bảng kê 100 kiện: 40 kiện đã có trong `R`, 60 kiện chưa nhận có giờ đến dự kiến đủ sớm. Một bảng kê khác gồm 40 kiện dự kiến đến lúc 18:30 không được tính vào `U` của chuyến này.

### Giải thích phần ước lượng thêm của R-DONG

Bốn ngày so sánh đã được chuẩn hóa để chỉ còn kiện chưa được biết tại thời điểm 14:00, sau đó thực nhận và kịp chuyến tương ứng:

| Ngày so sánh | 14:00–trước 16:00 | 16:00–trước 17:00 | 17:00–18:00 | Tổng |
|---|---:|---:|---:|---:|
| D1 | 45 | 35 | 25 | 105 |
| D2 | 55 | 45 | 35 | 135 |
| D3 | 50 | 40 | 30 | 120 |
| D4 | 50 | 40 | 30 | 120 |
| **Trung bình** | **50** | **40** | **30** | **120** |

Không có bằng chứng điều chỉnh thêm cho kịch bản cơ sở, nên `E = 50 + 40 + 30 = 120`. Đây chỉ là mức đại diện của bốn ngày giả định, không phải một cam kết có xác suất thống kê cụ thể.

Nếu 60 kiện đã biết còn đến phân bố lần lượt 20, 20 và 20 theo ba cửa sổ trên thì lượng mới dự kiến nhận của R-DONG sau 14:00, trước mốc nhận lập kế hoạch, là:

| Cửa sổ | Đã biết còn đến `U` | Ước lượng thêm `E` | Tổng còn đến |
|---|---:|---:|---:|
| 14:00–trước 16:00 | 20 | 50 | 70 |
| 16:00–trước 17:00 | 20 | 40 | 60 |
| 17:00–18:00 | 20 | 30 | 50 |
| **Tổng** | **60** | **120** | **180** |

Cửa sổ đầu dài hai giờ, nên 70 kiện không có nghĩa là đỉnh lớn nhất. Tốc độ trung bình của nó là 35 kiện/giờ; cửa sổ 16:00–17:00 là 60 kiện/giờ. Cũng chưa thể biết đỉnh 15 phút nếu thiếu phân bố chi tiết hơn.

### Kết quả đủ điều kiện dự kiến và khoảng vượt sức chở

```text
R-NAM:  20 + 280 + 40 +  80 - 10 = 410 kiện
R-DONG: 60 + 420 + 60 + 120 - 15 = 645 kiện
R-TAY:  30 + 200 + 50 + 100 -  5 = 375 kiện
Tổng:                                1.430 kiện
```

Giả sử sức chở xác nhận cho các lượt xuất, theo giới hạn kiện của ví dụ, lần lượt là 450, 600 và 400:

| Tuyến | Nhu cầu đủ điều kiện dự kiến | Sức chở xác nhận | Kết quả so sánh |
|---|---:|---:|---|
| R-NAM | 410 | 450 | Còn khoảng 40 kiện theo giới hạn kiện |
| R-DONG | 645 | 600 | Vượt khoảng 45 kiện |
| R-TAY | 375 | 400 | Còn khoảng 25 kiện theo giới hạn kiện |
| **Tổng** | **1.430** | **1.450** | Tổng còn 20 nhưng R-DONG vẫn vượt 45 |

Tổng mạng điểm còn chỗ không có nghĩa tuyến Đông đủ chỗ. Chỉ được chuyển sức chở hoặc đổi tuyến nếu có phương án vận hành khả thi, đúng đích và đúng cam kết bàn giao. Cũng phải kiểm tra cân nặng, thể tích, nhân lực xử lý và cửa xuất; bảng trên mới so sánh một giới hạn theo số kiện.

Không sửa dự báo R-DONG thành 600 để trùng sức chở. Cần giữ 645 là nhu cầu, 600 là năng lực xác nhận và 45 là khoảng cần xử lý. Phương án bổ sung chuyến hoặc chuyển lượt cần quyết định vận hành riêng, không làm biến mất nhu cầu gốc.

### Đối chiếu với lượng tiếp nhận của ca

Ngoài lượng đã tính kịp chuyến, dự kiến còn có hàng mới nhận trong ca nhưng không kịp lượt xuất tương ứng:

| Tuyến dự kiến | Hàng đến muộn so với mốc lập kế hoạch, vẫn nhận trước hết ca |
|---|---:|
| R-NAM | 35 |
| R-DONG | 90 |
| R-TAY | 50 |
| **Tổng** | **175** |

Trong 90 kiện R-DONG có 40 kiện của bảng kê dự kiến đến 18:30 đã nêu và 50 kiện ước lượng thêm đến muộn. Chúng không nằm trong `U + E` của lượt xuất 19:00.

Lượng tiếp nhận mới dự kiến đến hết ca:

```text
R đã nhận + U còn đến kịp + E thêm kịp + hàng dự kiến không kịp
= 900 + 150 + 300 + 175
= 1.525 kiện mới
```

Tổng kiện mới này khác với 1.430 kiện dự kiến đủ điều kiện xuất. Chênh lệch được giải thích bằng 110 kiện tồn đưa vào kế hoạch, 30 kiện giữ xử lý và 175 kiện mới dự kiến đến không kịp. Không có kiện mới nào biến mất chỉ vì không đi được chuyến dự kiến.

Nếu sức chở thực tế giữ nguyên và chỉ xét giới hạn kiện, lượng có thể xuất theo kế hoạch cơ sở tối đa là `410 + 600 + 375 = 1.385`. Phần còn tại điểm cuối ca dự kiến là:

```text
tồn đầu ngày + kiện mới nhận - kiện xuất
= 110 + 1.525 - 1.385
= 250 kiện
```

Đối chiếu cùng kết quả: `175 đến không kịp + 30 giữ xử lý + 45 vượt R-DONG = 250`. Đây là phép cân bằng của ví dụ với giả định không có luồng nhận, xuất hay điều chuyển khác; không phải dự báo chắc chắn rằng đúng 250 kiện sẽ tồn thực tế.

### Sản phẩm bàn giao: phiếu dự báo và quy tắc kiểm chứng

Phiếu phát hành dưới đây đi cùng các bảng tính đầu vào ở trên; đây là kết quả lập kế hoạch, không phải xác nhận đã xếp hàng lên xe.

| Trường của phiếu | Giá trị phát hành |
|---|---|
| Mã phiên bản | DI-Q7-D-1400-v1; thời điểm quan sát 14:00 ngày D, Asia/Ho_Chi_Minh |
| Phạm vi | Luồng đi tại DI-Q7; các lượt xuất R-NAM, R-DONG, R-TAY ngày D |
| Nhu cầu tiếp nhận cả ca | 1.525 kiện mới; không cộng lại 110 kiện tồn đầu ngày |
| Nhu cầu đủ điều kiện dự kiến | R-NAM 410; R-DONG 645; R-TAY 375; tổng 1.430 kiện |
| Giới hạn đã xác nhận trong bài | Số kiện: 450 / 600 / 400 tương ứng; chưa kết luận về kg, m³ và năng lực xử lý |
| Lượng có thể xuất theo giới hạn kiện | Tối đa 1.385 kiện nếu các điều kiện khác đều đạt |
| Ngoại lệ cần điều phối | R-DONG thiếu 45 kiện ở cơ sở, 75 ở kịch bản cao; không tự bù bằng chỗ tuyến khác |
| Cân bằng cuối ca cơ sở | 250 kiện = 175 dự kiến không kịp + 30 giữ xử lý + 45 vượt sức chở |
| Trách nhiệm và điều kiện phát hành | Người lập lưu đầu vào; trưởng ca xác minh năng lực; người điều phối có thẩm quyền quyết định phương án trước hạn còn khả thi |

**Bốn quyết định thiết kế và lý do:**

1. **Giữ nhu cầu và năng lực thành hai cột độc lập.** Nhờ đó 45 kiện thiếu chỗ vẫn hiện rõ, không bị mất do đặt trần dự báo ở 600.
2. **Lưu thời điểm quan sát cùng phiên bản, không chỉ thời điểm sự kiện.** Dữ liệu đồng bộ muộn có thể cải thiện bản tiếp theo nhưng không được biến thành thông tin đã biết ở bản 14:00.
3. **Giữ phần nhận muộn trong lượng tiếp nhận.** Dù không kịp lượt xuất, 175 kiện vẫn chiếm bàn nhận, vị trí lưu và nguồn lực ca; bỏ chúng sẽ làm kế hoạch nhập kho thiếu.
4. **Tách ngoại lệ giữ hàng và ngoại lệ dữ liệu theo kiện.** Lệch COD không chứng minh kiện đã rời kho; giao một phần không đưa các kiện đã có bằng chứng giao trở lại tồn của luồng đi.

Bộ tiêu chí nghiệm thu của phiếu:

| Mã | Given — dữ kiện | When — tác động | Then — kết quả phải kiểm tra |
|---|---|---|---|
| AC-01 | Bảng kê R-DONG có 100 kiện, 40 đã có trong R | Lập bản cơ sở 14:00 | U chỉ có 60; F của tuyến là 645, không phải 685 |
| AC-02 | Bản 14:00 đã phát hành; kiện trong U có quét nhận phát sinh 13:58, đồng bộ 14:20 | Lập bản 14:30 với thời gian đã xác minh | Chuyển đúng kiện từ U sang R; không cộng chồng; giữ nguyên bản 14:00 và lưu lý do cập nhật |
| AC-03 | F của R-DONG là 645, sức chở xác nhận 600 | Tổng hợp cùng hai tuyến còn lại | Báo thiếu 45 trên R-DONG dù tổng sức chở lớn hơn tổng nhu cầu 20; không tự đổi tuyến |
| AC-04 | Kiện nhận đúng 18:00, mốc lập kế hoạch của R-DONG là 18:00 | Phân cửa sổ và xét kế hoạch | Tính đúng một lần trong nhóm dự kiến kịp theo quy ước biên; xuất thực tế vẫn cần sẵn sàng trước C và đủ điều kiện |
| AC-05 | Một đơn có ba kiện; hai kiện có bằng chứng giao hợp lệ, một kiện có kế hoạch hoàn | Cập nhật dự báo nhận tại điểm xử lý hoàn | Chỉ thêm nhu cầu của kiện hoàn vào đúng luồng; không đưa ba kiện trở lại luồng đi; lệch COD nếu có vẫn đối soát riêng |

**Nhánh ngoại lệ đầu-cuối:** Nếu kiện sau mốc ước lượng hoàn tất thực tế trước giờ chốt, trưởng ca kiểm tra trạng thái sẵn sàng, giới hạn còn lại và quyền cho xuất theo quy trình. Bản kế hoạch mới ghi rõ chênh lệch so với dự kiến, còn nhật ký quét và bằng chứng bàn giao giữ nguyên; không sửa thời gian để kiện có vẻ đã đến sớm. Nếu chưa xác minh được đồng hồ thiết bị, phiếu phải công khai phần không chắc và chưa xác nhận đủ điều kiện cho kiện đó.

## 6. Thể hiện bất định mà không đánh đồng với xác suất

Lập kế hoạch cao điểm cần thấy phần nào chắc, phần nào còn dao động. Bảng kê đã xác nhận vẫn có thể đến chậm; lịch sử bốn ngày không đủ để gọi mức cao là “P90” chỉ vì đã cộng 25%.

Với R-DONG, giữ nguyên `B`, `R`, `U`, `X` của ví dụ và chỉ thay `E`:

| Kịch bản | `E` | `F = 60 + 420 + 60 + E - 15` | Vượt sức chở 600 |
|---|---:|---:|---:|
| Thấp | 90 | 615 | 15 |
| Cơ sở | 120 | 645 | 45 |
| Cao | 150 | 675 | 75 |

Các mức 90 và 150 là giả định nhạy cảm thấp hơn hoặc cao hơn cơ sở 25% cho **phần chưa biết**, không phải khoảng tin cậy thống kê. Không nhân 1,25 lên cả 645 vì cách đó làm tăng cả kiện đã nhận và tồn đã đếm chắc chắn.

Nếu vận hành cần mức bảo đảm theo xác suất, phải xây dựng và kiểm chứng phân vị dự báo bằng lịch sử phù hợp; báo rõ tỷ lệ thực tế vượt mức dự báo. Nếu chưa làm được, đặt tên “kịch bản cao để chuẩn bị” là trung thực hơn.

Ngoài độ lớn của lượng hàng, cần kiểm tra độ nhạy theo **giờ đến**. Tổng còn đến vẫn là 180 kiện nhưng chuyển 50 kiện từ 16:00 sang 18:30 có thể làm giảm lượng đi chuyến và tăng tồn cuối ca. Chỉ tăng giảm tổng lượng không thể phản ánh rủi ro dồn hàng sát giờ chốt.

Không cộng đơn giản mọi kịch bản cao độc lập thành một mức “P90 toàn điểm”. Các tuyến có thể cùng tăng do một chiến dịch chung hoặc dịch chuyển lượng qua lại. Khi tổng hợp kịch bản, phải nói rõ đang giả định những tuyến nào đồng thời tăng và vì sao.

## 7. Cập nhật trong ca và đọc kết quả để hành động

Một dự báo hữu ích phải chỉ ra **thời điểm còn kịp quyết định**. Chu kỳ cập nhật có thể là đầu ca, trước đợt lấy hàng lớn và trước từng giờ chốt. Khi sát giờ chốt hoặc có sự cố làm thay đổi đáng kể lượng hàng, cần làm mới dữ liệu nhanh hơn theo mức phục vụ mà hệ thống và vận hành đã thống nhất.

Mỗi lần cập nhật:

1. Ghi thời điểm chụp, độ trễ đồng bộ và phiên bản lịch tuyến.
2. Chuyển kiện từ phần chưa nhận sang thực nhận khi có bằng chứng hợp lệ, không cộng thêm một bản sao.
3. Cập nhật giờ đến dự kiến, tình trạng sẵn sàng và các ngoại lệ đang giữ.
4. Tính lại phần lượng còn kịp, phần dự kiến chuyển lượt và khoảng vượt năng lực từng tuyến.
5. Giải thích biến động so với bản trước: có thêm lượng mới, đổi giờ đến, đổi tuyến, thay giờ chốt hay chỉ bổ sung quét đến muộn.

Ví dụ, lúc 16:30, 20 trong 60 kiện `U` của R-DONG được xác nhận lùi giờ đến sang 18:30. Nếu các yếu tố khác không đổi, 20 kiện đó rời phần dự kiến kịp chuyến và được chuyển sang phần tiếp nhận muộn. Nhu cầu đủ điều kiện giảm từ 645 còn 625; lượng tiếp nhận cả ca không tự giảm. Vẫn cần xử lý khoảng vượt 25 kiện theo sức chở 600.

Đừng chỉ phát cảnh báo “đạt 90%”. Kết quả dành cho người điều phối cần gồm:

- Điểm, tuyến, lượt xuất và giờ chốt bị ảnh hưởng.
- Lượng dự kiến và năng lực đã xác nhận theo cùng đơn vị.
- Khoảng vượt trong kịch bản cơ sở và cao, kèm nguyên nhân chính.
- Phần dữ liệu chưa chắc: thiếu quét, lịch đến chưa xác nhận, mã tuyến chưa rõ.
- Hạn cuối cần ra quyết định và người có thẩm quyền xử lý.

Ngưỡng cảnh báo và quyền thay đổi chuyến là quy tắc cần thống nhất với vận hành. Dự báo hỗ trợ quyết định, không tự cấp quyền đổi lời hứa giao, đổi tuyến hoặc xác nhận bàn giao khi chưa có hàng.

## 8. Yêu cầu nghiệp vụ và tiêu chí nghiệm thu cho kết quả ước lượng

Một yêu cầu kiểm chứng được nên nêu rõ đầu vào, phạm vi đếm, thời điểm quan sát, quy tắc phân nhóm và cách giải thích sai lệch. Ví dụ:

> Tại mỗi lần lập dự báo, hệ thống cung cấp lượng tiếp nhận và lượng dự kiến đủ điều kiện xuất cho từng điểm, tuyến và lượt xuất; tách thực nhận, phần đã biết còn đến, phần ước lượng thêm và loại trừ. Kết quả giữ được thời điểm chụp dữ liệu, phiên bản tuyến, đơn vị đo và nguyên nhân thay đổi so với lần trước.

Các tình huống cần nghiệm thu trong phạm vi bài:

| Tình huống | Kết quả mong đợi |
|---|---|
| Một bảng kê có 100 kiện, 40 đã nhận | Thể hiện 40 trong thực nhận; tối đa 60 trong phần bảng kê chưa nhận, không thành 140 kiện |
| Gửi lại cùng sự kiện quét nhận | Lượng nhận và lượng đủ điều kiện không tăng do bản gửi lại; vẫn truy được sự kiện gốc |
| Quét phân loại đồng bộ trước quét nhận | Không tạo thêm kiện; giữ dấu hiệu cần đối chiếu trình tự và xử lý theo quy tắc bằng chứng đã thống nhất |
| Nhận lúc 13:58, đồng bộ lúc 14:20 | Bản 14:00 giữ lịch sử quan sát; bản sau bổ sung khi thời gian hợp lệ và không đếm chồng với bảng kê |
| Kiện chuyển từ R-DONG sang R-TAY | Giảm ở tuyến cũ, tăng ở tuyến mới theo hiệu lực; tổng kiện duy nhất của điểm không tăng |
| Kiện đến đúng mốc nhận lập kế hoạch | Áp dụng nhất quán quy ước biên; ví dụ này nhận đúng 18:00 thuộc phần dự kiến kịp R-DONG, nhưng phải đáp ứng các điều kiện khác |
| Kiện nhận sau mốc ước lượng nhưng sẵn sàng trước giờ chốt | Không tự loại chỉ vì vượt mốc ước lượng; quyết định xuất theo điều kiện thực tế và quy trình, đồng thời ghi chênh lệch dự báo |
| Hai trong ba kiện của một đơn đã giao, một kiện đang hoàn | Chỉ đưa kiện hoàn vào đúng luồng và điểm tiếp nhận dự kiến, không đưa cả đơn ba kiện trở lại luồng đi |
| Có lệch COD trong đối soát | Tách ngoại lệ tài chính khỏi lượng vật lý; chỉ giảm lượng đủ điều kiện khi có quy tắc giữ và kiện liên quan rõ ràng |
| Chưa xác định được tuyến của 12 kiện | Hiển thị 12 kiện ở nhóm chưa phân tuyến; không mất khỏi tổng tiếp nhận và không bị gán tùy ý |
| Tổng sức chở đủ nhưng một tuyến thiếu | Vẫn nêu rõ tuyến thiếu; không tự lấy sức chở tuyến khác bù khi chưa có phương án được phép |

Về theo dõi chất lượng, cần so sánh đúng cùng phạm vi dự báo:

- Dự báo tiếp nhận so với số nhận thực tế của cùng điểm và cửa sổ.
- Dự báo lượng đủ điều kiện so với tập kiện thực tế đủ điều kiện tại giờ chốt, không chỉ số đã xếp xe. Xe thiếu chỗ là giới hạn năng lực, không phải bằng chứng nhu cầu thấp hơn.
- Sai lệch theo tuyến và theo giờ chốt; tổng ngày đúng vẫn có thể che giấu một tuyến thiếu nặng.
- Sai lệch do thay đổi nhu cầu tách khỏi sai lệch do quét trễ, sai tuyến, thay lịch và thiếu dữ liệu.

Có thể dùng `sai lệch = thực tế - dự báo`; giá trị dương là dự báo thiếu theo quy ước này. Nếu dùng tỷ lệ, phải nêu mẫu số và cách xử lý khi thực tế bằng 0. Không chấm chất lượng bản dự báo bằng dữ liệu đã được biết sau thời điểm lập mà không lưu dấu vết hiệu chỉnh.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Dùng tổng đơn hoặc dòng quét làm số kiện | Quan hệ một-nhiều và gửi lại sự kiện làm thiếu hoặc tăng giả khối lượng xử lý | Quy về mã kiện, đợt nhận và loại thao tác; ví dụ một đơn ba kiện là ba kiện, một sự kiện gửi lại vẫn một sự kiện |
| Cộng cả bảng kê chưa lọc vào thực nhận | 40 kiện đã nhận trong bảng kê 100 bị tính hai lần, tạo 140 thay vì 100 | Tách giao của bảng kê với thực nhận; chỉ 60 kiện còn lại được xem xét cho U, rồi loại phần đến không kịp |
| Lấy giờ xe chạy làm giờ nhận cuối cùng | Bỏ qua nhận, phân loại và bàn giao khiến kế hoạch vượt thời gian xử lý | Ghi C và L riêng, dùng C − L làm mốc ước lượng; kiểm tra trạng thái sẵn sàng để quyết định xuất thực tế |
| Chia đều tổng hai giờ thành các đỉnh 15 phút | Tự tạo độ chi tiết không được dữ liệu hỗ trợ, bố trí ca sai thời điểm | Giữ cửa sổ gốc và so tốc độ theo cùng đơn vị; chỉ tách nhỏ khi có lịch đến hoặc lịch sử đủ chi tiết |
| Cắt F xuống bằng sức chở, hoặc tự bù giữa tuyến | Nhầm nhu cầu với lượng có thể xuất, che khuất tồn và sai đích bàn giao | Giữ F = 645, năng lực 600 và thiếu 45 riêng; chỉ đổi phương án sau xác nhận khả thi và phê duyệt |
| Ghi đè dự báo cũ khi dữ liệu offline về | Dùng thông tin tương lai để đánh giá quá khứ, làm sai độ chính xác dự báo | Lưu phiên bản theo thời điểm quan sát; đưa sự kiện đến muộn vào bản mới với occurred_at, ingested_at và lý do |
| Giữ cả đơn vì lệch COD, hoặc đưa cả đơn giao một phần vào hoàn | Dùng trạng thái tài chính hoặc trạng thái đơn thay trạng thái kiện, làm sai nhu cầu vật lý | Đối chiếu từng kiện với bằng chứng giao, điểm nhận hoàn và quy tắc giữ cụ thể; chỉ trừ X khi kiện đã nằm trong tập gộp và thực sự bị giữ |

## Bài thực hành

Bốn bài dưới đây là các tình huống độc lập, không cộng dồn thay đổi giữa các bài. Toàn bộ số liệu là giả định cho hàng bán lẻ thông thường; chỉ xét giới hạn kiện khi đề không nêu giới hạn khác.

### Bài 1 — Tách lượng tiếp nhận khỏi lượng đi chuyến

Tại DI-TB, lúc 13:00 ngày D, cùng một tuyến và lượt xuất có B = 12 kiện tồn đầu ngày, R = 88 kiện mới đã nhận. Một bảng kê 80 kiện có 30 kiện đã nằm trong R; trong phần chưa nhận có 10 kiện dự kiến đến sau mốc nhận lập kế hoạch, 40 kiện còn lại đến kịp. Phần E chưa biết, dự kiến đến kịp, là 25 kiện. Có X = 5 kiện đang giữ, đã nằm trong B + R và chưa bị trừ ở đâu. Sức chở xác nhận 150 kiện. Không có lượng nhận thêm ngoài các phần đã nêu.

**Đầu ra:** Tính U, F, khoảng vượt sức chở và lượng tiếp nhận mới cả ca. Giải thích vì sao hai lượng dự báo khác nhau và chỉ ra 10 kiện đến muộn nằm ở đâu.

### Bài 2 — Quét trùng, mất mạng và sai thứ tự

Tại DI-BT ngày D, phạm vi có ba kiện K-A, K-B, K-C. Chỉ sự kiện nhận hợp lệ, đủ bằng chứng tại điểm mới tăng R; quét phân loại đơn lẻ thiếu bằng chứng nhận phải chờ xác minh. Không có quy tắc nào cho phép tự coi quét phân loại là quét nhận.

| Kiện / mã sự kiện | Loại | occurred_at | ingested_at | Ghi chú |
|---|---|---|---|---|
| K-A / E01 | Nhận | 16:55 | 16:56 | Hợp lệ |
| K-A / E01 | Nhận gửi lại | 16:55 | 17:10 | Cùng mã và cùng nội dung |
| K-B / E02 | Nhận | 16:58 | 17:12 | Mất mạng; thời điểm phát sinh đã được xác minh |
| K-C / E03 | Phân loại | 16:59 | 17:00 | Chưa có bằng chứng nhận hợp lệ |

Hai bản dự báo chụp dữ liệu lần lượt lúc 17:00 và 17:15; bản 17:00 đã bao gồm thông tin đồng bộ đúng 17:00. Mốc nhận lập kế hoạch là 17:00, kể cả đúng mốc; C = 17:30. Chưa có bằng chứng hoàn tất các công đoạn còn lại.

**Đầu ra:** Lập bảng R đã quan sát được tại mỗi bản, nêu cách xử lý E01 lặp và K-C. Giải thích có được sửa lịch sử bản 17:00 hay xác nhận K-B chắc chắn xuất được chỉ vì occurred_at của sự kiện nhận trước mốc hay không.

### Bài 3 — Đổi giờ đến nhưng không đổi số kiện

Tại DI-Q7, bản cơ sở 14:00 ngày D của R-DONG có B = 60, R = 420, U = 60, E = 120, X = 15 kiện, sức chở 600. X nằm trong B + R và chưa bị trừ trước đó. R-NAM có F = 410, sức chở 450; R-TAY có F = 375, sức chở 400. Toàn điểm có tồn đầu ngày 110, tiếp nhận mới dự kiến cả ca 1.525, hàng dự kiến không kịp 175 và kiện giữ xử lý 30. Không có luồng khác, không có chuyến nào đã xuất trước thời điểm chụp.

Tại 14:30 xuất hiện các thông tin mới sau, độc lập với tình huống cập nhật 16:30 ở mục 7:

- 30 kiện vốn nằm trong U = 60 đã được nhận hợp lệ và vẫn dự kiến kịp chuyến.
- Trong 30 kiện còn lại của U, có 10 kiện chuyển giờ đến sang 18:30, dự kiến không kịp chuyến 19:00 theo giả định thời gian xử lý 60 phút và C = 19:00.
- 5 trong 15 kiện bị giữ thuộc X đã hoàn tất xử lý thông tin và được xác nhận đủ điều kiện xuất.
- E = 120, tồn đầu ngày và các dữ kiện khác không đổi; không có kiện mới ngoài các kiện đã nằm trong kế hoạch cơ sở.

**Đầu ra:** Tính lại B, R, U, E, X, F của R-DONG, phần vượt sức chở, lượng tiếp nhận mới cả ca toàn điểm, lượng có thể xuất và tổng tồn cuối ca. Đối chiếu tồn theo ba nguyên nhân để kiểm tra không mất kiện.

### Bài 4 — Thiết kế báo cáo quyết định khi tổng đủ nhưng tuyến thiếu

DI-HM lập dự báo lúc 16:00 ngày D, múi giờ Asia/Ho_Chi_Minh. Tuyến R-A có C = 18:30, L = 30 phút; tuyến R-B có C = 19:00, L = 30 phút. Nhu cầu đã được phân theo mốc nhận lập kế hoạch, loại trùng và loại trừ đúng một lần:

| Tuyến | F cơ sở | Thay đổi ở kịch bản cao | Sức chở xác nhận |
|---|---:|---|---:|
| R-A | 145 kiện | Chỉ E tăng thêm 20 kiện, các phần khác giữ nguyên | 130 kiện |
| R-B | 95 kiện | Không đổi | 110 kiện |

Chưa có phương án chuyển tuyến hay bổ sung chuyến được phép. Khối lượng, thể tích và năng lực xử lý chưa được xác minh. Người điều phối có thẩm quyền cần nhận cảnh báo trước hạn quyết định nội bộ 17:15; đây là dữ kiện của tình huống, không phải định mức chung.

**Đầu ra:** Thiết kế bảng báo cáo cơ sở/cao, hai mốc nhận lập kế hoạch, ít nhất bốn kiểm tra trước khi chốt phương án và ba tiêu chí Given–When–Then. Nêu rõ nội dung phải chuyển cho điều phối và điều không được hệ thống tự quyết.

## Câu hỏi tự kiểm tra

1. Khi nào cộng lượt nhận tại hai điểm là hợp lệ nhưng không được gọi là tổng kiện duy nhất của mạng lưới?
2. Vì sao U phải được loại khỏi dữ liệu lịch sử dùng ước lượng E khi chọn mô hình phân rã B + R + U + E − X?
3. C − L khác gì với giờ chốt sẵn sàng xuất C, và một kiện qua mốc C − L có nhất thiết bị từ chối không?
4. Vì sao đối chiếu dự báo lượng đủ điều kiện với số đã xếp xe có thể kết luận sai về chất lượng dự báo?
5. Nếu một đơn có nhiều kiện, một kiện đang hoàn và tài chính báo lệch COD, dữ liệu nào quyết định nhu cầu vật lý?
6. Vì sao kịch bản E tăng 25% không tự trở thành dự báo P90, và tại sao không tăng toàn bộ F lên 25%?

## Đáp án gợi ý

<details>
<summary>Đáp án Bài thực hành 1–4</summary>

### Bài 1

U = 80 − 30 − 10 = 40 kiện. F = 12 + 88 + 40 + 25 − 5 = **160 kiện**, vượt sức chở 150 là **10 kiện**. Lượng tiếp nhận mới cả ca = 88 + 40 + 25 + 10 = **163 kiện**.

Lượng tiếp nhận không có 12 kiện tồn đầu ngày và vẫn có 10 kiện đến muộn; lượng đủ điều kiện lại có tồn đầu ngày nhưng trừ 5 kiện đang giữ. Mười kiện đến muộn vẫn cần nguồn lực nhận và lưu, không được xóa khỏi dự báo ca chỉ vì không vào F của lượt này. Mười kiện vượt sức chở và mười kiện đến muộn là hai tập khác nhau, không được mặc nhiên xem là một.

### Bài 2

| Phiên bản | R đã quan sát hợp lệ | Giải thích |
|---|---:|---|
| 17:00 | 1 kiện: K-A | E02 chưa đồng bộ; E03 không đáp ứng quy tắc nhận của đề |
| 17:15 | 2 kiện: K-A, K-B | E01 lặp không tăng số; E02 đã có bằng chứng và đồng bộ |

K-C ở danh sách chờ đối chiếu sự kiện, không tự tạo kiện thứ hai hoặc tự ghi nhận đã nhận. Lưu E03 và kiểm tra bằng chứng bàn giao, nhật ký nhận, độ tin cậy đồng hồ theo quy trình; kết quả xác minh chỉ cập nhật bản sau.

Không ghi đè bản 17:00 bằng E02 biết lúc 17:12, vì làm vậy dùng dữ liệu tương lai để đánh giá bản cũ. K-B nhận lúc 16:58 nên không bị coi là đến muộn chỉ do đồng bộ trễ, nhưng chưa được xác nhận xuất được: còn phải hoàn thành công đoạn bắt buộc trước C, hết ngoại lệ giữ và có sức chở.

### Bài 3

30 kiện từ chưa nhận chuyển sang thực nhận không làm tăng tổng nhu cầu. 10 kiện đổi giờ đến làm giảm lượng dự kiến kịp chuyến nhưng không giảm lượng nhận cả ca. 5 kiện được gỡ giữ làm giảm loại trừ:

```text
B = 60
R = 420 + 30 = 450
U = 60 - 30 - 10 = 20
E = 120
X = 15 - 5 = 10

F mới = 60 + 450 + 20 + 120 - 10 = 640 kiện
Vượt sức chở = 640 - 600 = 40 kiện
```

Lượng tiếp nhận mới cả ca toàn điểm vẫn là **1.525 kiện**. Tổng lượng đủ điều kiện toàn điểm là 410 + 640 + 375 = **1.425**, nhưng lượng có thể xuất theo sức chở không đổi, vẫn là 410 + 600 + 375 = **1.385**. Tổng tồn cuối ca dự kiến vẫn là 110 + 1.525 − 1.385 = **250 kiện**.

Cơ cấu tồn thay đổi: hàng dự kiến không kịp tăng từ 175 lên 185; kiện bị giữ giảm từ 30 xuống 25; phần vượt R-DONG giảm từ 45 xuống 40. Đối chiếu: 185 + 25 + 40 = 250. Cùng một lượng tồn, nguyên nhân có thể khác; nguyên nhân quyết định bộ phận nào phải xử lý tiếp.

### Bài 4

Mốc nhận lập kế hoạch R-A là **18:00**, R-B là **18:30**. Đó là mốc ước lượng C − L, không phải quyền tự động nhận/xuất hoặc từ chối.

| Tuyến | F cơ sở | F cao | Sức chở | Khoảng vượt cơ sở / cao |
|---|---:|---:|---:|---|
| R-A | 145 | 165 | 130 | 15 / 35 kiện |
| R-B | 95 | 95 | 110 | 0 / 0; còn 15 kiện theo giới hạn kiện ở cả hai kịch bản |
| Tổng | 240 | 260 | 240 | Tổng số học 0 / 20, nhưng riêng R-A thiếu 15 / 35 |

Tối đa theo giới hạn kiện và tuyến hiện tại ở cả hai kịch bản là 130 + 95 = 225; không phải 240 ở cơ sở vì 15 chỗ trống R-B chưa dùng được cho R-A. Chưa thể cam kết 225 sẽ xuất thực tế khi thiếu kiểm chứng các giới hạn khác.

Bốn kiểm tra: (1) cân nặng/thể tích theo giới hạn từng chuyến; (2) nhân lực, bàn phân loại, cửa xuất và thời gian hoàn tất trước C; (3) tính hợp lệ của tuyến, đích đến, cam kết và quyền phê duyệt nếu đổi phương án; (4) độ trễ quét, danh sách giữ, phiên bản lịch và tính không chồng lấn của các phần dự báo.

Gửi điều phối trước 17:15: phiên bản 16:00, hai tuyến và giờ chốt, thiếu R-A 15/35 kiện, chỗ R-B chưa thể bù, các kiểm chứng còn thiếu và phương án cần được xem xét. Hệ thống chỉ cảnh báo, không tự đặt chuyến, đổi tuyến, sửa cam kết hay xác nhận bàn giao.

Ba tiêu chí nghiệm thu mẫu:

- **Given** F của R-A là 145 và sức chở 130, **When** lập báo cáo cơ sở, **Then** giữ nguyên 145 và nêu thiếu 15, kể cả tổng toàn điểm bằng sức chở.
- **Given** chỉ E của R-A tăng 20, **When** lập kịch bản cao, **Then** R-A là 165, thiếu 35; R-B và các phần đã nhận không bị tăng theo.
- **Given** R-B còn 15 chỗ nhưng chưa có phê duyệt đổi phương án, **When** hệ thống phát hiện thiếu ở R-A, **Then** chuyển ngoại lệ đến điều phối trước 17:15 và không tự chuyển kiện hoặc xác nhận xuất.

</details>

<details>
<summary>Đáp án Câu hỏi tự kiểm tra 1–6</summary>

1. Khi đo công việc tiếp nhận theo từng điểm, cùng một kiện nhận ở điểm gom rồi kho trung chuyển tạo hai lượt tiếp nhận hợp lệ. Tổng kiện duy nhất của mạng lưới vẫn là một vì đối tượng vật lý không nhân đôi.
2. Vì U đã được cộng riêng từ phần đã biết tại thời điểm chụp. Nếu E học cả phần đó rồi lại cộng U, một nhu cầu được tính hai lần; phải tái dựng thông tin đã biết ở từng mốc lịch sử hoặc chọn mô hình dự báo toàn bộ lượng còn đến mà không cộng U riêng.
3. C − L là mốc nhận dùng lập kế hoạch sau khi chừa thời gian xử lý; C là thời điểm phải sẵn sàng xuất. Kiện qua mốc kế hoạch không mặc nhiên bị từ chối nếu quy trình cho phép và thực tế hoàn tất trước C; kiện nhận sớm cũng chưa chắc đủ điều kiện.
4. Xe thiếu chỗ có thể chỉ xếp được 600 trong khi có 645 kiện thực tế đủ điều kiện. So với số xếp xe sẽ đánh giá dự báo cao sai 45 kiện, dù đó là thiếu năng lực; cần đo tập đủ điều kiện cùng phạm vi và giờ chốt.
5. Mã kiện, vị trí/đợt nhận, kế hoạch hoàn và bằng chứng giao, nhận, bàn giao hợp lệ xác định luồng vật lý. Bảng kê COD xác định nghĩa vụ tài chính; chỉ làm thay đổi lượng đủ điều kiện khi có quy tắc giữ rõ ràng cho đúng kiện, không tự nhân nhu cầu theo cả đơn.
6. Mức cộng 25% là giả định nhạy cảm, chưa có kiểm chứng tỷ lệ vượt trong lịch sử để gọi P90. Chỉ E thay đổi trong giả định ấy; tăng cả F sẽ làm tăng giả cả tồn và kiện đã nhận, khiến kịch bản không còn phản ánh nguồn bất định đã nêu.

</details>

## Checklist nghiệm thu

- [ ] Mỗi dòng có ngày vận hành, điểm nhập, hướng luồng, tuyến/lượt xuất, cửa sổ, đơn vị và múi giờ rõ ràng.
- [ ] Bảng liên kết đơn–kiện–vận đơn và đợt nhận ngăn đếm trùng; số lần giao không bị dùng thay số kiện mới.
- [ ] C và L có căn cứ, quy ước nhận đúng mốc C − L được kiểm tra bằng một ca biên.
- [ ] B, R, U, E không chồng lấn; X truy được về phần đã bao gồm và mỗi loại trừ chỉ áp dụng một lần.
- [ ] Sự kiện gửi lại không tăng R; quét lại hợp lệ không bị xóa nhầm khỏi chỉ tiêu lượt xử lý.
- [ ] Bản chụp lưu occurred_at, ingested_at, độ trễ và phiên bản; dữ liệu offline chỉ cập nhật bản mới, không sửa lịch sử quan sát.
- [ ] Kiện chưa phân tuyến, thiếu nhận hoặc sai thứ tự có danh sách chờ xác minh, không mất khỏi báo cáo và không bị gán tuyến tùy ý.
- [ ] Giao một phần, hoàn và lệch COD được đối chiếu theo kiện và bằng chứng, chỉ giữ hàng khi có quy tắc và thẩm quyền rõ ràng.
- [ ] Lượng tiếp nhận gồm cả phần đến muộn; lượng đủ điều kiện, lượng có thể xuất và tồn cuối ca đối chiếu được cùng phạm vi.
- [ ] Cảnh báo so theo từng tuyến và từng giới hạn kiện/kg/m³/xử lý phù hợp; không lấy tổng chỗ trống che thiếu của một tuyến.
- [ ] Kịch bản ghi phần thay đổi, giả định và nguồn dữ liệu; không gắn nhãn phân vị xác suất khi chưa kiểm chứng.
- [ ] Báo cáo nêu khoảng thiếu, phần dữ liệu chưa chắc, hạn quyết định và người xử lý; không tự đổi tuyến, cam kết hoặc bằng chứng bàn giao.

## Tổng kết

Điểm cốt lõi của bài toán không phải một công thức dự báo phức tạp. Đó là giữ đúng đối tượng đếm, phân rã không chồng lấn, xét hàng theo nơi và thời điểm thực sự có thể xử lý, đồng thời để lộ khoảng thiếu năng lực thay vì che nó bằng số tổng.

## Tài liệu tham khảo

- [GS1 — EPCIS Standard](https://www.gs1.org/standards/epcis): Tra cứu mô hình sự kiện theo dõi hàng và dấu thời gian nghiệp vụ/ghi nhận, làm cơ sở xác định dữ liệu đã quan sát, bàn giao và sự kiện gửi lại trong bảng lượng hàng.
- [NIST/SEMATECH — e-Handbook of Statistical Methods: Introduction to Time Series Analysis](https://www.itl.nist.gov/div898/handbook/pmc/section4/pmc4.htm): Tra cứu chuỗi thời gian và các phương pháp dự báo cơ bản để lựa chọn cách ước lượng phần lượng còn đến, kiểm tra giả định và đánh giá sai lệch.
- [ASCM — Supply Chain Operations Reference Digital Standard, SCOR DS](https://www.ascm.org/): Tra cứu tài liệu SCOR DS, đặc biệt nhóm quy trình Plan, để đối chiếu nhu cầu, nguồn lực và ngoại lệ trong lập kế hoạch chuỗi cung ứng. Liên kết tới trang gốc chính thức; tìm theo tên chuẩn.
- [SAP Help Portal — SAP Integrated Business Planning, Time-Series-Based Supply Planning](https://help.sap.com/): Tra cứu tài liệu về nhu cầu năng lực, nguồn cung năng lực và mức sử dụng năng lực để thiết kế bảng so sánh tải theo kỳ/thời gian. Liên kết tới cổng tài liệu chính thức; tìm theo tên sản phẩm và mục nêu trên.
