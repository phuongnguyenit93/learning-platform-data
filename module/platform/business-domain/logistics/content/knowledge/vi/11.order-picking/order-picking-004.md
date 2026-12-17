# Lấy theo đơn, theo vùng và theo nhóm đơn trong từng mô hình kho

> **Trọng tâm:** chọn và kết hợp lấy theo đơn, theo vùng và theo nhóm dựa trên luồng hàng, năng lực bàn giao và khả năng tách đúng từng đơn, không chỉ dựa trên quãng đường đi. **Nguyên tắc cốt lõi:** mỗi lượng hàng phải truy được về dòng đơn và bằng chứng tiếp nhận; hoàn tất một tác vụ, vùng hoặc nhóm không tự chứng minh mọi đơn đã đủ hay đã giao cho khách.

## Mục tiêu học tập

- Phân biệt lấy theo đơn, lấy theo vùng, lấy theo nhóm và đợt phát hành công việc.
- Chọn tổ hợp phù hợp với kho nhỏ, kho thương mại điện tử, kho phân phối hoặc kho nhiều chủ hàng.
- Thiết lập quy tắc phân bổ, bàn giao và xử lý thiếu hàng mà không làm mất liên kết đến từng dòng đơn.
- Viết tiêu chí nghiệm thu cho quét trùng, mất kết nối, cập nhật sai thứ tự và hoàn thành một phần.
- Theo dõi kết quả lấy hàng đến kiện xuất kho, đồng thời không đánh đồng chúng với kết quả giao nhận hay đối soát COD.

## 1. Bài toán nghiệp vụ: đi ít hơn nhưng vẫn giao đúng từng đơn

Một kho có thể giảm quãng đường lấy hàng bằng cách gom nhiều đơn vào cùng chuyến đi. Tuy nhiên, hàng lấy nhanh hơn chưa chắc làm đơn ra cửa kho nhanh hơn. Nếu khu phân loại bị nghẽn, khay bị nhầm hoặc thiếu một sản phẩm khiến cả nhóm phải chờ, lợi ích ở lối đi có thể chuyển thành chi phí ở bàn đóng gói.

Bài học này xem phương pháp lấy hàng như một lựa chọn về tổ chức công việc và bảo toàn trách nhiệm. Người phân tích cần làm rõ: lấy hàng cho nhu cầu nào, ai giữ hàng ở từng đoạn, khi nào hàng được coi là đủ cho một đơn, và bằng chứng nào cho phép chuyển sang công đoạn tiếp theo.

**Phạm vi:** lấy sản phẩm từ vị trí tồn kho để thực hiện đơn xuất của kho hoàn tất đơn hàng hoặc kho phân phối. Ở bưu cục và trung tâm trung chuyển, đối tượng thường là kiện đã đóng; phân loại kiện theo tuyến không mặc nhiên cho phép mở kiện để lấy từng SKU. Đừng đưa quy trình lấy sản phẩm của kho hoàn tất đơn vào một điểm chỉ có trách nhiệm nhận, chia chọn và bàn giao kiện.

Các mã, số lượng và quy tắc vận hành trong ví dụ dưới đây là dữ liệu giả định phục vụ học tập. Doanh nghiệp phải xác nhận chúng theo hợp đồng dịch vụ, chính sách tồn kho và điều kiện thực tế của mình.

## 2. Đúng đối tượng trước khi chọn phương pháp

### 2.1. Những mã cần tách riêng

| Đối tượng | Ý nghĩa trong lấy hàng | Điều không được suy diễn |
|---|---|---|
| Đơn hàng | Nhu cầu thực hiện cho một khách hoặc điểm nhận | Một đơn luôn bằng một kiện hay một vận đơn |
| Dòng đơn | SKU, biến thể, đơn vị tính và lượng cần đáp ứng | Hai dòng cùng tên thương mại là hàng có thể thay thế cho nhau |
| Đơn vị tồn kho | Hàng tại vị trí xác định, có chủ hàng, tình trạng và thông tin lô/serial nếu áp dụng | Hàng có mặt vật lý đều được phép lấy |
| Tác vụ lấy hàng | Phần công việc được giao để đáp ứng một hoặc nhiều dòng đơn | Hoàn tất tác vụ nghĩa là đơn đã xuất kho |
| Nhóm lấy hàng | Tập công việc được thực hiện cùng nhau | Nhóm là khách nhận hoặc là chuyến giao cuối cùng |
| Khay/thùng luân chuyển | Vật chứa dùng khi lấy, di chuyển hoặc gom hàng trong kho | Mã khay luôn là mã kiện gửi khách |
| Kiện hàng | Đơn vị đóng gói đã được xác định nội dung để vận chuyển | Quét một kiện chứng minh mọi đơn liên quan đã giao đủ |
| Vận đơn | Hồ sơ/chứng từ vận chuyển theo cách tổ chức của dịch vụ | Vận đơn có quan hệ một-một cố định với đơn hoặc kiện |
| Lần giao | Một lần thực hiện giao của vận đơn/kiện theo quy định dịch vụ | Thất bại một lần giao nghĩa là phải lấy lại hàng tại kho nguồn |

Trong phạm vi ví dụ, một khay có thể được gắn tạm với một đơn; sau đóng gói mới sinh kiện gửi khách. Doanh nghiệp khác có thể dùng vật chứa xuyên suốt. Khi đó phải ghi rõ mốc chuyển vai trò và nội dung đã được xác nhận, thay vì suy ra chỉ từ việc giữ nguyên mã vật chứa.

Chuẩn GS1 CBV phân biệt bước chọn hàng để đáp ứng đơn với bước đưa hàng vào vật chứa lớn hơn. Sự phân biệt này giúp gọi tên sự kiện chính xác, nhưng không tự quyết định chính sách hoàn tất đơn của doanh nghiệp. [GS1, Core Business Vocabulary 2.0, mục Business step identifiers](https://ref.gs1.org/standards/cbv/2.0.0/)

### 2.2. Các trục tổ chức có thể kết hợp

Ba câu hỏi dưới đây là các trục khác nhau:

1. **Gom nhu cầu như thế nào?** Một đơn mỗi chuyến, hay nhiều đơn chung một chuyến?
2. **Phân công không gian như thế nào?** Một người đi toàn bộ khu vực, hay mỗi người chỉ phụ trách một vùng?
3. **Tách hàng theo đơn ở đâu?** Ngay khi lấy vào từng ô xe đẩy, hay sau đó tại trạm phân loại?

Đợt phát hành, thường gọi là **wave**, trả lời câu hỏi khác: công việc nào được phép đưa ra thực hiện cùng một nhịp theo năng lực và hạn bàn giao. Trong bài này, wave không được dùng như từ đồng nghĩa với batch. Một wave có thể chứa nhiều nhóm lấy; nhóm có thể chia tác vụ qua nhiều vùng. Tên gọi trong phần mềm có thể khác, nên tài liệu nghiệp vụ phải mô tả hành vi thay vì chỉ ghi tên phương pháp.

Ví dụ: đợt W01 có 60 đơn; kho chia thành 10 nhóm, mỗi nhóm 6 đơn; vùng A và B lấy riêng, đưa về trạm gom theo đơn. Đây là **phát hành theo đợt + nhóm nhiều đơn + lấy theo vùng + gom tại trạm**, không phải bốn phương pháp loại trừ nhau.

## 3. Lấy theo đơn: đơn giản về tách hàng, nhạy với quãng đường

### 3.1. Cách tổ chức

Lấy theo đơn, theo cách dùng trong bài này, là người lấy thực hiện nhu cầu của một đơn trong một lượt công việc và giữ hàng của đơn đó tách khỏi các đơn khác. Một đơn lớn vẫn có thể phải chia thành nhiều tác vụ, nhiều chuyến hoặc nhiều vật chứa theo sức chứa và quy định xử lý hàng.

Luồng cơ bản:

1. Đơn đã đủ điều kiện được phát hành; các dòng được phân bổ nguồn tồn phù hợp.
2. Người lấy nhận tác vụ, khay đích và chỉ dẫn vị trí.
3. Tại vị trí, đối chiếu mã hàng, biến thể, lô/serial nếu có và đơn vị tính.
4. Xác nhận lượng thực lấy; đưa vào vật chứa đã gắn với đơn.
5. Nếu thiếu, ghi lượng thực tế cùng lý do; tách phần thiếu để xử lý.
6. Bàn giao vật chứa đến khu kiểm tra/đóng gói và xác nhận người hoặc vị trí nhận.

Hàng không bị trộn giữa đơn làm giảm một lớp phân loại, nhưng vẫn có thể sai SKU, sai biến thể, sai đơn vị hoặc lấy vượt lượng. Vì vậy, “mỗi chuyến một đơn” không phải lý do bỏ xác nhận hàng và khay.

### 3.2. Khi nào đáng chọn?

Phù hợp để xem xét khi lượng đơn chưa cao; đơn ít trùng SKU; một đơn cồng kềnh chiếm gần hết xe đẩy; đơn cần kiểm tra riêng; hoặc hạn xử lý không cho phép chờ gom đủ nhóm. Kho nhỏ có đường đi ngắn và bàn đóng gói dùng chung thường có thể bắt đầu từ đây để giữ luồng dễ kiểm soát.

Điểm yếu xuất hiện khi nhiều người liên tục quay lại cùng vị trí cho các đơn giống nhau. Lúc đó nên đo thời gian đi, mức ùn tắc và số đơn hoàn tất toàn luồng. Không nên kết luận phải chuyển sang batch chỉ dựa vào số lượng đơn tăng.

**Ví dụ:** một kho có đơn mua cả bộ bàn ghế và các đơn phụ kiện nhỏ. Nhóm bàn ghế nên có luồng theo đơn/đơn vị xử lý riêng nếu xe chở và khu chờ không hỗ trợ trộn. Các đơn phụ kiện có thể áp dụng nhóm nhiều đơn. Một kho không bắt buộc dùng một phương pháp cho mọi đơn.

### 3.3. Điểm quyết định nghiệp vụ

- Một đơn được tách mấy chuyến, theo thể tích hay loại hàng?
- Ai gom các chuyến lại và xác nhận đã đủ mọi tác vụ bắt buộc?
- Đơn gấp được phát hành riêng hay chen vào công việc đang làm? Phần đã lấy được bảo toàn thế nào?
- Nếu khách hủy sau khi đã lấy, ai chặn đóng gói, kiểm đếm và đưa hàng về nguồn tồn hợp lệ?
- Nếu khay đầy, khay bổ sung được gắn vào cùng đơn bằng quan hệ nào?

Không cho phép thay đơn đang gắn với khay bằng cách sửa nhãn đơn thuần khi khay còn hàng. Đó là một giao dịch chuyển nội dung phải có xác nhận, không phải thay đổi thông tin hiển thị.

## 4. Lấy theo vùng: tối ưu phạm vi di chuyển, tăng yêu cầu bàn giao

### 4.1. Vùng là ranh giới công việc

Lấy theo vùng chia khu lấy hàng thành các khu vực phụ trách. Người lấy xử lý phần nhu cầu thuộc vùng của mình. Oracle mô tả phương pháp này bằng việc chia hàng theo các vùng và nhân viên lấy trong vùng được phân công. [Oracle Warehouse Management, Zone Picking](https://docs.oracle.com/en/cloud/saas/warehouse-management/26a/owmol/executing-pick-zone-tasks-in-the-rf.html)

Vùng có thể dựa vào mặt bằng, loại thiết bị, điều kiện bảo quản hoặc kỹ năng xử lý. Không nên chia vùng chỉ theo sơ đồ kho đẹp mắt nếu một vùng chứa hầu hết SKU bán chạy còn vùng khác gần như không có việc. Mỗi vùng cần có điểm vào, điểm ra, sức chứa chờ và cách ghi nhận ngoại lệ.

### 4.2. Hai cách phối hợp phổ biến

| Cách phối hợp | Luồng hàng | Điều kiện hoàn tất đơn | Rủi ro trọng tâm |
|---|---|---|---|
| Chuyển tiếp vật chứa qua vùng, thường gọi pick-and-pass | Cùng khay đi qua các vùng có nhu cầu | Mọi phần công việc bắt buộc đã hoàn tất và khay được nhận tại đích | Bỏ sót vùng, khay bị kẹt, vùng sau nhận nhầm khay |
| Lấy riêng rồi gom theo đơn | Mỗi vùng có khay/phần hàng riêng, cùng đi về điểm gom | Các phần hàng được đối chiếu về đúng đơn và đủ lượng | Phần hàng đến lệch nhịp, ghép sai đơn, thiếu chỗ chờ |

Với chuyển tiếp, không nhất thiết khay phải đi qua mọi vùng trong kho. Nó phải đi qua đúng các vùng còn công việc của mình theo tuyến được duyệt. Với lấy riêng, một vùng xong trước không làm đơn tự động đủ hàng.

### 4.3. Bàn giao phải chứng minh điều gì?

Giả sử khay T18 chứa phần hàng của đơn O18 tại vùng A. Người A đưa khay ra điểm D-AB. Quy tắc mẫu nên phân biệt:

- **Đã đặt tại điểm chờ:** biết người giao, khay, điểm đặt, nội dung đã xác nhận và thời điểm ghi nhận.
- **Đã được vùng B tiếp nhận:** người/vị trí nhận xác nhận đúng khay và tình trạng nhận; có thể kèm kiểm đếm theo mức kiểm soát đã chọn.
- **Có chênh lệch:** khay đang ở đâu, người nào giữ, phần nào được tiếp tục và ai xử lý sai khác.

Nếu điểm chờ là khu chung không có người nhận ngay, chính sách phải nêu người chịu trách nhiệm theo dõi khay trong khoảng chờ. Một lần quét “đặt xuống” không được giả làm chữ ký nhận của vùng B. Nếu kho dùng xác nhận tự động tại cổng, cần xác định sự kiện đó chứng minh khay đi qua điểm hay chứng minh chuyển trách nhiệm theo thỏa thuận nào.

Hàng được đưa đi sai vùng không tự phát sinh quyền lấy thêm ở vùng đó. Hệ thống phải hiển thị tuyến đúng hoặc đưa vào ngoại lệ, tránh việc nhân viên chọn đại một tác vụ để tiếp tục.

### 4.4. Cân bằng giữa vùng và năng lực phía sau

Vùng B thường hoàn tất chậm hơn A có thể khiến khay dồn ở điểm trung gian. Cách xử lý có thể là đổi quy mô nhóm, giới hạn công việc đang mở, bổ sung nhân sự đủ kỹ năng, thay tuyến hoặc phát hành đợt nhỏ hơn. Đừng dùng thao tác đánh dấu giả “hoàn tất” để giải phóng hàng đợi.

Chỉ tiêu cần nhìn cùng nhau: thời gian xử lý của từng vùng, thời gian chờ bàn giao, số vật chứa đang chờ, số đơn phải chờ vùng cuối và mức chiếm dụng bàn gom. Tối ưu riêng tốc độ A không có ý nghĩa nếu B và đóng gói luôn quá tải.

## 5. Lấy theo nhóm đơn: gom đường đi, không gom mất danh tính đơn

### 5.1. Lấy gom rồi tách và lấy tách ngay

**Lấy gom rồi phân loại:** cộng nhu cầu tương thích của nhiều đơn, lấy tổng lượng vào vật chứa nhóm; sau đó phân loại từng phần về đơn tại trạm. Cách này cần đối chiếu đầu vào, đầu ra và lượng tồn lại trong nhóm.

**Lấy theo cụm có ô đích, thường gọi cluster picking:** một chuyến phục vụ nhiều đơn nhưng có các ô/khay đích được xác định. Khi đến vị trí SKU, hàng được chia vào đúng ô theo yêu cầu. Microsoft mô tả cluster picking là gom công việc lấy để lấy hàng tại một vị trí cho nhiều công việc cùng lúc; tài liệu cũng nhấn mạnh xác nhận sản phẩm khi đưa vào cụm. [Microsoft Learn, Set up cluster picking](https://learn.microsoft.com/en-us/dynamics365/supply-chain/warehousing/set-up-cluster-picking)

Bài học dùng cách phân biệt hành vi trên để tránh tranh luận thuật ngữ. Khi làm với kho cụ thể, hãy xác nhận “batch” có nghĩa là lấy gom vào thùng chung hay lấy vào các ô riêng. Hai luồng tạo điểm kiểm soát khác nhau.

### 5.2. Điều kiện hình thành nhóm

Quy tắc mẫu để ghép đơn:

- Cùng kho thực hiện và nguồn hàng có thể đáp ứng theo phân bổ đã duyệt.
- Thời hạn bàn giao tương thích; không bắt đơn gấp chờ nhóm thường nếu điều đó làm lỡ cam kết.
- Sức chứa xe, số ô, tải trọng và khu phân loại đủ cho nhóm.
- Hàng có thể đi chung theo quy định xử lý, không chỉ vì trùng vị trí.
- Có cách tách chính xác về từng đơn, chủ hàng, lô/serial nếu yêu cầu.
- Có phương án cho đơn thiếu hàng, hủy hoặc khay đầy mà không làm mất dấu phần còn lại.

Trong kho nhiều chủ hàng, cùng SKU hiển thị không mặc nhiên cho phép cộng chung. Khóa đối chiếu có thể cần cả chủ hàng, SKU nội bộ, biến thể, tình trạng tồn, lô và đơn vị tính. Chỉ được gộp ở mức mà quy tắc tồn kho cho phép; không chuyển quyền sử dụng hàng giữa chủ chỉ để đủ nhóm.

### 5.3. Những ràng buộc không thay đổi khi gom

Gom đơn chỉ thay cách thực hiện, không thay tổng nghĩa vụ giao hàng. Cần giữ được bảng phân rã từ lượng gom về từng dòng đơn:

```text
Nhu cầu nhóm đối với một khóa hàng hợp lệ
= tổng lượng phân bổ cho các dòng đơn thuộc nhóm theo cùng khóa hàng

Lượng lấy ròng của nhóm
= lượng xác nhận lấy được chấp nhận - lượng đảo lấy đã được chấp nhận

Lượng lấy ròng của nhóm
= lượng đã tách ròng vào các đơn
+ lượng còn tại vật chứa nhóm
+ lượng chuyển sang ngoại lệ có ghi nhận
```

Các vế phải cùng đơn vị tính, cùng phạm vi khóa hàng và cùng mốc đối chiếu. Hàng đã tách vào ô đơn không được cộng thêm lần nữa vào lượng lấy, vì đó là bước chuyển vị trí nội bộ của cùng hàng. Hàng ở khu ngoại lệ chưa phải hàng đủ điều kiện đóng gói.

Với cluster, cần giữ liên kết **nhóm → vị trí trên xe → khay → dòng đơn**. Nếu một đơn có hai khay vì đầy, mở quan hệ khay bổ sung; không âm thầm để chung vào ô của đơn bên cạnh. Nếu một ô được dùng lại, phải kết thúc lượt sử dụng cũ và xác nhận ô trống trước khi gán lượt mới.

## 6. Chọn tổ hợp theo mô hình kho

| Mô hình/đặc điểm | Tổ hợp nên xem xét | Phải xác minh trước khi áp dụng |
|---|---|---|
| Kho nhỏ, đơn không dày, đường đi ngắn | Theo đơn; tách luồng đơn bất thường | Thời gian đi có thực sự là nút thắt hay chủ yếu chờ kiểm tra/đóng gói? |
| Kho thương mại điện tử, nhiều đơn ít dòng, SKU trùng nhau | Nhóm/cluster; có thể chia vùng nếu mặt bằng lớn | Số ô, sức chứa, khả năng xác nhận đích, năng lực phân loại và xử lý thiếu |
| Kho nhiều vùng chuyên biệt | Theo vùng kết hợp theo đơn hoặc nhóm | Điểm bàn giao, năng lực vùng chậm, quy tắc gom đủ và điều kiện đi chung |
| Kho phân phối có đơn thùng/pallet và đơn lẻ | Luồng nguyên đơn vị xử lý và luồng hàng lẻ riêng; gom ở đích khi cần | Quy đổi đơn vị, tách kiện/thùng được phép, thiết bị và điểm gom phù hợp |
| Kho nhiều chủ hàng | Theo đơn hoặc nhóm có phân cách/kiểm soát chủ rõ ràng | Quyền dùng tồn, mã hàng trùng giữa chủ, chứng từ và trách nhiệm sai hàng |
| Kho có hàng được đưa đến trạm bởi thiết bị tự động | Tổ chức đơn/nhóm tại trạm; giới hạn số ô và hàng đang xử lý | Nhận đúng hàng từ thiết bị, xác nhận bỏ vào đúng ô, hàng tồn khi trạm dừng |
| Điểm trung chuyển chỉ nhận kiện đã đóng | Phân tuyến/chia chọn kiện theo luồng trung chuyển | Không áp dụng phép cộng lượng SKU để suy ra nội dung hay quyền mở kiện |

Đây là gợi ý kiểm tra, không phải bảng chọn tự động. Cùng kho thương mại điện tử, nhóm đơn nhiều dòng và nhiều hàng cồng kềnh có thể cần đi theo đơn; nhóm đơn một dòng phổ biến lại hợp với lấy gom. Trong kho có hàng được đưa đến người lấy, quãng đường của nhân viên giảm nhưng rủi ro bỏ nhầm ô, khay đầy và thiếu hàng vẫn tồn tại.

### 6.1. Cách chứng minh lựa chọn có lợi

So sánh trên nhóm đơn tương đương về số dòng, lượng hàng, vùng, khoảng cách và yêu cầu dịch vụ. Đo từ lúc phát hành đến khi **sẵn sàng bàn giao**, không chỉ từ lúc bắt đầu đến lúc kết thúc lấy. Bao gồm thời gian lập nhóm, lấy, chuyển vùng, chờ gom, tách đơn, sửa lỗi và đóng gói.

Ví dụ giả định: phương án A giảm thời gian lấy từ 8 xuống 5 phút mỗi đơn nhưng thêm 4 phút chờ và phân loại, còn đóng gói không đổi. Chưa có cơ sở nói toàn luồng nhanh hơn; phần lấy tiết kiệm 3 phút nhưng phần sau tăng 4 phút. Cần đo thêm tỷ lệ đúng hàng và mức đáp ứng hạn, không đổi lấy sai hàng để có chỉ số lấy đẹp.

Quy mô nhóm tối đa phải dựa trên ràng buộc đã kiểm chứng. “Càng nhiều đơn càng tốt” dễ khiến xe quá đầy, cần nhiều lượt tách, hoặc một đơn thiếu giữ cả nhóm. Không tự đặt một ngưỡng số đơn phổ quát cho mọi kho.

## 7. Sản phẩm mẫu: cùng nhu cầu, ba cách thực hiện

### 7.1. Dữ kiện

Kho giả định HN-F có hai vùng: A giữ sổ tay N; B giữ cốc M và đèn bàn L. Tất cả cùng một chủ hàng, hàng đạt điều kiện xuất; đơn vị tính là **cái**. Đèn và cốc được phép đi trên cùng xe nhưng phải dùng ngăn bảo vệ phù hợp. Không có thay thế SKU và không xét lô/serial trong ca này.

| Đơn | N tại A | M tại B | L tại B | Tổng nhu cầu |
|---|---:|---:|---:|---:|
| O101 | 3 | 2 | 0 | 5 |
| O102 | 2 | 0 | 1 | 3 |
| O103 | 0 | 1 | 2 | 3 |
| Tổng | 5 | 3 | 3 | 11 |

Chính sách ca: không được tự giao thiếu; đơn thiếu phải giữ chờ hoặc có phê duyệt giao một phần. Mỗi đơn chỉ được đóng gói khi đã đủ nhu cầu hoặc có kế hoạch xuất một phần hợp lệ. Nhu cầu ba đơn ban đầu đã được phân bổ, nhưng kiểm đếm thực tế tại vị trí M chỉ có 2 cái thay vì 3 cái. Việc thiếu tồn sẽ được xử lý riêng, không sửa lượng đơn cho khớp số có sẵn.

### 7.2. Nếu lấy theo đơn

Người lấy thực hiện O101, O102 rồi O103. O101 lấy 3 N + 2 M; O102 lấy 2 N + 1 L. Đến O103 chỉ lấy được 2 L và báo thiếu 1 M. Tại mốc này O101 đủ 5, O102 đủ 3, O103 mới có 2/3 cái. Tổng thực lấy là 10 cái.

Trình tự này giải thích vì sao O101 nhận 2 M trong tình huống; nó không tạo thành chính sách ưu tiên mặc định. Nếu doanh nghiệp muốn ưu tiên khác, phải quyết định trước hoặc tái phân bổ có kiểm soát, có kiểm đếm chuyển hàng và cập nhật tác vụ liên quan.

### 7.3. Nếu lấy theo vùng

Vùng A hoàn tất 5 N, tách 3 cho O101 và 2 cho O102. Vùng B phát hiện thiếu 1 M. Sau xác nhận của người có quyền theo chính sách ca, 2 M có sẵn được giữ cho O101; O103 thiếu 1 M, 3 L vẫn được chia đúng O102 một cái và O103 hai cái.

Nếu lấy riêng rồi gom, trạm gom nhận các phần hàng với kết quả:

| Đơn | Nhận từ A | Nhận từ B | Kết quả đối chiếu |
|---|---|---|---|
| O101 | 3 N | 2 M | Đủ 5 cái, được sang kiểm tra đóng gói |
| O102 | 2 N | 1 L | Đủ 3 cái, được sang kiểm tra đóng gói |
| O103 | Không có nhu cầu A | 2 L | Thiếu 1 M, giữ chờ; không ghi đủ |

O103 không phải chờ một khay từ A vì ngay từ đầu nó không có nhu cầu vùng A. Ngược lại, O101 chưa được coi là đủ khi chỉ nhận phần từ A. Danh sách phần phải đến được xác định từ kế hoạch tác vụ của đơn, không từ số vùng toàn kho.

### 7.4. Nếu lấy theo nhóm

Nhóm G01 yêu cầu tổng 5 N, 3 M, 3 L. Sau phát hiện thiếu, kết quả lấy ròng là 5 N, 2 M, 3 L. Nếu lấy gom vào thùng chung, chỉ nhìn tổng 10 cái không thể biết đơn nào đủ. Trạm tách phải có phân bổ đã được duyệt:

| Đích | N | M | L | Tổng đã tách | Nhu cầu còn mở |
|---|---:|---:|---:|---:|---|
| T101 của O101 | 3 | 2 | 0 | 5 | Không |
| T102 của O102 | 2 | 0 | 1 | 3 | Không |
| T103 của O103 | 0 | 0 | 2 | 2 | 1 M |
| Tổng | 5 | 2 | 3 | 10 | 1 M |

Đối chiếu đạt: 10 cái lấy ròng = 10 cái tách ròng; vật chứa nhóm không còn hàng; không có hàng ngoại lệ chưa phân loại. Chỉ hai đơn đầu đủ. Nếu cluster có ba ô đích, cùng bảng này được hoàn thành khi lấy tại vị trí thay vì chờ trạm tách; quyền giữ 2 M cho O101 vẫn phải rõ.

Một M được tìm thấy sau đó chỉ trở thành hàng lấy bổ sung khi đã được xác nhận đúng nguồn, tình trạng và quyền phân bổ. Tác vụ bổ sung nhận 1 M cho O103; T103 lên 3 cái, toàn bộ ca lên 11 cái. Không mở lại tác vụ tổng 3 M để quét thêm cả ba và cũng không dùng lần quét lại của 2 M cũ làm bằng chứng đủ hàng.

### 7.5. Ranh giới từ đủ hàng đến giao nhận

Giả định sau kiểm tra, mỗi đơn được đóng một kiện P101, P102, P103, mỗi kiện thuộc một vận đơn V101, V102, V103. Quan hệ một-một chỉ là dữ kiện của ca này. Biên bản đóng gói ghi rõ dòng hàng và lượng trong từng kiện; bảng kê xuất xác nhận các kiện thực bàn giao.

V102 giao lần 1 không thành công rồi giao lần 2 thành công. Điều đó tạo hai lần giao của cùng hồ sơ vận chuyển, không tạo thêm một lần lấy 3 sản phẩm tại HN-F. Nếu cần gửi hàng thay thế, phải có quyết định và nhu cầu xuất mới liên kết với sự cố, tránh lấy trùng vì đọc nhầm trạng thái giao lại.

Giả định số COD phải thu: V101 là 500.000 đồng, V102 là 300.000 đồng, V103 là 200.000 đồng. Tại mốc chốt, bằng chứng giao hàng cho thấy V101, V102 đã giao thành công và xác nhận thu đủ theo quy trình; V103 còn chờ giao. Tổng thu được xác nhận là 800.000 đồng. Bảng kê nộp chỉ có 790.000 đồng thì có chênh lệch 10.000 đồng cần đối soát theo phạm vi tiền này. Không tính cả 200.000 đồng chưa đến điều kiện thu thành tiền thiếu và không sửa số lượng lấy hàng để xóa lệch COD.

Ở đây nhật ký quét trong kho giải thích đường đi của hàng; bằng chứng giao hàng giải thích kết quả giao; bảng kê COD giải thích tiền phải nộp, đã nộp. Ba nguồn hỗ trợ nhau nhưng không thay thế nhau.

### 7.6. Phiếu quyết định và chốt kiểm soát của ca HN-F

Phiếu dưới đây là sản phẩm nghiệp vụ hoàn chỉnh để thảo luận giữa điều phối lấy, trạm gom, đóng gói và đối soát. Nó áp dụng cho phương án lấy nhóm G01 của ca, không thay ba bảng phân bổ đã nêu bằng một trạng thái chung.

| Mốc/điều kiện | Quyết định phải ghi | Bằng chứng và bên xác nhận | Đầu ra được phép |
|---|---|---|---|
| Phát hành G01 | Nhu cầu 5 N, 3 M, 3 L; giữ liên kết O101–O103 và khay đích | Điều phối duyệt phân bổ và tác vụ từng vùng | Cho lấy theo nguồn hợp lệ; chưa có kiện xuất |
| M thực tế chỉ có 2 | Giữ 2 M cho O101 theo phê duyệt của ca; ghi O103 thiếu 1 M | Người có quyền xác nhận phân bổ và lý do thiếu; người lấy ghi 5 N, 2 M, 3 L | Tổng lấy ròng 10; không xác nhận G01 đủ 11 |
| Tách/gom xong lần đầu | T101 = 3 N + 2 M; T102 = 2 N + 1 L; T103 = 2 L | Trạm gom xác nhận đúng từng dòng, tổng 10; thùng nhóm trống | O101, O102 được kiểm tra đóng gói; O103 giữ chờ |
| Tìm thấy 1 M hợp lệ | Phát hành tác vụ bổ sung riêng cho O103; không mở lại lượng đã lấy cũ | Nguồn tồn được xác nhận và sự kiện bổ sung được chấp nhận một lần | T103 = 1 M + 2 L; ca đạt 11 cái, cho kiểm tra đóng gói O103 |
| Đóng và xuất kiện | Xác nhận P101/P102/P103 với đúng nội dung, liên kết V101/V102/V103 | Người kiểm tra nội dung; bên giao/nhận ký nhận các kiện thực tế trên bảng kê | Chuyển theo dõi vận chuyển, không suy ra đã giao khách |
| V102 giao lại; chốt thu/nộp | Giữ một nhu cầu xuất O102; ghi hai lần giao của V102 và lệch nộp 10.000 đồng | Bằng chứng giao và thu của V101/V102: 800.000 đồng; bảng kê nộp: 790.000 đồng | Mở đối soát tiền; V103 chưa thu, không điều chỉnh lượng lấy |

Ba lựa chọn thiết kế cần bảo vệ khi nghiệm thu:

1. **Chốt theo dòng đơn thay vì tổng nhóm:** tổng 10 đúng vẫn có thể phân nhầm N giữa T101 và T102; chỉ đối chiếu từng đích mới cho phép đóng gói đúng đơn.
2. **Bổ sung thành tác vụ có liên kết riêng:** giữ được lý do thiếu, phần đã hoàn tất và lượng mới; gửi lại xác nhận cũ không thể biến 10 thành 11.
3. **Tách quyền quyết định và loại bằng chứng:** người lấy báo thiếu, người có quyền duyệt phân bổ, trạm gom xác nhận hàng; bộ phận giao/thu xác nhận tiền. Cách này tránh dùng một nút “xong” để che cả thiếu hàng lẫn lệch COD.

**Nhánh biên:** nếu 1 M tìm thấy không hợp lệ về nguồn hoặc tình trạng, O103 vẫn giữ chờ; không lấy bù chỉ vì thấy đủ số vật thể. Nếu được phép xuất một phần, phải lập kế hoạch xuất 2 L và giữ 1 M còn mở, đồng thời xác nhận lại cách chia kiện, vận đơn và khoản COD trước khi phát hành chứng từ.

## 8. Luồng trạng thái và bằng chứng cần giữ

### 8.1. Luồng minh họa

```mermaid
flowchart TD
    A["Đơn đủ điều kiện phát hành"] --> B["Phân bổ nguồn tồn và lập tác vụ"]
    B --> C["Chọn theo đơn hoặc nhóm và vùng"]
    C --> D["Xác nhận hàng và lượng lấy thực tế"]
    D --> E{"Có thiếu hoặc sai khác?"}
    E -->|Có| F["Giữ phần ảnh hưởng và xử lý ngoại lệ"]
    F --> G["Tác vụ bổ sung hoặc quyết định xuất một phần"]
    G --> H["Bàn giao và đối chiếu theo dòng đơn"]
    E -->|Không| H
    H --> I{"Đủ kế hoạch xuất được duyệt?"}
    I -->|Chưa| F
    I -->|Đủ| J["Kiểm tra và xác nhận nội dung kiện"]
    J --> K["Bàn giao kiện theo bảng kê xuất"]
    K --> L["Theo dõi vận đơn và từng lần giao"]
    L --> M["Đối chiếu bằng chứng giao và COD"]
```

Sơ đồ là luồng nghiệp vụ đề xuất, không buộc phần mềm phải có đúng từng nhãn trạng thái. Trong mọi cách cài đặt, cần tách lượng đã lấy, lượng đã gom theo đơn, lượng đóng trong kiện và lượng thực bàn giao vận chuyển.

### 8.2. Bảng điều kiện chuyển trạng thái mẫu

| Cấp đối tượng | Chuyển trạng thái | Điều kiện/bằng chứng | Trường hợp phải chặn |
|---|---|---|---|
| Tác vụ | Sẵn sàng → Đang thực hiện | Đúng người/phạm vi được giao; phiên bản tác vụ còn hiệu lực | Tác vụ đã hủy hoặc đang bị khóa giải quyết chênh lệch |
| Dòng lấy | Đang thực hiện → Đã lấy đủ | Lượng lấy ròng được chấp nhận đạt nhu cầu tác vụ hợp lệ | Đếm cả sự kiện gửi lại hoặc lấy sai nguồn |
| Dòng lấy | Đang thực hiện → Thiếu một phần | Có lượng thực lấy, lượng thiếu và mã lý do | Ghi “xong” để bỏ qua thiếu chưa xử lý |
| Phần hàng vùng | Chờ bàn giao → Đã nhận tại đích | Đúng khay, điểm đích và xác nhận nhận theo chính sách | Chỉ có sự kiện người giao đặt xuống |
| Đơn tại trạm gom | Đang gom → Đủ kế hoạch xuất | Mọi phần bắt buộc đã đối chiếu đúng dòng và lượng | Tổng lượng đúng nhưng nhầm SKU hoặc nhầm giữa hai đơn |
| Kiện | Đang đóng → Nội dung đã xác nhận | Nội dung đối chiếu đạt; mã kiện và liên kết đơn được lưu | Còn chênh lệch hoặc khay chưa tách hết |
| Kiện/vận chuyển | Chờ xuất → Đã bàn giao | Có kiện thực tế trong bảng kê và bên nhận xác nhận theo quy trình | Có nhãn vận đơn nhưng chưa có hàng bàn giao |

Nếu tác vụ có thể được kết thúc với thiếu hàng, phải đặt tên rõ là “kết thúc có thiếu” hoặc lưu kết quả thiếu riêng. Không để hệ thống suy ra mọi đơn đã đủ chỉ vì không còn tác vụ đang mở.

### 8.3. Dữ liệu nhật ký quét phục vụ điều tra

Một bản ghi có ý nghĩa nghiệp vụ nên cho phép truy ra:

- Mã sự kiện nguồn, nguồn gửi, thiết bị/người thực hiện và loại hành động.
- Mã tác vụ và phiên bản/hiệu lực công việc mà nhân viên đang thao tác.
- Đơn, dòng đơn, nhóm và vùng liên quan, tùy hành động.
- Vị trí nguồn, vị trí đích, khay/ô đích và lượt sử dụng khay.
- SKU, biến thể, chủ hàng, lô/serial nếu có; lượng và đơn vị tính.
- Thời điểm xảy ra theo thiết bị và thời điểm hệ thống tiếp nhận.
- Kết quả chấp nhận/từ chối/chờ đối chiếu, lý do và liên kết tới sự kiện đảo hoặc sửa.

Không phải mỗi lần quét đều là một sản phẩm. Có chế độ quét xác nhận SKU rồi nhập lượng 5; có chế độ quét từng đơn vị; có mã thùng đại diện nhiều cái. Chính sách phải xác định cách diễn giải và quy đổi. Mã SKU giống nhau cũng không phân biệt được hai vật thể thật nếu hàng không có mã định danh riêng.

## 9. Xử lý ngoại lệ mà không làm sai số lượng

### 9.1. Quét trùng và gửi lại

Cần phân biệt hai tình huống:

- **Cùng sự kiện bị gửi lại:** thiết bị gửi lại một xác nhận vì chưa nhận phản hồi. Hệ thống nhận diện nguồn và mã sự kiện để không cộng lượng lần nữa, đồng thời trả lại kết quả xử lý trước đó nếu phù hợp.
- **Hai sự kiện khác nhau nhưng nghi cùng một thao tác:** nhân viên bấm lại và sinh mã mới. Không thể kết luận hợp lệ chỉ vì mã sự kiện khác. Phải kiểm tra lượng còn phải lấy, khay và hàng thực tế; xử lý nghi trùng hoặc vượt lượng theo quy tắc.

Ngược lại, hai lần quét cùng mã SKU có thể đúng nếu nhân viên đang lấy hai cái thật trong chế độ quét từng cái. Chặn tất cả mã hàng lặp sẽ làm mất lượng hợp lệ. Quy tắc chống trùng phải dựa vào ý nghĩa thao tác và số lượng còn mở, không chỉ dựa vào chuỗi mã vạch.

### 9.2. Cập nhật sai thứ tự và mất kết nối

Ví dụ thiết bị tại vùng A ghi nhận lấy hàng khi ngoại tuyến. Trong lúc đó quản lý hủy và tái phân công phần chưa xác nhận. Sự kiện cũ đến máy chủ sau xác nhận của người mới. Không được cộng cả hai hoặc tự cho sự kiện đến sau cùng thắng.

Quy tắc mẫu:

1. Giữ dấu thời điểm thao tác và thời điểm tiếp nhận; không đồng nhất hai mốc.
2. Đối chiếu phiên bản tác vụ, quyền thao tác và trạng thái thực tế trước khi chấp nhận lượng.
3. Sự kiện thuộc công việc đã thay đổi được giữ làm bằng chứng và chuyển đối chiếu nếu có xung đột; không xóa chỉ vì đến muộn.
4. Khoanh vùng khay/hàng liên quan và kiểm đếm; xác định một kết quả nghiệp vụ hợp lệ cùng bút toán/sự kiện điều chỉnh cần thiết.
5. Chỉ cho hàng tiếp tục sau khi xác nhận không còn khả năng lấy hoặc xuất trùng.

Nếu kho cho phép lấy ngoại tuyến, phải nêu trước tác vụ nào được làm, cách giữ quyền sử dụng tồn và cách tránh giao cùng việc cho người khác. Nếu chưa có cơ chế đủ tin cậy, chính sách có thể yêu cầu dừng tác vụ bị ảnh hưởng và đưa khay về vị trí chờ. Đây là quyết định vận hành cần thống nhất, không phải mặc định “mất mạng thì cứ làm rồi đồng bộ”.

Với bàn giao, sự kiện nhận có thể tới hệ thống trước sự kiện giao do đường truyền. Ghi nhận bằng chứng đến sớm nhưng treo việc suy diễn hoàn tất cho đến khi đối chiếu được chuỗi phù hợp, hoặc giải quyết ngoại lệ có thẩm quyền. Không làm trạng thái lùi từ đã nhận về đang lấy chỉ vì sự kiện cũ tới muộn.

### 9.3. Thiếu hàng, sai hàng và hoàn thành một phần

Thiếu tại vị trí cần tách bốn quyết định: có chuyển sang vị trí khác hay không; có bổ sung hàng hay không; có tái phân bổ giữa đơn hay không; có cho xuất một phần hay không. Người lấy không tự quyết cả bốn chỉ bằng nút “thiếu”.

- Hàng đúng nhưng ở vị trí khác chỉ được lấy khi nguồn mới hợp lệ và tác vụ được cập nhật theo quyền.
- Hàng tương tự khác màu/kích cỡ không phải thay thế tự động.
- Chuyển hàng đã lấy từ O101 sang O103 phải có hành động chuyển/đảo và xác nhận đích mới; không sửa bảng phân bổ mà bỏ qua vật thể trong khay.
- Cho O103 xuất 2 L trước và 1 M sau cần quyết định xuất một phần, lượng còn mở và kế hoạch kiện/vận đơn/COD tương ứng. Không thể chỉ đánh dấu “đã đủ 2/2” bằng cách đổi nhu cầu gốc từ 3 xuống 2.
- Hàng lấy thừa phải được ghi nhận và xử lý trả về nguồn hợp lệ hoặc ngoại lệ. Không cho vào kiện để khỏi phải điều chỉnh.

Khi hủy một đơn trong nhóm, chỉ giải phóng phần chưa lấy theo quy định. Phần đã lấy cần xác định đang ở đâu, tách khỏi luồng xuất và kiểm đếm trước khi trả về tồn có thể phân bổ. Hủy dòng trên màn hình không làm hàng trong thùng chung tự quay lại kệ.

## 10. Quy tắc và tiêu chí nghiệm thu có thể kiểm chứng

Các mã dưới đây là bộ quy tắc mẫu của bài, không phải quy định chung cho mọi doanh nghiệp.

| Mã | Quy tắc nghiệp vụ | Bằng chứng cần kiểm tra |
|---|---|---|
| PK-01 | Chỉ lấy từ nguồn tồn hợp lệ cho đúng chủ, hàng, tình trạng và đơn vị | Phân bổ hiệu lực, xác nhận vị trí/hàng và kết quả tác vụ |
| PK-02 | Lượng lấy ròng được chấp nhận không vượt nhu cầu tác vụ còn hiệu lực nếu chưa có thay đổi được duyệt | Nhật ký lấy, đảo lấy và phiên bản nhu cầu |
| PK-03 | Mỗi lượng lấy phải truy ra dòng đơn hoặc nhóm có bảng phân rã về dòng đơn | Quan hệ tác vụ, nhóm, khay và bảng phân bổ |
| PK-04 | Bàn giao và tiếp nhận là các bằng chứng phân biệt, kể cả khi được ghi trong cùng giao dịch | Người/điểm giao nhận, vật chứa, nội dung và sai khác |
| PK-05 | Một vùng xong không đồng nghĩa đơn đủ; một nhóm xong không đồng nghĩa mọi đơn đủ | Kế hoạch phần phải đến và đối chiếu từng dòng |
| PK-06 | Sự kiện gửi lại không tạo thêm lượng; sự kiện xung đột không tự ghi đè kết quả | Khóa sự kiện, lịch sử xử lý và kết quả đối chiếu |
| PK-07 | Đơn thiếu chỉ chuyển đóng gói theo kế hoạch xuất một phần đã được phép | Quyết định phê duyệt, lượng xuất và lượng còn mở |
| PK-08 | Kiện xuất gắn với nội dung xác nhận; lần giao lại không tự sinh nhu cầu lấy mới | Bảng đóng gói, bảng kê xuất, vận đơn và mã lần giao |
| PK-09 | Sai lệch COD xử lý trên bằng chứng giao/thu/nộp, không sửa ngược số lượng lấy để cân tiền | Bằng chứng giao, khoản thu, bảng kê và khoản nộp liên quan |

### Ca nghiệm thu 1: đúng tổng, sai phân bổ

**Cho trước:** G01 đã lấy 5 N, 2 M, 3 L theo mục 7; O101 cần 3 N và O102 cần 2 N. Nhân viên phân vào T101 hai N, T102 ba N.

**Khi:** trạm xác nhận nhóm đã tách hết 10 cái.

**Kỳ vọng:** không cho cả hai đơn vượt sang đủ hàng. O101 thiếu 1 N; O102 thừa 1 N. Hệ thống/kiểm soát vận hành chỉ cho hoàn tất sau hành động chuyển được xác nhận hoặc phương án xử lý được duyệt. Nhật ký còn dấu phân nhầm và sửa; tổng đúng của nhóm không che lỗi từng đơn.

### Ca nghiệm thu 2: gửi lại xác nhận lấy

**Cho trước:** sự kiện E11 xác nhận 2 N vào T102 đã được chấp nhận, tác vụ đã đạt lượng 2.

**Khi:** cùng nguồn gửi lại E11 ba lần do chưa nhận phản hồi.

**Kỳ vọng:** lượng lấy ròng vẫn là 2 N; có thể truy được các lần nhận và kết quả xử lý; không tạo thêm tồn trong khay hay tăng lượng đã lấy. Nếu sau đó xuất hiện E12 khai lấy thêm 2 N cho cùng tác vụ đã đủ, không chấp nhận cộng tiếp chỉ vì E12 có mã khác.

### Ca nghiệm thu 3: vùng hoàn tất không đồng nghĩa đơn đủ

**Cho trước:** O101 đã nhận 3 N từ vùng A; phần B gồm 2 M chưa tới.

**Khi:** vùng A xác nhận hoàn tất công việc.

**Kỳ vọng:** phần A hoàn tất, O101 vẫn chờ B; không tạo xác nhận kiện đủ nội dung. Đến khi nhận đúng 2 M và đối chiếu đạt, đơn mới đủ kế hoạch xuất.

### Ca nghiệm thu 4: xung đột ngoại tuyến

**Cho trước:** thiết bị D1 giữ tác vụ phiên bản v1 và có xác nhận ngoại tuyến; người giám sát đã đổi tác vụ sang v2 và người D2 bắt đầu xử lý theo v2.

**Khi:** xác nhận v1 đến sau.

**Kỳ vọng:** bảo toàn sự kiện v1 nhưng không cộng lượng mù quáng. Tác vụ/khay bị ảnh hưởng được đối chiếu để xác định hàng thực tế, quyền xử lý và lượng hợp lệ. Không cho xuất trùng; kết quả giải quyết có người chịu trách nhiệm và liên kết điều chỉnh. Các phần không bị xung đột được tiếp tục nếu quy tắc cách ly cho phép.

### Ca nghiệm thu 5: đơn chưa được phép giao thiếu

**Cho trước:** O103 mới có 2 L, thiếu 1 M; không có quyết định xuất một phần.

**Khi:** nhân viên đóng gói yêu cầu hoàn tất đơn với 2 L.

**Kỳ vọng:** chặn hoàn tất theo toàn bộ nhu cầu, giữ lượng thiếu 1 M rõ ràng. Nếu sau đó có phê duyệt xuất một phần, chỉ hoàn tất kế hoạch xuất tương ứng; nhu cầu còn lại không bị xóa và chứng từ vận chuyển/thu hộ được lập theo phương án được duyệt.

### Ca nghiệm thu 6: giao lại và lệch COD

**Cho trước:** V102 có một kiện đã rời kho; lần giao 1 thất bại, lần 2 thành công. Tổng khoản thu được xác nhận của V101 và V102 là 800.000 đồng; tiền nộp tương ứng 790.000 đồng.

**Khi:** cập nhật lần giao 2 và chạy đối soát.

**Kỳ vọng:** không tạo thêm tác vụ lấy của O102. Ghi kết quả giao cho đúng lần giao; mở chênh lệch tiền 10.000 đồng theo phạm vi đã nêu; không đổi kết quả lấy hoặc tự đánh dấu V103 đã thu tiền.

## 11. Đo hiệu quả

### 11.1. Một bộ chỉ số đủ tránh tối ưu lệch

| Chỉ số | Cách hiểu cần thống nhất | Lỗi đọc số thường gặp |
|---|---|---|
| Thời gian phát hành → sẵn sàng bàn giao | Gồm lấy, chờ, gom, sửa lỗi và đóng gói theo mốc kho chọn | Chỉ báo thời gian cầm máy quét |
| Năng suất dòng lấy | Dòng hợp lệ hoàn tất trên giờ công theo phạm vi đã định | Cộng cả quét trùng hoặc tách một dòng thành nhiều dòng để tăng số |
| Tỷ lệ đơn đúng ngay lần đầu | Đơn đạt kiểm tra mà không sửa chia cho đơn đã kiểm tra, theo cùng kỳ/phạm vi | Đo trên nhóm thay vì đơn, che nhầm giữa các đơn |
| Thời gian chờ gom | Từ phần đầu tiên tới khi đủ phần cần thiết theo kế hoạch xuất | Chỉ đo thời gian thao tác tại trạm |
| Thiếu hàng tại vị trí | Lần/lượng thiếu so với yêu cầu hợp lệ, tách nguyên nhân | Gộp thiếu thực tế với hàng bị chặn chất lượng |
| Hàng chờ giữa vùng | Số vật chứa và tuổi chờ tại điểm trung gian | Chỉ đếm tác vụ đang cầm trên thiết bị |
| Tỷ lệ đúng hạn bàn giao | Đơn/kiện đạt hạn theo cam kết và cách tính đã thống nhất | Dùng mốc in nhãn thay cho bàn giao thực tế |

Quãng đường đi là chỉ số hỗ trợ, không thay thế đầu ra đúng và đúng hạn. COD cũng không phải chỉ số năng suất lấy hàng, nhưng liên kết truy vết phải đủ để phân định sai khác phát sinh ở khâu hàng hay khâu thu/nộp.

## Lỗi thường gặp và cách sửa

| Cách làm sai/biểu hiện | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Gọi wave, batch và zone là ba lựa chọn loại trừ nhau | Nhầm nhịp phát hành, cách gom nhu cầu và phân công không gian; tài liệu không mô tả được luồng phối hợp | Ghi riêng ba trục; ví dụ W01 có 10 nhóm, mỗi nhóm 6 đơn, lấy qua A/B rồi gom theo đơn |
| Tăng nhóm từ 6 lên 10 vì quãng đường/đơn giảm | Xe chỉ có 6 ô, hàng tràn ô hoặc phải chờ tách; lợi ích lấy hàng chuyển thành lỗi và ùn tắc | Giữ giới hạn 6 theo dữ kiện ca, kiểm tra thể tích và đo tới sẵn sàng bàn giao trước khi đổi quy mô |
| Cho mọi đơn đủ khi nhóm đã tách hết tổng lượng | Đúng tổng nhưng sai phân bổ giữa các đơn, như T101 thiếu 1 N còn T102 thừa 1 N | Đối chiếu SKU và lượng theo từng dòng/khay; chuyển sửa có bằng chứng trước khi chốt đủ |
| Coi quét đặt xuống là vùng sau đã nhận | Không rõ ai giữ trách nhiệm trong thời gian khay chờ, dễ mất khay và tranh chấp | Lưu điểm chờ và người chịu trách nhiệm; yêu cầu xác nhận nhận đúng khay hoặc áp dụng ngoại lệ có thẩm quyền |
| Cộng mọi sự kiện có mã mới, hoặc chặn mọi mã SKU lặp | Mã sự kiện mới có thể là thao tác bấm lại; mã SKU lặp có thể là hai vật thể hợp lệ | Phân biệt gửi lại cùng sự kiện với thao tác mới; kiểm tra chế độ quét, lượng còn mở và khay thực tế |
| Để xác nhận ngoại tuyến tới muộn ghi đè phiên bản mới | Có thể lấy/xuất trùng hoặc làm trạng thái quay lùi | Giữ cả thời điểm xảy ra và tiếp nhận; đối chiếu phiên bản, cách ly phần xung đột và chốt lượng hợp lệ bằng kiểm đếm |
| Sửa nhu cầu gốc cho bằng lượng đang có để “giao một phần” | Mất nghĩa vụ còn lại và khó xác định kiện/vận đơn cần xuất sau | Giữ nhu cầu gốc; lập kế hoạch xuất được duyệt, lượng đã xuất và lượng còn mở theo dòng |
| Tạo lại tác vụ lấy khi giao lại, hoặc bù lệch COD bằng lượng hàng | Lẫn lần giao với nhu cầu xuất mới; gây lấy trùng hoặc xóa dấu vết tiền thiếu | Liên kết lần giao vào vận đơn cũ; chỉ xuất thay thế theo quyết định mới và đối soát thu/nộp bằng chứng từ tiền |

## Bài thực hành

Các bài dưới đây độc lập với nhau và với ca HN-F, trừ các khái niệm/quy tắc đã học. Không cộng dồn hàng hoặc sự kiện giữa các bài.

### Bài 1: chọn tổ hợp mà không bỏ quên trạm tách

**Dữ kiện:** kho K có 90 đơn ít dòng trong một đợt, nhiều đơn trùng SKU ở hai vùng. Xe có 6 ô tách biệt, mỗi ô chỉ đủ một đơn thuộc nhóm này. Bàn tách hàng gom hiện đã đầy; bàn kiểm tra vẫn còn năng lực. Có 4 đơn gấp có thể lỡ hạn nếu chờ ghép theo lượt thường. Không có dữ liệu nào chứng minh có thể tăng sức chứa xe.

**Yêu cầu:** đề xuất tổ hợp ban đầu cho đơn thường và đơn gấp; nêu ba ràng buộc phải kiểm chứng khi thí điểm. Không cần tính năng suất từ dữ liệu còn thiếu.

### Bài 2: đối chiếu lượng gom

**Dữ kiện độc lập:** nhóm G02 có O201 cần 4 Q, O202 cần 3 Q. Đã lấy được chấp nhận 7 Q. Sau đó 1 Q lỗi được chuyển có chứng từ từ thùng nhóm sang khu ngoại lệ; chưa có tác vụ bổ sung. Trạm đã tách 4 Q cho O201, 2 Q cho O202; thùng nhóm trống. Chính sách không cho xuất thiếu nếu chưa duyệt.

**Yêu cầu:** đối chiếu lượng; xác định đơn đủ và phần còn mở; nêu sự kiện nào không được tự phát sinh.

### Bài 3: đọc nhật ký trước khi kết luận

**Dữ kiện độc lập:** tác vụ K03 yêu cầu 2 R vào khay T03. Nhật ký máy chủ hiển thị: nhận E31 xác nhận lấy 2 R; nhận lại E31; nhận E32 đặt T03 ở điểm chờ D; nhận E34 của trạm đóng gói yêu cầu xác nhận đủ kiện. Chưa có sự kiện tiếp nhận T03 tại trạm. Nhân viên báo khay đã được chuyển đi; không có chứng cứ kiểm tra nội dung kiện trong dữ liệu đã cho.

**Yêu cầu:** kết luận được gì, chưa kết luận được gì, và cần kiểm tra bằng chứng nào?

### Bài 4: thiết kế một kế hoạch nhóm qua hai vùng có xung đột

**Dữ kiện độc lập:** kho C có vùng A giữ U, vùng B giữ V; người lấy chỉ làm tại vùng mình được phân công. Cùng một chủ hàng, hàng cùng điều kiện xuất và đơn vị tính là cái. Nhóm C01 có O401 cần 2 U + 1 V, O402 cần 1 U + 2 V. Xe có 2 ô, mỗi ô đủ chứa một đơn của ca; trạm tách hàng gom đang kín nhưng điểm gom khay theo đơn còn chỗ. Chọn luồng lấy riêng theo vùng rồi gom, hoặc cluster qua vùng nếu bảo đảm bàn giao khay.

Sau lấy và kiểm đếm, lượng được chấp nhận là 3 U + 2 V. Người có quyền đã duyệt giữ 1 V cho mỗi đơn và cho O402 xuất một phần 1 U + 1 V, giữ 1 V còn mở; O401 phải xuất đủ. T401 nhận 2 U + 1 V, T402 nhận 1 U + 1 V và đã được trạm gom tiếp nhận. Chưa kiểm tra nội dung kiện, chưa có mã kiện/vận đơn và chưa bàn giao vận chuyển. Quy tắc ca yêu cầu quyết định riêng về kiện/vận đơn và COD trước khi xuất một phần.

Sự kiện X41 thuộc tác vụ V phiên bản v2 đã xác nhận 1 V vào T402 và được chấp nhận. Sau đó X40 từ thiết bị ngoại tuyến tới, khai lấy 2 V vào T402 theo v1 đã bị thay thế. Không có bằng chứng đủ để xác định hàng của X40 có tách biệt với hàng đã kiểm đếm hay không; chưa được chấp nhận lượng X40.

**Yêu cầu:**

1. Chọn một tổ hợp ban đầu, nêu điểm tách theo đơn và ba điều kiện bàn giao/nguồn lực phải bảo đảm.
2. Lập bảng cho từng đơn gồm nhu cầu gốc, lượng đã nhận hợp lệ, kế hoạch xuất được duyệt, lượng còn mở và quyền chuyển bước hiện tại. Đối chiếu tổng lượng.
3. Lập bảng xử lý X41/X40 và viết bốn tiêu chí nghiệm thu: phân bổ, ngoại tuyến, xuất một phần và bàn giao vận chuyển. Không tự thêm hàng từ X40 hoặc bịa khoản COD.

<details>
<summary>Đáp án gợi ý Bài 1–4</summary>

### Đáp án Bài 1

Có thể thí điểm **cluster tối đa 6 đơn/xe** theo giới hạn ô của ca, kết hợp vùng nếu chứng minh bàn giao được kiểm soát. Tránh chọn lấy gom vào thùng chung khi bàn tách đang đầy nếu chưa có phương án giải tỏa. Đơn gấp đi luồng ưu tiên phù hợp, có thể theo đơn; không buộc chúng chờ đủ 6. Số 6 là giới hạn theo dữ kiện, không phải mức nhóm tối ưu đã chứng minh.

Ba nhóm điều kiện cần kiểm chứng: (1) thể tích/tải trọng từng đơn không vượt ô/xe; (2) xác nhận đúng hàng vào đúng ô và giữ liên kết khi chuyển vùng; (3) năng lực điểm chờ, bàn giao và đóng gói đáp ứng thời hạn. Đo thời gian toàn luồng và tỷ lệ đúng hạn, không suy ra năng suất từ 90 đơn khi chưa có thời gian thao tác.

### Đáp án Bài 2

Đối chiếu tại mốc đề bài: **7 Q lấy ròng = 6 Q đã tách + 0 Q còn thùng + 1 Q ngoại lệ**.

| Đơn/phạm vi | Lượng đủ điều kiện tại đích | Kết luận |
|---|---:|---|
| O201 | 4 Q/4 Q | Đủ, được chuyển kiểm tra theo quy trình |
| O202 | 2 Q/3 Q | Thiếu 1 Q, chưa được xuất thiếu |
| Khu ngoại lệ | 1 Q lỗi | Không tính vào lượng đáp ứng của O202 |

Cần quyết định bổ sung hoặc phương án được phép; không tự sinh xác nhận O202 đủ và không tự xóa lượng lỗi khỏi lịch sử. Nếu sau đó đảo lấy/trả hàng, phải đổi công thức đối chiếu theo mốc và trạng thái mới, tránh vừa trừ khỏi lượng lấy ròng vừa tiếp tục tính cùng hàng ở ngoại lệ của phạm vi đó.

### Đáp án Bài 3

E31 gửi lại không nâng lượng lấy thành 4. Có chứng cứ lấy 2 R được chấp nhận và đặt khay tại D; chưa đủ để xác nhận người nhận đã nhận đúng khay hoặc kiện đã được kiểm tra đủ. E34 là yêu cầu thực hiện, chưa phải bằng chứng hoàn tất.

Cần xác minh khay thực tế, người/điểm nhận, nhật ký thiết bị bị chậm nếu có, lượt sử dụng T03 và kết quả kiểm tra đóng gói. Nếu chính sách yêu cầu bước nhận, phải giải quyết thiếu bằng chứng hoặc ngoại lệ được phép trước khi chuyển tiếp; không tạo sự kiện nhận giả để làm chuỗi đẹp. Giữ trách nhiệm theo dõi khay tại D theo chính sách, không tự kết luận khay đã mất chỉ từ khoảng trống nhật ký.

### Đáp án Bài 4

**1. Tổ hợp:** chọn lấy riêng theo vùng, mỗi vùng tách đúng phần của O401/O402 vào khay định danh rồi gom theo đơn. Cách này không đẩy hàng trộn vào trạm tách đang kín. Phương án cluster qua vùng cũng hợp lệ nếu ghi rõ tuyến và xác nhận khay tiếp nhận. Ba điều kiện: đủ khay/chỗ chờ và ngăn sai đơn; có xác nhận người/điểm nhận từng phần cùng lượng; chỉ phát hành theo năng lực vùng B và điểm gom, không để A tiếp tục đẩy hàng quá sức chứa.

**2. Bảng quyết định tại mốc hiện tại:**

| Đơn | Nhu cầu gốc | Đã nhận hợp lệ | Kế hoạch xuất được duyệt | Còn mở ngoài kế hoạch xuất này | Quyền chuyển bước hiện tại |
|---|---|---|---|---|---|
| O401 | 2 U + 1 V | 2 U + 1 V | Xuất đủ 2 U + 1 V | 0 | Chỉ được kiểm tra đóng gói nếu xác nhận độc lập với phần V bị cách ly; chưa được ghi đã xuất |
| O402 | 1 U + 2 V | 1 U + 1 V | Xuất một phần 1 U + 1 V | 1 V | Đủ lượng theo sổ nhưng tạm giữ T402/phần V bị ảnh hưởng để đối chiếu X40; giữ nghĩa vụ 1 V, xác nhận phương án kiện/vận đơn và COD trước xuất |
| Tổng | 3 U + 3 V = 6 cái | 3 U + 2 V = 5 cái | 3 U + 2 V = 5 cái | 1 V | Chưa có kiện/vận đơn hay bàn giao vận chuyển được xác nhận |

Đối chiếu: 5 cái lấy được chấp nhận = 5 cái tại hai khay đã nhận; hàng X40 chưa chấp nhận không được cộng. Còn mở là phần nhu cầu chưa nằm trong kế hoạch xuất này, không có nghĩa phần đã đóng kế hoạch đã rời kho.

**3. Xử lý sự kiện và nghiệm thu:**

| Sự kiện | Kết quả nghiệp vụ | Hành động/bằng chứng tiếp theo |
|---|---|---|
| X41, v2, 1 V vào T402 | Giữ kết quả đã chấp nhận một lần | Truy được tác vụ v2, người lấy và đích T402 |
| X40, v1, khai 2 V | Giữ chờ đối chiếu, không cộng và không ghi đè X41 | Khoanh vùng T402/phần V ảnh hưởng, kiểm đếm và đối chiếu phiên bản; người có quyền chốt lượng hợp lệ và sự kiện điều chỉnh |

- **AC1 — Phân bổ:** Cho trước 3 U và 2 V đã nhận hợp lệ, khi chốt nhóm, kỳ vọng O401 đạt 2 U + 1 V và O402 đạt 1 U + 1 V; tổng đúng nhưng đổi V sang sai đích phải bị chặn theo phân bổ được duyệt.
- **AC2 — Ngoại tuyến:** Cho trước X41 đã nhận và X40 tới muộn thuộc v1 bị thay thế, khi xử lý X40, kỳ vọng không tăng lượng V trong T402 từ 1 lên 3 hoặc làm trạng thái lùi; giữ bằng chứng và chặn phần ảnh hưởng cho tới khi đối chiếu. Phần độc lập chỉ tiếp tục nếu có quy tắc cách ly phù hợp.
- **AC3 — Xuất một phần:** Cho trước O402 được duyệt xuất 1 U + 1 V, khi lập phương án xuất, kỳ vọng còn 1 V trên nhu cầu gốc, có quyết định kiện/vận đơn và COD; nếu thiếu quyết định này hoặc xung đột chưa giải quyết thì chưa được bàn giao, không đổi nhu cầu thành 2 cái.
- **AC4 — Bàn giao:** Cho trước hàng mới được gom vào khay, khi yêu cầu xác nhận đã xuất, kỳ vọng bị chặn vì chưa có kiểm tra nội dung kiện và bằng chứng giao/nhận thực tế. Chỉ đổi sang đã bàn giao sau khi có đúng các kiện thực tế trong bảng kê được bên nhận xác nhận theo quy trình.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao lấy theo nhóm và lấy theo vùng có thể xuất hiện trong cùng một luồng, còn wave không đồng nghĩa với nhóm?
2. Khay có nhãn đơn và kiện gửi khách khác nhau ở bằng chứng nào, ngay cả khi doanh nghiệp giữ nguyên mã vật chứa?
3. Tại sao chỉ tiêu thời gian lấy giảm chưa đủ chứng minh tổ hợp mới có lợi cho kho?
4. Một vùng không có nhu cầu của một đơn có phải gửi xác nhận khay rỗng để đơn đó được gom đủ không? Căn cứ nào quyết định phần phải đến?
5. Vì sao mã sự kiện khác nhau chưa chứng minh hai lượng lấy là hợp lệ, trong khi hai lần quét cùng SKU có thể đều hợp lệ?
6. Bằng chứng giao thành công và bảng kê nộp tiền hỗ trợ kiểm tra kho ở đâu, và vì sao không được dùng để tự sửa lượng lấy?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. **Nhóm** tổ chức nhu cầu nhiều đơn trên một lượt công việc; **vùng** tổ chức phạm vi người/vị trí thực hiện; **wave** tổ chức nhịp phát hành theo năng lực và hạn. Một wave chứa nhiều nhóm và mỗi nhóm có thể qua nhiều vùng, nên chúng là các trục kết hợp chứ không phải từ thay thế nhau.
2. Khay phục vụ vận hành nội bộ và có quan hệ lượt sử dụng/đích đơn; kiện cần nội dung được kiểm tra xác nhận cho vận chuyển cùng liên kết chứng từ. Giữ nguyên mã không tự chứng minh đã đóng đúng hàng; phải ghi rõ mốc đổi vai trò và nội dung được chốt.
3. Thời gian tiết kiệm có thể bị vượt bởi chờ vùng, tách đơn, sửa lỗi hoặc đóng gói. Cần so đơn tương đương, đo tới sẵn sàng bàn giao và kiểm tra đúng hàng/đúng hạn; không lấy chỉ số một công đoạn làm kết quả toàn kho.
4. **Không mặc định phải có khay rỗng.** Kế hoạch tác vụ/phần hàng của chính đơn xác định vùng nào phải gửi gì. Đòi đủ mọi vùng trong kho sẽ gây chờ vô nghĩa; ngược lại, bỏ phần có nhu cầu thật sẽ cho đơn thiếu sang đóng gói.
5. Hai mã sự kiện mới có thể cùng mô tả một thao tác bị bấm lại, vì vậy vẫn phải kiểm tra lượng còn mở và hàng thực tế. Hai lần quét cùng SKU có thể là hai cái thật trong chế độ quét từng đơn vị; chỉ so chuỗi mã sẽ chặn sai hoặc cộng sai.
6. Chúng giúp truy tiếp từ kiện xuất tới kết quả từng lần giao, khoản thu và khoản nộp để định vị sai khác. Chứng cứ tiền không chứng minh người lấy đã lấy thừa/thiếu; phải điều tra đúng nguồn và điều chỉnh có liên kết, không sửa số lượng để cân một khoản COD lệch.

</details>

## Checklist nghiệm thu

- [ ] Tổ hợp mô tả riêng cách gom nhu cầu, phân vùng, nhịp phát hành và điểm tách theo đơn; không chỉ ghi tên “batch”.
- [ ] Giới hạn nhóm được kiểm tra theo số ô, thể tích/tải trọng, khả năng đi chung và hạn bàn giao của dữ liệu ca.
- [ ] Mỗi phần lấy truy về đúng chủ hàng, khóa hàng, đơn vị tính, dòng đơn và nguồn tồn hợp lệ.
- [ ] Bảng phân rã về từng đơn khớp lượng lấy ròng, lượng còn trong nhóm và lượng ngoại lệ tại cùng mốc đối chiếu.
- [ ] Điều kiện đủ đơn dựa trên mọi phần phải đến của chính đơn, không dựa vào tổng nhóm hoặc tất cả các vùng của kho.
- [ ] Mỗi điểm chờ có trách nhiệm theo dõi khay và quy tắc xác nhận nhận; đặt xuống không giả làm bên nhận đã ký.
- [ ] Gửi lại cùng sự kiện không cộng thêm lượng; thao tác mới được kiểm tra lượng còn mở và chế độ quét.
- [ ] Sự kiện ngoại tuyến tới muộn lưu hai mốc thời gian, đối chiếu phiên bản và không tự ghi đè lượng/trạng thái đã chấp nhận.
- [ ] Xuất một phần có phê duyệt, lượng còn mở và phương án kiện/vận đơn/COD; không sửa nhu cầu gốc để che thiếu.
- [ ] Chuyển từ khay sang kiện rồi bàn giao có bằng chứng nội dung và nhận thực tế; giao lại không tự sinh lấy mới, lệch COD không sửa ngược lượng lấy.

## 12. Kết luận

Lấy theo đơn giảm nhu cầu tách hàng giữa đơn; lấy theo vùng giới hạn phạm vi làm việc; lấy theo nhóm tận dụng đường đi chung. Hiệu quả thực tế phụ thuộc cách kết hợp, năng lực gom/đóng gói và cách xử lý ngoại lệ. Bất kể chọn cách nào, phải bảo toàn liên kết từ nguồn tồn đến dòng đơn, vật chứa, kiện và lần bàn giao.

Một yêu cầu tốt cho kho không dừng ở “hỗ trợ batch picking”. Nó mô tả được: nhóm nào hợp lệ, lượng nào thuộc đơn nào, ai giữ khay khi chờ, điều kiện đủ hàng, cách chống cộng trùng và cách giải quyết công việc ngoại tuyến. Khi hàng đã sang vận chuyển, tiếp tục theo dõi đúng vận đơn, lần giao và chứng từ thu hộ thay vì kéo mọi trạng thái về một nhãn “đơn hoàn tất”.

Các bảng quy tắc, tiêu chí nghiệm thu, ví dụ định lượng và bài tập trong bài là thiết kế minh họa. Khi áp dụng, người phân tích cần xác nhận tên đối tượng, quyền quyết định, đơn vị tính và bằng chứng bàn giao của kho thực tế.

## Tài liệu tham khảo

Tài liệu gốc dùng để đối chiếu thuật ngữ và ví dụ triển khai; các lựa chọn kiểm soát cụ thể trong bài là thiết kế phân tích, không phải quy tắc bắt buộc do nhà cung cấp công bố.

1. [GS1 Core Business Vocabulary, Release 2.0](https://ref.gs1.org/standards/cbv/2.0.0/): định nghĩa các bước nghiệp vụ như picking và packing. Không coi các từ vựng này là bộ trạng thái bắt buộc cho mọi hệ thống.
2. [Oracle Warehouse Management, Zone Picking](https://docs.oracle.com/en/cloud/saas/warehouse-management/26a/owmol/executing-pick-zone-tasks-in-the-rf.html): một cách triển khai lấy theo vùng, có điểm trung gian và vật chứa tiếp tục qua vùng.
3. [Microsoft Learn, Set up cluster picking](https://learn.microsoft.com/en-us/dynamics365/supply-chain/warehousing/set-up-cluster-picking): minh họa gom công việc, vị trí trong cụm và xác nhận sản phẩm. Các bước cấu hình theo phiên bản không phải yêu cầu mặc định của bài.

