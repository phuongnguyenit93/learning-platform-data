# Xác định cách tính khi giỏ chứa nhiều nhóm thuế hoặc điều kiện phí

> **Trọng tâm:** Đặc tả tiền của từng dòng, nhóm thuế và nhóm giao khi một giỏ chứa nhiều cơ sở tính và điều kiện phí. **Nguyên tắc cốt lõi:** Mỗi thành phần phải thuộc đúng phạm vi và cùng bản tính; tiền sau mua được xử lý từ phân bổ lịch sử, không tính lại như một giỏ mới.

## Mục tiêu học tập

- Phân biệt nhóm thuế, nhóm đáp ứng, phạm vi ưu đãi và nguồn trả tiền của cùng một dòng mua.
- Tính và đối chiếu tổng hàng, giảm hàng, thuế hàng, phí và thuế phí trên cả cơ sở đã gồm và chưa gồm thuế.
- Thiết kế điều kiện phí với tập đóng góp, tầng tiền, dấu bằng và cách xử lý dữ kiện chưa xác định.
- Kiểm chứng bản tính nhất quán khi đổi địa chỉ, phản hồi đến muộn, tranh chiếc cuối hoặc gửi lại yêu cầu.
- Xác định khoản hoàn theo dòng/lượng, thành phần phí và nguồn tiền gốc mà không làm sai quyền lợi phần giữ lại.

Một giỏ hàng có thể chứa áo chịu một mức thuế giả định, thực phẩm thuộc một mức khác, hàng không phát sinh thuế trong tình huống mẫu và nhiều kiện giao với điều kiện phí riêng. Cộng các giá đang thấy rồi áp một tỷ lệ chung lên tổng giỏ không đủ để giải thích khoản tiền khách phải trả. Cách đó còn dễ làm sai ưu đãi đạt ngưỡng, giảm phí giao hai lần hoặc hoàn thừa tiền khi khách chỉ trả một món.

Bài học này hướng đến một hợp đồng tính tiền có thể bàn giao cho phát triển và kiểm thử: mỗi dòng hàng, mỗi khoản phí, mỗi khoản giảm và mỗi phần thuế đều có phạm vi, cơ sở tính, phiên bản và bằng chứng. Tổng giỏ là kết quả cộng những khoản đã có nghĩa rõ ràng, không phải nơi che lấp khác biệt giữa các nhóm.

**Phạm vi học tập:** Mọi thuế suất, cách gom nhóm, cơ sở tính, thứ tự giảm, chính sách phí và chính sách hoàn trong các ví dụ dưới đây đều là giả định phục vụ thiết kế nghiệp vụ. Chúng không mô tả quy định thuế hiện hành của một quốc gia hay mặc định của một nền tảng. Khi áp dụng thực tế, nhóm phải nhận chính sách đã được bộ phận có thẩm quyền xác nhận; dữ kiện chưa biết không được tự biến thành thuế hoặc phí bằng không.

## 1. Bối cảnh và phạm vi tính tiền

Sau bài học, người phân tích cần làm rõ được năm quyết định:

1. Mỗi dòng mua thuộc đối tượng bán, cơ sở giá và nhóm thuế nào trong ngữ cảnh hiện tại.
2. Khoản giảm tác động vào hàng, phí hay nghĩa vụ thanh toán; phần nào được phân bổ cho dòng nào.
3. Một điều kiện phí được đánh giá trên toàn giỏ, một nhà bán, một nhóm giao hay một kiện; có những khoản cộng thêm và loại trừ nào.
4. Cách làm tròn bảo toàn tổng khi tính thuế, chia giảm và trả từng phần.
5. Dữ kiện được giữ lại sau chấp nhận để gửi lại yêu cầu, hủy một phần và hoàn tiền không làm thay đổi giao dịch cũ.

Sản phẩm bàn giao tối thiểu không chỉ có công thức tổng. Cần một bộ dữ liệu mẫu, từ điển các tầng tiền, bảng quyết định về điều kiện phí, kết quả theo dòng/nhóm, các trường hợp chưa đủ dữ kiện và tiêu chí nghiệm thu có số tiền đối chiếu được.

Ở đây, **giỏ** là phạm vi khách đang xem và điều chỉnh. **Dòng mua** là lượng của một biến thể trong một chào bán cụ thể, với người bán, đơn vị bán và điều kiện giá xác định. **Đơn đã chấp nhận** là một cam kết có lịch sử tiền riêng. Ba đối tượng có liên hệ nhưng không thể dùng thay nhau, đặc biệt sau khi đã thu tiền.

## 2. Tách bốn loại nhóm trước khi đặt công thức

### 2.1. Nhóm hiển thị không phải nhóm tính thuế

Giao diện có thể gom tất cả sản phẩm của cùng một nhà bán thành một khối. Trong khối đó vẫn có nhiều cơ sở thuế hoặc nhiều phương án giao. Ngược lại, hai dòng cùng mức phần trăm chưa chắc được gom thành một nhóm tính: chúng có thể khác người chịu trách nhiệm, địa bàn áp dụng, cơ sở giá hoặc mã phân loại cần lưu.

Không dùng một trường `groupId` cho mọi mục đích. Khi có nhu cầu phân nhóm khác nhau, đặt tên riêng để người đọc biết một tổng đang cộng những dòng nào.

| Nhóm | Câu hỏi nó trả lời | Ví dụ trong thiết kế | Sai lầm khi gộp nhầm |
|---|---|---|---|
| Nhóm áp dụng thuế | Những thành phần nào dùng chung hợp đồng xác định và làm tròn thuế? | Hàng của S1, cơ sở chưa thuế, nhóm T10, ngữ cảnh M1 | Cùng tỷ lệ nên gộp cả hàng và phí của mọi nhà bán |
| Nhóm đáp ứng/giao | Những lượng nào cùng phương án xử lý và báo phí? | S1 giao thường; S2 giao hàng cồng kềnh | Có hai nhà bán nhưng chỉ báo một khoản phí toàn giỏ |
| Nhóm ưu đãi | Những dòng/lượng nào đóng góp ngưỡng và được hưởng giảm? | Mã chỉ cho hàng của S1, không gồm phí | Dùng tiền của S2 giúp S1 đạt ngưỡng trái chính sách |
| Nhóm nguồn trả tiền | Phần nghĩa vụ nào do số dư, thẻ hoặc phương thức khác thanh toán? | Số dư được phân bổ vào dòng C | Coi số dư là giảm giá rồi làm giảm cơ sở thuế |

Một dòng có thể thuộc đồng thời bốn loại nhóm. Một nhóm giao cũng có thể chứa các dòng thuộc nhiều nhóm thuế. Cấu trúc dữ liệu phải biểu diễn được mối quan hệ này thay vì ép mọi thứ vào một cây duy nhất.

### 2.2. Cùng tỷ lệ không có nghĩa cùng bản chất

Mức 0% trong tình huống, trường hợp không thuộc phạm vi áp dụng và trường hợp chưa xác định có thể đều cho số thuế tạm hiển thị bằng 0 hoặc để trống, nhưng ý nghĩa không giống nhau. Cần lưu **kết luận**, **căn cứ** và **mức chắc chắn**, không chỉ số phần trăm.

Tương tự, “miễn phí giao” theo chương trình không giống “chưa báo được phí”. Một khoản phí gốc 30.000đ được giảm 30.000đ vẫn nên có dấu vết gốc và giảm; một nhóm giao chưa có địa chỉ chưa có đủ cơ sở để khẳng định khoản phí bằng 0.

### 2.3. Chọn đúng lượng của đúng chào bán

Hai nhà bán có thể bán cùng SKU nhưng báo giá và phí khác nhau. Một khách mua hai chiếc có thể được giao từ hai kho. Không lấy giá thấp nhất của nhà bán S1 rồi ghép với phương án miễn phí của S2 để tạo một lựa chọn không tồn tại.

Hồ sơ dòng cần giữ ít nhất: mã biến thể, mã chào bán, người bán, đơn vị mua, lượng, nguồn giá, cơ sở gồm/chưa gồm thuế, nhóm phân loại và tập phương án đáp ứng hợp lệ. Nếu khách chưa chọn phương án bắt buộc, kết quả phải nói rõ phần nào còn là ước tính.

## 3. Hợp đồng đầu vào và mức chắc chắn của kết quả

### 3.1. Không lấy ngôn ngữ hay đồng tiền thay cho thị trường

Địa chỉ giao, loại khách, chủ thể bán và phương thức nhận có thể làm thay đổi kết luận thuế hoặc phí. Ngôn ngữ giao diện, tiền tệ hiển thị hay một địa chỉ đã lưu trước đó không tự đủ để kết luận.

Mỗi chính sách cần nêu nguồn có thẩm quyền: địa chỉ nào được dùng, cấp chính xác tối thiểu, trạng thái xác minh nhóm khách và thời điểm dữ kiện có hiệu lực. Chỉ hỏi thêm dữ kiện thật sự cần cho quyết định, không yêu cầu dư thông tin cá nhân để “cho chắc”.

### 3.2. Ba mức kết quả nên tách

| Mức | Dữ kiện đã có | Cách hiển thị và giới hạn |
|---|---|---|
| Thành phần đã biết | Có giá của lựa chọn bán nhưng chưa đủ địa chỉ/phí | Hiện tiền hàng đã biết và phần còn cần bổ sung; không gọi là tổng cuối |
| Ước tính theo ngữ cảnh | Có ngữ cảnh tạm và nguồn báo giá nhưng chưa khóa lựa chọn | Nêu địa chỉ/phương án được giả định, thời hạn và khả năng tính lại |
| Đủ để xác nhận | Các thành phần bắt buộc đã được xác định trên cùng phiên bản giỏ | Khách xác nhận một tổng có phạm vi rõ; điểm nhận đơn vẫn kiểm quyền thực tế |

Lỗi gọi dịch vụ báo phí không phải bằng chứng rằng địa chỉ không được giao. Thiếu dữ kiện thuế không phải kết luận không thu thuế. Có thể cho khách tiếp tục xem giỏ, nhưng không thu một tổng đã được gọi là cuối cùng khi thành phần bắt buộc còn chưa rõ.

### 3.3. Hợp đồng dữ liệu gợi ý

| Đối tượng | Thuộc tính nghiệp vụ cốt lõi | Điều cần tái hiện |
|---|---|---|
| Dòng mua | Mã dòng ổn định, biến thể, chào bán, người bán, lượng và đơn vị | Đang tính tiền cho đúng món nào |
| Giá áp dụng | Đơn giá, đồng tiền, cơ sở thuế, nguồn và phiên bản, hiệu lực | Vì sao mức giá này hợp lệ |
| Khoản giảm hàng | Mã quyền, phạm vi đóng góp/hưởng, số phân bổ theo dòng/lượng | Giảm bao nhiêu và vì sao |
| Thành phần thuế | Nhóm, cơ sở chịu tính, tỷ lệ hoặc quy tắc mẫu, số tiền, trạng thái xác định | Có tính trùng hoặc thiếu thành phần không |
| Nhóm giao | Lượng được giao, nguồn đáp ứng, dịch vụ, địa chỉ đã chuẩn hóa, mã báo phí | Khoản phí đi cùng phương án nào |
| Khoản phí/giảm phí | Loại, gốc, điều kiện, phần giảm, cơ sở thuế và số cuối | Miễn/giảm đã được áp đúng một lần chưa |
| Bản tính | Phiên bản giỏ, ngữ cảnh, bộ chính sách, thời hạn, chi tiết và tổng | Mọi con số có cùng đầu vào không |
| Giao dịch đã nhận | Bản chốt tiền và phân bổ lịch sử, tham chiếu giữ/thu/hoàn | Sau mua dùng căn cứ nào để xử lý từng phần |

Các trường là gợi ý phân tích, không bắt buộc tên kỹ thuật hoặc kiến trúc lưu trữ. Mục tiêu là đủ bằng chứng giải thích và đối chiếu.

## 4. Lập thứ tự tính bằng quan hệ phụ thuộc

Một trình tự thường dùng trong **chính sách mẫu của bài**:

1. Xác định đúng dòng, lượng và các chào bán được khách chọn.
2. Chọn giá hợp lệ; nhận diện từng giá là gồm hay chưa gồm thuế.
3. Áp giảm trực tiếp của dòng theo quyền đã xác nhận.
4. Xét ưu đãi giỏ trên cơ sở được đặt tên; chọn tổ hợp được phép.
5. Phân bổ giảm giỏ vào đúng tập hàng hưởng lợi.
6. Lập nhóm đáp ứng và xác định cơ sở xét từng điều kiện phí.
7. Tính phí gốc, giảm phí và các phụ phí được phép.
8. Xác định phần thuế hàng và phần thuế phí theo hợp đồng riêng; đối chiếu làm tròn.
9. Cộng nghĩa vụ cuối rồi mới phân bổ nguồn trả tiền.

Đây không phải thứ tự bất biến cho mọi chính sách. Nếu điều kiện giảm phí dùng **tiền hàng đã gồm thuế**, thuế hàng phải được xác định trước khi xét điều kiện ấy. Nếu thuế hàng không phụ thuộc phí, có thể tính sớm mà không có vòng lặp. Điều quan trọng là chỉ dùng một thành phần sau khi các đầu vào của nó đã đủ căn cứ.

### 4.1. Phải đặt tên cơ sở xét ngưỡng

“Đơn từ 900.000đ” chưa đủ. Cần trả lời:

- Đơn của cả giỏ hay riêng nhà bán/phương án giao?
- Tiền hàng trước hay sau giảm dòng, trước hay sau giảm giỏ?
- Có gồm thuế, phí, hàng không hưởng ưu đãi hoặc thẻ quà tặng không?
- Ngưỡng xét trước hay sau chính khoản giảm đang quyết định?
- Đơn vị so sánh và quy tắc làm tròn là gì? Dấu bằng có được tính không?

Nếu miễn phí giao được xét trên tổng đã trừ chính ưu đãi miễn phí đó mà không có quy tắc phân xử, hợp đồng đã có vòng phụ thuộc. Không để đội phát triển tự lặp tính đến khi “trông ổn”. Sửa định nghĩa cơ sở hoặc quy định một thuật toán chính sách có đầu ra duy nhất.

### 4.2. Sơ đồ cho một bản tính có nhiều nhóm

```mermaid
flowchart TD
    A["Nhận phiên bản giỏ và ngữ cảnh"] --> B{"Đủ lựa chọn bán và dữ kiện bắt buộc?"}
    B -- "Chưa" --> C["Hiện phần đã biết; yêu cầu bổ sung hoặc kiểm tra lại"]
    B -- "Đủ" --> D["Chọn giá và giảm hàng hợp lệ theo dòng"]
    D --> E["Phân bổ ưu đãi vào đúng hàng hưởng lợi"]
    E --> F["Lập nhóm thuế hàng và nhóm đáp ứng riêng"]
    F --> G["Xét điều kiện phí trên cơ sở được đặt tên"]
    G --> H["Tính phí gốc, giảm phí và thuế của phí"]
    H --> I["Đối chiếu thuế hàng, phần dư và tổng nghĩa vụ"]
    I --> J["Khách xác nhận bản tính còn hiệu lực"]
    J --> K{"Chấp nhận được hàng, quyền ưu đãi và tổng?"}
    K -- "Không" --> C
    K -- "Có" --> L["Ghi nhận đơn cùng phân bổ tiền lịch sử"]
    L --> M["Theo dõi thu tiền và thực hiện theo bằng chứng"]
    M --> N["Hủy hoặc trả từng phần theo cam kết đã lưu"]
```

Sơ đồ mô tả các quyết định, không yêu cầu mỗi ô phải thành một dịch vụ. Gửi lại cùng ý định đã được chấp nhận cần đi tới kết quả đơn cũ, không chạy vòng tạo đơn mới. Nhánh kiểm tra thất bại không được để lại một phần giữ tiền, tồn hoặc lượt mã ngoài chính sách.

## 5. Tính thuế hàng và thuế phí mà không cộng trùng

### 5.1. Giá chưa gồm thuế

Với thành phần có cơ sở chưa thuế trong chính sách mẫu:

- Tiền hàng sau các khoản giảm hợp lệ là cơ sở tính thuế hàng.
- Thuế hàng bằng cơ sở đó nhân tỷ lệ tương ứng, có làm tròn theo hợp đồng.
- Thành tiền gồm thuế bằng cơ sở cộng thuế.

Nếu L1 có cơ sở sau giảm 540.000đ và tỷ lệ giả định 10%, phần thuế là 54.000đ; thành tiền L1 là 594.000đ. Không dùng 600.000đ trước giảm làm cơ sở nếu hợp đồng đã chọn sau giảm.

### 5.2. Giá đã gồm thuế

Với số tiền đã gồm một lớp thuế theo giả định đơn giản, tỷ lệ `r`:

- Cơ sở chưa thuế = số tiền đã gồm thuế / `(1 + r)`.
- Thuế nằm trong giá = số tiền đã gồm thuế trừ cơ sở chưa thuế.

Giá gồm thuế 110.000đ ở tỷ lệ 10% tách thành cơ sở 100.000đ và thuế 10.000đ. Không cộng tiếp 11.000đ vào 110.000đ. Đây là phép tách theo mô hình mẫu, không bao quát mọi cơ chế thuế có thể tồn tại.

Nếu có giảm giá, phải nói khoản giảm được khai báo trên cơ sở nào. Giảm 11.000đ **đã gồm thuế** từ 110.000đ cho kết quả 99.000đ, tách thành 90.000đ cơ sở và 9.000đ thuế trong mô hình này. Không trừ 11.000đ vào cơ sở chưa thuế rồi dùng lại nhãn giảm đã gồm thuế.

### 5.3. Phí có hợp đồng thuế riêng

Không mặc định tỷ lệ của phí giao bằng tỷ lệ cao nhất của hàng trong kiện. Một phí có thể có quy tắc riêng hoặc phải được phân bổ theo dữ liệu đã được xác nhận. Người phân tích phải nhận đầu vào đó, không suy từ giao diện.

Trong bài, phí G1 chưa thuế sau giảm là 10.000đ, thuế mẫu 10% nên khách chịu 11.000đ. G2 chưa thuế 50.000đ, thuế mẫu 5% nên khách chịu 52.500đ. Việc hai nhóm cùng nằm trong một giỏ không làm chúng trở thành một khoản 60.000đ chịu chung 10%.

### 5.4. Giảm phí không phải giảm hàng

Một mã giảm 20.000đ phí G1 chỉ thay đổi phí G1 và phần thuế phí tương ứng theo giả định. Nó không tự giảm cơ sở thuế của L1 hoặc L2. Nếu giao diện gộp mọi lợi ích thành “tiết kiệm”, bản tính vẫn phải giữ riêng giảm hàng, giảm phí và số thuế thay đổi.

Một thẻ quà tặng dùng để trả 100.000đ nghĩa vụ cũng không tự làm giảm cơ sở thuế. Đó là nguồn tiền thay cho một phần tiền thẻ, không phải khoản giảm hàng 100.000đ.

## 6. Điều kiện phí theo nhóm đáp ứng và các thay đổi trong giỏ

### 6.1. Đặt đúng đơn vị thu phí

| Cách thu theo chính sách | Câu hỏi bắt buộc | Ca dễ sai |
|---|---|---|
| Một lần cho đơn | Đơn nào? Có bao gồm nhiều nhà bán không? | Tách kiện kỹ thuật làm nhân đôi phí đơn |
| Một lần cho nhóm giao | Nhóm hình thành bởi người bán, nguồn, dịch vụ hay thuộc tính nào? | Gộp hàng thường và hàng lạnh vào cùng báo phí không tồn tại |
| Theo kiện hoặc bậc trọng lượng | Số kiện và lượng thực dùng để báo phí đã xác định chưa? | Tăng lượng nhưng vẫn giữ phí của một kiện |
| Theo món hoặc đơn vị đặc biệt | Đơn vị là chiếc, bộ, lốc hay lượng quy đổi? | Mua một lốc sáu chai bị thu sáu lần phụ phí dành cho lốc |
| Phụ phí theo điều kiện | Có cộng với phí gốc không, điều kiện loại trừ và giới hạn là gì? | Phụ phí đã nằm trong báo giá lại bị cộng thêm lần nữa |

Không suy số nhóm chỉ từ số dòng. Hai dòng có thể đi cùng kiện; một dòng nhiều lượng có thể chia nhóm. Nếu lựa chọn chia nhóm làm tổng tiền thay đổi, khách phải thấy phạm vi thay đổi và xác nhận trước khi cam kết mới có hiệu lực.

### 6.2. Miễn phí có thể chỉ miễn một phần

Một chương trình có thể giảm tối đa 20.000đ phí giao cơ bản nhưng không áp dụng cho phí hàng cồng kềnh, phí chọn khung giờ hay khoản thu hộ giả định. Nhãn “miễn phí vận chuyển” khi khách vẫn chịu phụ phí sẽ gây hiểu nhầm nếu không chỉ rõ phần nào được miễn.

Đặc tả cần nêu: phí gốc, tập phí đủ điều kiện, mức trần giảm, cách phân bổ khi nhiều nhóm cùng được hưởng và cách xử lý phần giảm vượt phí. Khoản giảm không được khiến thành phần phí âm, trừ khi mô hình thật sự có một khoản trợ cấp riêng đã được thiết kế và công bố.

### 6.3. Đổi địa chỉ hoặc dịch vụ phải thay đúng báo phí

Khi khách chuyển sang địa chỉ A2, kết quả báo phí A1 không được đi kèm thuế của A2 rồi tạo một tổng lai. Bản tính mới phải tham chiếu đúng phiên bản giỏ, địa chỉ, nhóm giao và báo giá. Phản hồi A1 tới muộn không được ghi đè màn hình A2.

Nếu khách chưa đồng ý mức phí mới, không được coi việc thay địa chỉ là chấp thuận một khoản thu tăng thêm. Bản cũ có thể được giữ để giải thích chênh lệch, nhưng phải phân biệt với bản đang đủ điều kiện xác nhận.

### 6.4. Tách kiện vận hành sau chấp nhận không tự tăng nghĩa vụ

Cửa hàng có thể tách một nhóm đã nhận thành hai kiện để giao nhanh hơn. Nếu chính sách đã cam kết không thu thêm, chi phí vận hành tăng là vấn đề của cửa hàng, không được sinh khoản thu mới của khách. Ngược lại, khách chủ động chọn đổi dịch vụ sau mua cần một quy trình thay đổi có báo giá, quyền phê duyệt và dấu vết riêng; không sửa lặng tổng đơn ban đầu.

## 7. Sản phẩm mẫu: ba nhóm thuế, hai điều kiện phí và hồ sơ sau mua

### 7.1. Dữ kiện cố định và chính sách mẫu

Giỏ G1 dùng VND. Tất cả giá và phí gốc trong bảng dưới là **chưa gồm thuế**. Địa chỉ D1 và phương án giao đã xác định; không có khoản thuế/phí khác, không có giảm trực tiếp từng dòng. Các tỷ lệ là giả định học tập.

| Dòng | Chào bán/người bán | Lượng × đơn giá | Tiền nền | Nhóm thuế hàng | Nhóm giao |
|---|---|---|---:|---|---|
| L1 | A-RED/S1 | 2 × 300.000đ | 600.000đ | T10, tỷ lệ 10% | G-S1, giao thường |
| L2 | B-STD/S1 | 1 × 400.000đ | 400.000đ | T05, tỷ lệ 5% | G-S1, giao thường |
| L3 | C-BULK/S2 | 1 × 200.000đ | 200.000đ | T00, tỷ lệ 0% của tình huống | G-S2, cồng kềnh |

Mã V100 giảm 100.000đ **tiền hàng chưa thuế của S1** khi tổng hàng S1 trước mã từ 900.000đ, dấu bằng được nhận. Chỉ L1 và L2 đóng góp và hưởng; L3, phí và nguồn thanh toán không tham gia. Phân bổ mã theo tỷ trọng tiền nền của dòng hưởng.

Phí G-S1 gốc 30.000đ chưa thuế. Giảm 20.000đ phí này nếu tiền hàng S1 **sau mã**, chưa thuế, từ 900.000đ. Phí còn lại chịu thuế mẫu 10%. G-S2 có phí 50.000đ chưa thuế, không hưởng giảm, chịu thuế mẫu 5%.

Số dư trả trước 100.000đ được khách dùng và được phân bổ toàn bộ vào L3; phần còn lại dùng thẻ. Số dư là nguồn thanh toán. Chính sách nhận đơn mẫu là nguyên giỏ: nếu một dòng hoặc quyền bắt buộc không chấp nhận được, không tự đặt phần còn lại.

Giả định chính sách sau mua: khi hàng đã giao và một phần được chấp thuận trả, bảo lưu ưu đãi của lượng giữ lại; phí của dịch vụ đã thực hiện không hoàn trong ca này. Nếu hủy trọn G-S2 trước khi dịch vụ giao phát sinh và được chấp thuận, hoàn cả tiền hàng L3 và phí G-S2 theo bản gốc. Hai nhánh này độc lập, không cộng dồn.

### 7.2. Xét và phân bổ giảm hàng

Tiền hàng S1 trước mã bằng `600.000 + 400.000 = 1.000.000đ`, đủ ngưỡng 900.000đ. Tiền của S2 không cần và không được đưa vào phép xét này.

- L1 hưởng `100.000 × 600.000 / 1.000.000 = 60.000đ`.
- L2 hưởng `100.000 × 400.000 / 1.000.000 = 40.000đ`.
- L3 hưởng 0đ.

| Dòng | Tiền nền chưa thuế | Giảm hàng | Cơ sở sau giảm | Thuế hàng | Thành tiền hàng gồm thuế |
|---|---:|---:|---:|---:|---:|
| L1 | 600.000đ | 60.000đ | 540.000đ | 54.000đ | 594.000đ |
| L2 | 400.000đ | 40.000đ | 360.000đ | 18.000đ | 378.000đ |
| L3 | 200.000đ | 0đ | 200.000đ | 0đ | 200.000đ |
| **Tổng** | **1.200.000đ** | **100.000đ** | **1.100.000đ** | **72.000đ** | **1.172.000đ** |

Một chiếc thuộc L1 có căn cứ lịch sử: nền 300.000đ, giảm hàng 30.000đ, cơ sở 270.000đ, thuế 27.000đ, thực trả tiền hàng 297.000đ. Đây là thông tin sẽ cần khi trả một trong hai chiếc, không phải chỉ một phép chia hiển thị.

### 7.3. Xét phí trên đúng cơ sở

Tiền hàng S1 sau mã, chưa thuế bằng `540.000 + 360.000 = 900.000đ`. Dấu bằng được nhận nên G-S1 hưởng giảm phí 20.000đ.

| Nhóm phí | Phí gốc chưa thuế | Giảm phí | Phí sau giảm chưa thuế | Thuế phí | Phí khách chịu |
|---|---:|---:|---:|---:|---:|
| G-S1 | 30.000đ | 20.000đ | 10.000đ | 1.000đ | 11.000đ |
| G-S2 | 50.000đ | 0đ | 50.000đ | 2.500đ | 52.500đ |
| **Tổng** | **80.000đ** | **20.000đ** | **60.000đ** | **3.500đ** | **63.500đ** |

Nếu người thực hiện xét ngưỡng G-S1 trên 1.100.000đ của cả giỏ, kết quả ca này tình cờ vẫn đạt nhưng quy tắc đã sai. Bộ kiểm thử phải có ca S1 dưới ngưỡng trong khi cả giỏ cao hơn ngưỡng để phát hiện lỗi, không chỉ đối chiếu một ví dụ thuận lợi.

### 7.4. Tổng nghĩa vụ và các phương trình đối chiếu

- Tiền hàng sau giảm chưa thuế: 1.100.000đ.
- Thuế hàng: 72.000đ.
- Phí sau giảm chưa thuế: 60.000đ.
- Thuế phí: 3.500đ.
- **Tổng khách phải trả: 1.235.500đ.**
- Nguồn trả: số dư 100.000đ và thẻ 1.135.500đ.

Có thể đối chiếu cùng kết quả bằng `1.172.000 + 11.000 + 52.500 = 1.235.500đ`. Tổng thuế của bản tính là 75.500đ nhưng phải tách được 72.000đ thuế hàng và 3.500đ thuế phí. Không lấy 1.235.500đ nhân thêm một tỷ lệ chung.

Phương trình thứ ba là theo nguồn: `100.000 + 1.135.500 = 1.235.500đ`. Việc khách chỉ trả bằng thẻ 1.135.500đ không biến nghĩa vụ đơn thành số đó và không làm tổng giảm hàng từ 100.000đ thành 200.000đ.

### 7.5. Nhánh độc lập: bỏ L2 trước khi nhận đơn

Khách bỏ L2 khỏi giỏ, chưa có giao dịch được chấp nhận. Cần tính lại, không giữ phân bổ mã cũ:

- S1 còn 600.000đ trước mã, không đủ ngưỡng V100; L1 không còn giảm hàng.
- L1 có tiền gồm thuế `600.000 + 60.000 = 660.000đ`.
- Cơ sở giảm phí S1 là 600.000đ, không đạt 900.000đ; phí G-S1 trở về `30.000 + 3.000 = 33.000đ`.
- L3 vẫn 200.000đ; G-S2 vẫn 52.500đ.
- Tổng mới là `660.000 + 33.000 + 200.000 + 52.500 = 945.500đ`.

Nếu khách vẫn dùng số dư 100.000đ ở L3, phần thẻ mới là 845.500đ. Giao diện cần giải thích mất mã và giảm phí, không chỉ cho thấy tổng đã giảm từ 1.235.500đ xuống 945.500đ. Chỉ sau xác nhận bản mới mới được tiếp tục nhận đơn theo tổng mới.

### 7.6. Sản phẩm bàn giao: quy tắc chuyển trạng thái và bằng chứng

Nhóm phát triển và kiểm thử nhận một bộ đầu ra thống nhất: dữ kiện ở 7.1; bảng tiền dòng ở 7.2; bảng tiền phí ở 7.3; các phương trình ở 7.4; bản tính mới độc lập ở 7.5; và bảng chuyển trạng thái dưới đây. Gọi bản chốt gốc là Q1, mã yêu cầu nhận là R1 và đơn được nhận là O1. Các mã chỉ là định danh của tình huống, không quyết định kiến trúc kỹ thuật.

| Quy tắc | Given — điều kiện có bằng chứng | When — sự kiện được xử lý | Then — đầu ra và bất biến cần nghiệm thu |
|---|---|---|---|
| TN-01 — Chốt một bản tính | Q1 chứa đúng D1, ba dòng, hai báo phí còn hiệu lực và tổng 1.235.500đ; khách đã chọn số dư 100.000đ cho L3 | Khách xác nhận và điểm nhận chấp nhận đủ hàng/quyền | O1 lưu bản tiền Q1, V100 phân bổ 60.000đ/40.000đ/0đ, thuế hàng 72.000đ và thuế phí 3.500đ; tổng nguồn phải bằng tổng nghĩa vụ, không trừ số dư lần hai |
| TN-02 — Xác nhận không thay kết quả tiền | O1 đã nhận R1; cùng nội dung được gửi lại | Xử lý R1 thêm hai lần, hoặc nhận báo thu thành công lặp | Trả đúng O1 và trạng thái hiện tại; một lượng cam kết, một lần dùng quyền cần thiết và một khoản thu thực; không tạo nhóm giao hay khoản thu mới |
| TN-03 — Đổi trước cam kết | Giỏ gốc chưa thành O1; L2 được khách bỏ | Tính lại và đề nghị khách xác nhận | V100 và giảm phí S1 không còn; tổng 945.500đ, số dư 100.000đ và thẻ 845.500đ nếu nguồn cũ vẫn hợp lệ; chưa xác nhận thì không nhận/thu theo bản mới |
| TN-04 — Trả sau giao | O1 gốc đã thu đủ, giao đủ; một L1 được chấp thuận trả, chưa có hoàn trước | Lập RF1 rồi nhận xác nhận thành công theo nhánh 9.1 | Nghĩa vụ gồm cơ sở 270.000đ và thuế 27.000đ; hoàn thẻ 297.000đ một lần, thu ròng 938.500đ; phí vẫn 63.500đ theo chính sách mẫu |
| TN-05 — Hủy nhóm độc lập | Một bản chạy khác bắt đầu từ O1 gốc đã thu đủ; dịch vụ G-S2 chưa phát sinh và hủy trọn nhóm được chấp thuận | Xử lý nhánh 9.2 và xác nhận hoàn thành công | Hoàn 252.500đ, gồm số dư 100.000đ và thẻ 152.500đ; S1 giữ 983.000đ, không hủy/định giá lại phần S1; không cộng nhánh này với TN-04 |
| TN-06 — Chưa đủ căn cứ | Nhóm G-S2 thiếu báo phí bắt buộc, hoặc bản cho D1 đến sau khi khách đã chọn D2 | Hiển thị tổng hoặc nhận yêu cầu xác nhận | Giữ trạng thái chưa đủ tổng cuối; phản hồi D1 không ghi đè D2. Chỉ một bản đầy đủ, còn hiệu lực, cùng ngữ cảnh và được xác nhận mới được đi tới điểm nhận |

Đối với TN-04/TN-05, trước khi bên thanh toán xác nhận phải hiển thị phải hoàn hoặc đang xử lý, không ghi đã hoàn. Nếu kết quả chưa rõ, nghĩa vụ vẫn chiếm phần quyền hoàn tương ứng; tra soát cùng tham chiếu, không lập một khoản độc lập để thử lại. Bằng chứng gồm dòng/lượng, cơ sở và thuế từng thành phần, nguồn trả gốc, tham chiếu yêu cầu và kết quả thực tế.

### 7.7. Vì sao chọn thiết kế này?

1. **Giữ các phạm vi độc lập:** L1/L2 cùng G-S1 nhưng khác T10/T05. Nếu biến nhóm giao thành nhóm thuế, tổng 72.000đ thuế hàng không còn tái hiện đúng; thiết kế riêng cho phép giải thích cả tổng lẫn từng lượng trả.
2. **Chốt tầng tiền của ngưỡng:** V100 dùng S1 trước mã; giảm phí S1 dùng S1 sau mã. Lưu cả hai cơ sở giúp bắt lỗi khi một tổng đúng tình cờ che mất việc dùng sai tập đóng góp hoặc dùng cả S2.
3. **Tách nghĩa vụ khỏi nguồn trả:** 100.000đ số dư của L3 không giảm thuế hay đổi tổng 1.235.500đ. Lưu phân bổ nguồn giúp nhánh hủy S2 hoàn đúng nguồn, trong khi trả L1 chỉ hoàn thẻ.
4. **Giữ bản lịch sử và điều phối kết quả:** Mỗi lần mua mới dùng ngữ cảnh hiện hành, nhưng O1 có bộ phân bổ đã nhận riêng. Nhờ đó, báo phí tới muộn, bảng thuế mẫu thay đổi hoặc yêu cầu lặp không sửa tiền đơn cũ hay nhân đôi khoản hoàn.

**Nhánh ngoại lệ — báo phí G-S2 không phản hồi:** Vẫn có thể trình bày tiền hàng 1.172.000đ và phí G-S1 11.000đ đã biết, nhưng 1.183.000đ chỉ là phần tiền đã xác định, không phải tổng cuối. Hiện nhóm còn chờ và lựa chọn thử lại/đổi phương án được phép; không gán G-S2 bằng 0, không tự xóa L3. Nếu khách chọn giỏ hoặc phương án khác, tính và xin xác nhận bản mới; nếu không có lựa chọn hợp lệ, giữ giỏ chưa chấp nhận và không tạo cam kết tiền/tồn ngoài chính sách. Phần đã biết cũng phải được đánh giá lại nếu hết hiệu lực trong thời gian chờ.

## 8. Làm tròn và bảo toàn tiền khi nhiều nhóm cùng xuất hiện

### 8.1. Chọn cấp làm tròn, không để phát sinh từ giao diện

Trong chính sách mẫu, xác định một nhóm tính thuế bằng đầy đủ phạm vi cần thiết, không chỉ tỷ lệ. Tính số thuế của nhóm trên cơ sở hợp lệ, làm tròn đến đơn vị thu tiền nhỏ nhất rồi phân bổ về các thành phần theo quy tắc ổn định. Ví dụ chính của mục 7 ra số nguyên nên không lộ khác biệt; vẫn cần ca phần lẻ riêng.

Ca minh họa độc lập dùng đồng tiền giả định có đơn vị thu nhỏ nhất là 1. Hai thành phần X và Y, mỗi thành phần có cơ sở 5, thuộc cùng nhóm tính với tỷ lệ mẫu 10%:

- Tính tổng nhóm: `(5 + 5) × 10% = 1`, thuế nhóm sau làm tròn là 1.
- Nếu tự làm tròn từng thành phần 0,5 lên 1 rồi cộng, thuế thành 2, không theo hợp đồng đã chọn.
- Theo quy tắc phân bổ phần dư của ca, X có mã ưu tiên ổn định trước Y: X nhận thuế 1, Y nhận thuế 0. Tổng phân bổ vẫn bằng 1.

Đây không phải khuyến nghị mọi thị trường đều làm tròn theo nhóm. Nếu chính sách thực tế yêu cầu cấp khác, phải dùng cấp đó và xây bộ ca tương ứng. Không trộn kết quả tính theo nhóm ở giỏ với cách làm tròn từng đơn vị khi hoàn.

### 8.2. Phần dư cần danh tính ổn định

Khi chia giảm giỏ hoặc thuế nhóm theo tỷ trọng, tính phần chính xác, phân bổ phần nguyên rồi chia đơn vị dư theo phần lẻ lớn nhất; trường hợp bằng nhau dùng thứ tự ổn định đã đặc tả. Không dùng vị trí thẻ giao diện hoặc thứ tự phản hồi mạng làm tiêu chí.

Sau nhận đơn, lưu phân bổ tới mức đủ xử lý lượng trả. Với ví dụ X/Y, hoàn X theo thành phần tiền gốc của X, không tự tách lại số thuế nhóm đã thu. Nếu cả hai cuối cùng đều được hoàn theo chính sách, tổng thuế hoàn không được vượt hoặc hụt 1 vì mỗi lượt đều làm tròn lại.

### 8.3. Kiểm soát chia/gộp dòng và nhóm

Nếu khách tách cùng SKU thành hai dòng với cùng mọi điều kiện, kết quả không được thay đổi ngoài quy tắc đã công bố. Cần chuẩn hóa danh tính và lượng trước khi áp bậc giá hoặc làm tròn, hoặc giải thích rõ trường hợp thật sự là hai chào bán khác nhau.

Tương tự, chia một nhóm giao thành hai kiện nội bộ không được tự nhân đôi khoản giảm phí hay khoản thu theo đơn. Chỉ tạo thêm thành phần tiền khi có một quyết định hợp lệ theo hợp đồng của khách.

## 9. Sau nhận đơn: hủy, trả từng phần và kết quả tiền đến muộn

### 9.1. Trả một chiếc L1 sau giao

Dùng bản gốc mục 7; đơn đã thu đủ 1.235.500đ và giao đủ. Khách được chấp thuận trả một trong hai chiếc L1. Không có khoản hoàn trước đó. Theo chính sách mẫu bảo lưu ưu đãi của phần giữ và không hoàn phí giao đã thực hiện:

- Cơ sở tiền hàng của lượng trả: 270.000đ.
- Thuế hàng đi cùng lượng trả: 27.000đ.
- Nghĩa vụ hoàn: **297.000đ**.
- Nguồn hoàn: thẻ 297.000đ, vì số dư 100.000đ đã được phân bổ vào L3 đang giữ lại.
- Phí G-S1 11.000đ và G-S2 52.500đ được giữ theo giả định, không chạy lại ngưỡng phí bằng lượng hàng còn giữ.
- Thu ròng sau khi hoàn thành công: `1.235.500 − 297.000 = 938.500đ`.

Phần giữ đối chiếu bằng một chiếc L1 297.000đ, L2 378.000đ, L3 200.000đ và phí 63.500đ: tổng 938.500đ. Không hoàn 330.000đ theo giá trước giảm, không lấy thuế suất hiện tại và không thu bù 20.000đ giảm phí đã cam kết chỉ vì giá trị hàng giữ nay thấp hơn ngưỡng.

Nếu chính sách khác có quy định điều chỉnh ưu đãi khi trả, phải mô hình hóa thành quyết định có căn cứ và giới hạn nghĩa vụ riêng. Không tự suy quy định đó từ công thức tính giỏ mới.

### 9.2. Nhánh độc lập: hủy trọn G-S2 trước thực hiện

Bắt đầu lại từ bản gốc đã thu đủ, không nối sau lần trả L1 ở mục 9.1. L3 bị hủy được chấp thuận trước khi dịch vụ G-S2 phát sinh; S1 tiếp tục theo cam kết cũ.

- Hoàn tiền hàng L3: 200.000đ.
- Hoàn phí G-S2 gồm thuế: 52.500đ.
- Tổng nghĩa vụ hoàn: **252.500đ**.
- Theo phân bổ nguồn gốc, hoàn số dư 100.000đ và thẻ 152.500đ.
- Tiền giữ lại cho S1 và G-S1: `1.235.500 − 252.500 = 983.000đ`, đúng bằng 594.000đ + 378.000đ + 11.000đ.

Không hủy cả đơn chỉ vì một nhóm giao bị hủy. Cũng không mặc định mọi hủy trước giao đều được hoàn phí: điều đó đúng ở nhánh này vì chính sách và trạng thái dịch vụ đã được nêu rõ.

### 9.3. Nghĩa vụ, yêu cầu và kết quả là ba trạng thái

Được chấp thuận hoàn 297.000đ không có nghĩa tiền đã về. Cần phân biệt:

1. Nghĩa vụ hoàn được xác lập cho dòng/lượng và thành phần cụ thể.
2. Một yêu cầu xử lý tiền được gửi với tham chiếu chống lặp.
3. Bên xử lý xác nhận thành công, thất bại hoặc chưa rõ kết quả.

Khi kết quả chưa rõ, tra soát cùng tham chiếu thay vì tạo thêm một khoản hoàn độc lập. Thông báo thành công gửi hai lần không tăng hoàn lũy kế. Hai yêu cầu trả cùng một chiếc cũng không được cùng chiếm quyền hoàn tối đa của chiếc đó.

### 9.4. Tiền đến sau hết hạn không phục hồi quyền cũ

Nếu đơn chờ thanh toán đã kết thúc và giải phóng quyền hợp lệ, sau đó tiền đến, cần ghi nhận tiền thực tế, đối chiếu và xử lý theo nhánh ngoại lệ đã duyệt. Không tự phục hồi tồn, mã giảm hay báo phí đã hết hạn để giao theo một cam kết không còn tồn tại.

Một giao dịch đã nhận và đã thanh toán hợp lệ lại là trường hợp khác: lịch phí hoặc thuế mới cho đơn mua mới không được tự ghi đè lịch sử tiền của giao dịch ấy. Mốc hiệu lực và trạng thái cam kết phải được kiểm tra cùng nhau.

## 10. Cuộc đua khi nhiều quyền được kiểm tra cùng lúc

### 10.1. Hai khách tranh sản phẩm cuối

Giả sử B chỉ còn một chiếc đủ điều kiện. Hai khách có cùng giỏ như mục 7 và đều được xem tổng 1.235.500đ. Tổng xem trước không giữ chiếc B, cũng không bảo đảm còn lượt mã hoặc phương án giao tại điểm nhận đơn.

Ở điểm chấp nhận, chỉ tối đa một chiếc B được cam kết. Với chính sách nguyên giỏ, yêu cầu thua không được tự nhận L1/L3, không thu tổng cũ và không giữ treo các quyền của phần thất bại. Có thể đề xuất giỏ mới, nhưng phải tính lại ngưỡng, thuế và phí rồi chờ khách xác nhận.

### 10.2. Gửi lại một ý định không phải một giỏ mới

Cùng mã yêu cầu, cùng nội dung đã được chấp nhận cần trả lại cùng đơn và kết quả liên quan, không tạo thêm nhóm giao, lượt mã, khoản giữ hay yêu cầu thu. Không dùng mã lặp để tính lại đơn cũ theo bảng phí vừa đổi.

Cùng mã nhưng khác lượng, địa chỉ hoặc phương án giao là xung đột nội dung. Hệ thống phải nhận biết và phản hồi rõ, không coi phần thay đổi đã được khách xác nhận ở lần trước. Ý định mua mới phải đi qua bước xác nhận phù hợp.

### 10.3. Bản tính và điểm chấp nhận phải nhất quán

Một phiên bản giỏ cũ có thể tính thuế cho địa chỉ D1 trong khi nhóm giao mới đã chuyển sang D2. Nếu chỉ cộng các thành phần mới nhất riêng lẻ, tổng vẫn là một số hợp lệ về kiểu dữ liệu nhưng không thuộc bất kỳ đề xuất bán thật nào.

Bản tính phải chỉ rõ tập phiên bản được dùng. Khi một thành phần bắt buộc đổi hoặc mất hiệu lực, bản đủ điều kiện xác nhận phải được làm mới theo chính sách; không chỉ cập nhật dòng phí ở cuối màn hình rồi giữ nguyên dấu xác nhận cũ.

## 11. Bảng quyết định, tiêu chí nghiệm thu và bằng chứng

### 11.1. Bảng quyết định rút gọn

| Mã | Điều kiện | Quyết định và kết quả quan sát |
|---|---|---|
| Q01 | Đủ địa chỉ, dòng và phương án giao; có nhiều nhóm thuế | Tính từng thành phần đúng nhóm rồi cộng, không áp tỷ lệ chung toàn giỏ |
| Q02 | Hai dòng cùng phần trăm nhưng khác chủ thể/phạm vi | Giữ riêng nhóm theo hợp đồng, không gộp chỉ vì tỷ lệ bằng nhau |
| Q03 | Giá đã gồm thuế | Tách thành phần theo cơ sở đã nhận; không cộng lại thuế lần hai |
| Q04 | Một nhóm chưa xác định phí bắt buộc | Chỉ báo phần đã biết/ước tính, không xác nhận tổng cuối thiếu khoản đó |
| Q05 | Mã chỉ cho S1 | Xét và phân bổ trên tập S1; S2 không đóng góp và không hưởng ngoài chính sách |
| Q06 | Cơ sở giảm phí S1 đúng 900.000đ | Được giảm theo dấu bằng đã chọn; ca 899.999đ phải cho kết quả khác |
| Q07 | Khách bỏ L2 trước nhận | Mất V100 và giảm phí S1; tổng mới 945.500đ, cần xác nhận mới |
| Q08 | Hủy toàn G-S2 trước dịch vụ theo nhánh 9.2 | Hoàn 252.500đ đúng nguồn; S1 tiếp tục, không tính lại giá cũ |
| Q09 | Trả một L1 sau giao theo nhánh 9.1 | Nghĩa vụ hoàn 297.000đ, phí đã thực hiện bảo lưu theo giả định |
| Q10 | Gửi lại cùng yêu cầu/cùng nội dung | Trả kết quả cũ; không thêm quyền, nhóm hoặc tiền |
| Q11 | Cùng yêu cầu nhưng địa chỉ/lượng khác | Xử lý xung đột; không thu theo xác nhận cũ |
| Q12 | Thuế/phí mới công bố sau khi đơn đã nhận | Chỉ tác động giao dịch mới phù hợp; đơn cũ dùng căn cứ lịch sử, trừ điều chỉnh riêng có thẩm quyền |

### 11.2. Mười tám tiêu chí nghiệm thu

1. **Nhiều nhóm thuế:** Với dữ kiện mục 7, tiền hàng trước mã 1.200.000đ, sau mã chưa thuế 1.100.000đ, thuế hàng 72.000đ; không có tỷ lệ chung thay thế ba nhóm hàng.
2. **Phí có thuế riêng:** G-S1 gồm thuế là 11.000đ, G-S2 là 52.500đ; tổng phí 63.500đ và tổng nghĩa vụ 1.235.500đ.
3. **Ngưỡng đúng phạm vi:** Hạ tiền S1 dưới ngưỡng và tăng S2 để tổng giỏ vẫn cao; V100 không được kích hoạt nhờ phần S2.
4. **Biên giảm phí:** Dữ liệu độc lập có cơ sở S1 sau mã bằng 900.000đ được giảm; 899.999đ không được giảm, các điều kiện khác giữ nguyên.
5. **Cơ sở gồm thuế:** Thành phần 110.000đ gồm thuế mẫu 10% được tách thành 100.000đ và 10.000đ, tổng vẫn 110.000đ.
6. **Phân biệt trạng thái thuế:** Dữ kiện chưa đủ không bị biến thành nhóm 0%; giao diện và dấu vết nêu đúng trạng thái cần bổ sung/kiểm tra.
7. **Phí chưa biết:** Nếu G-S2 chưa báo được phí, hệ thống không gọi phần tổng đã biết là tổng cuối và không nhận thu theo tổng thiếu phí bắt buộc.
8. **Nguồn tiền:** Số dư 100.000đ làm phần thẻ còn 1.135.500đ, không thay giảm hàng, cơ sở thuế hay tổng nghĩa vụ.
9. **Thay đổi giỏ:** Bỏ L2 trước cam kết tạo tổng mới 945.500đ và hiển thị mất V100/giảm phí; xác nhận cũ không tự cho phép thu tổng mới.
10. **Phản hồi cũ:** Đổi D1 sang D2 rồi nhận báo phí D1 muộn không ghi đè bản D2; thuế, phí và địa chỉ của bản xác nhận khớp nhau.
11. **Nhóm giao:** Tách kiện nội bộ sau nhận không tự tăng phí khách; đổi dịch vụ có phát sinh tiền cần quy trình thay đổi có căn cứ riêng.
12. **Phần dư:** Ca X/Y mục 8 cho tổng thuế 1 theo chính sách nhóm; phân bổ ổn định 1/0 và tổng chi tiết bằng tổng nhóm.
13. **Chiếc cuối:** Hai giỏ tranh một B chỉ có tối đa một chiếc được chấp nhận; nhánh thua không để giữ treo hoặc thu tiền toàn giỏ.
14. **Gửi lại:** Gửi lại cùng mã/nội dung đã thành công trả đúng đơn, không thêm nhóm giao, giữ tồn, lượt mã hoặc khoản thu.
15. **Xung đột nội dung:** Cùng mã nhưng đổi địa chỉ hoặc lượng bị nhận diện; không tái dùng xác nhận tiền cũ.
16. **Trả một phần:** Nhánh 9.1 hoàn một L1 đúng 297.000đ qua thẻ sau khi có bằng chứng thành công; thu ròng còn 938.500đ, phần phí bảo lưu đúng giả định.
17. **Hủy một nhóm:** Nhánh 9.2 độc lập hoàn 252.500đ, gồm số dư 100.000đ và thẻ 152.500đ; phần giữ cho S1 là 983.000đ.
18. **Không hoàn lặp:** Khi yêu cầu/kết quả hoàn hoặc yêu cầu trả cùng lượng bị gửi lại, quyền hoàn và lũy kế không tăng lần hai; khoản chưa rõ kết quả không bị gọi là đã hoàn.

Bằng chứng cần có: phiên bản giỏ/ngữ cảnh, tập dòng của từng nhóm, nguồn giá và chính sách, các mốc tiền trước/sau giảm, phân bổ phần dư, mã báo phí, tổng khách đã xác nhận, kết quả giữ quyền và các tham chiếu thu/hoàn. Một ảnh màn hình tổng đúng không thay được bằng chứng từng thành phần.

## Lỗi thường gặp và cách sửa

| Nhầm lẫn | Hậu quả nghiệp vụ | Cách sửa |
|---|---|---|
| Lấy tổng giỏ nhân một mức thuế | Sai nhóm hàng hoặc cộng trùng vào giá đã gồm thuế | Giữ cơ sở và nhóm của từng thành phần, tổng hợp sau |
| Cùng phần trăm thì cùng nhóm | Mất phạm vi chủ thể, địa bàn hoặc cách làm tròn | Chốt khóa nhóm đầy đủ và có ca cùng tỷ lệ khác phạm vi |
| Không biết địa chỉ nghĩa là thuế/phí bằng 0 | Khách xác nhận tổng thấp không có căn cứ | Phân biệt chưa xác định, ước tính và đã đủ xác nhận |
| Mọi mã đều giảm tiền hàng | Mã giảm phí làm sai thuế hàng hoặc ngưỡng | Tách quyền giảm hàng, giảm phí và nguồn thanh toán |
| Dùng tổng lớn nhất để xét ngưỡng | Hàng ngoài phạm vi giúp nhận quyền trái chính sách | Đặt tên tập đóng góp và tầng tiền, kiểm thử biên |
| Chia giảm đều cho mọi dòng | Dòng không hưởng bị giảm hoặc hoàn sai tiền | Phân bổ vào đúng tập hưởng với tỷ trọng đã chọn |
| Mỗi lần tách kiện tạo thêm phí/giảm | Khách bị thu trùng hoặc cửa hàng giảm vượt quyền | Tách quyết định vận hành khỏi khoản đã cam kết |
| Cộng báo phí mới với thuế cũ | Tổng lai không thuộc một ngữ cảnh thật | Gắn toàn bộ thành phần với bản tính và hiệu lực |
| Làm tròn lúc nào tiện thì làm | Chi tiết lệch tổng, trả nhiều lần vượt thu | Chọn cấp làm tròn, phân bổ dư và lưu căn cứ lịch sử |
| Dùng giỏ còn lại để hoàn đơn cũ | Thu hồi ưu đãi ngoài chính sách, hoàn sai thuế/phí | Tách tái tính trước nhận với xử lý lịch sử sau mua |
| Nguồn trả tiền là giảm giá | Thổi phồng lợi ích và mất quyền hoàn đúng nguồn | Đối chiếu nghĩa vụ với các nguồn tiền riêng |
| Gửi yêu cầu là đã thu/đã hoàn | Thông báo sai và dễ nhân đôi tiền khi gửi lại | Theo dõi nghĩa vụ, yêu cầu và kết quả thực tế bằng tham chiếu |

## Bài thực hành

### Bài 1. Một ngưỡng đạt nhưng ngưỡng phí không đạt

Giỏ thử nghiệm dùng VND, tất cả giá chưa thuế; không có giảm dòng. A của S1 có lượng hai, đơn giá 200.000đ, thuế mẫu 10%. B của S1 có lượng một, giá 300.000đ, thuế mẫu 5%. C của S2 có lượng một, giá 100.000đ, thuế mẫu 0%.

Mã giảm 70.000đ chỉ cho hàng S1, xét ngưỡng 700.000đ trước mã và phân bổ tỷ lệ theo giá trị. G-S1 có phí 30.000đ chưa thuế, giảm tối đa 20.000đ nếu tiền S1 sau mã chưa thuế từ 650.000đ; phí sau giảm có thuế mẫu 10%. G-S2 có phí 20.000đ, không giảm, thuế mẫu 0%. Không có khoản khác. Khách dùng số dư 50.000đ phân bổ vào C, phần còn lại bằng thẻ. Đơn đã giao đủ, một A được chấp thuận trả, ưu đãi phần giữ được bảo lưu và phí đã thực hiện không hoàn.

1. Xác định V70 có áp dụng không và phân bổ giảm theo dòng.
2. Tính thuế hàng, phí và tổng nghĩa vụ; ghi nguồn trả.
3. Giải thích vì sao đạt ngưỡng mã không có nghĩa đạt ngưỡng giảm phí.
4. Tính khoản hoàn một A theo lịch sử và thu ròng sau hoàn thành công.

<details>
<summary>Hướng tự đối chiếu Bài 1</summary>

1. S1 trước mã bằng 700.000đ, đạt biên. A nhận 40.000đ giảm, B nhận 30.000đ; C không hưởng. Cơ sở A 360.000đ, B 270.000đ, C 100.000đ.
2. Thuế A 36.000đ, B 13.500đ, C 0đ. Tiền hàng gồm thuế lần lượt 396.000đ, 283.500đ, 100.000đ, tổng 779.500đ. G-S1 không được giảm nên gồm thuế là 33.000đ; G-S2 là 20.000đ. Tổng nghĩa vụ 832.500đ. Nguồn số dư 50.000đ và thẻ 782.500đ.
3. Ngưỡng mã xét S1 trước mã 700.000đ, còn giảm phí xét S1 sau mã 630.000đ, thấp hơn 650.000đ. Hai điều kiện dùng hai tầng tiền khác nhau. Không lấy cả giỏ hoặc tiền gồm thuế để thay cơ sở.
4. Một A có cơ sở sau giảm 180.000đ, thuế 18.000đ, thực trả 198.000đ. Hoàn thẻ 198.000đ; số dư vẫn gắn C giữ lại. Thu ròng 634.500đ, bằng A còn lại 198.000đ + B 283.500đ + C 100.000đ + phí 53.000đ. Không tính lại ngưỡng khi hoàn theo chính sách đã cho.

</details>

### Bài 2. Cùng tỷ lệ nhưng khác cơ sở và một khoản phí chưa biết

X của S1 có giá **đã gồm thuế** 110.000đ, tỷ lệ mẫu 10%. Y của S2 có giá **chưa thuế** 100.000đ, tỷ lệ mẫu 10%. Mỗi món lượng một, không giảm. Phí S1 đã xác định 15.000đ với thuế mẫu 0%. Phí S2 bắt buộc phụ thuộc địa chỉ nhưng chưa được báo; không có nguồn tiền khác ngoài thẻ.

Sau khi khách bổ sung đúng địa chỉ, phí S2 được báo 22.000đ **đã gồm thuế mẫu 10%**, còn hiệu lực và được khách xác nhận. Không có khoản khác, không đổi giá hàng.

1. Trước khi có phí S2, tính được những thành phần nào và có được gọi 235.000đ là tổng cuối không?
2. Sau khi có phí S2, tách cơ sở/thuế của từng thành phần và xác định tổng.
3. Đề xuất một ca ngăn lỗi cộng thuế hai lần và một ca ngăn phản hồi địa chỉ cũ.
4. Giải thích vì sao cùng 10% không đủ để gộp X, Y và phí S2 thành một nhóm không phân biệt.

<details>
<summary>Hướng tự đối chiếu Bài 2</summary>

1. X tách thành cơ sở 100.000đ và thuế 10.000đ, tổng 110.000đ. Y có cơ sở 100.000đ, thuế 10.000đ, tổng 110.000đ. Cộng phí S1 đã biết tạo phần tiền đã biết 235.000đ. Đây không phải tổng cuối vì phí S2 bắt buộc còn chưa rõ; không nhận thu 235.000đ như một tổng đầy đủ.
2. Phí S2 tách thành cơ sở 20.000đ, thuế 2.000đ, tổng 22.000đ. Tổng cơ sở hàng/phí là 235.000đ, tổng thuế 22.000đ, tổng nghĩa vụ 257.000đ, toàn bộ qua thẻ. Không cộng thêm 2.200đ vào phí 22.000đ đã gồm thuế.
3. Ca thứ nhất cho X 110.000đ và chứng minh tổng hàng X vẫn 110.000đ, không thành 121.000đ. Ca thứ hai đổi địa chỉ D1 sang D2 rồi cho báo phí D1 đến sau: bản xác nhận D2 không bị thay bằng phí hoặc thuế của D1; phiên bản và tham chiếu phải khớp.
4. X và Y khác người bán và cơ sở giá; phí S2 là loại thành phần riêng. Phải dùng khóa nhóm và chính sách làm tròn đã chốt, giữ nguồn và loại thành phần. Có thể cộng tổng thuế để trình bày, nhưng không được đánh mất chi tiết cần cho nghĩa vụ và hoàn từng phần.

</details>

### Bài 3. Chứng minh tổng đúng chưa đủ để chấp nhận giỏ

Bài độc lập dùng VND, giá chưa thuế và không có giảm dòng: L1 của S1 gồm hai A giá 300.000đ/chiếc, thuế mẫu 10%; L2 của S1 gồm một B giá 400.000đ, thuế mẫu 5%; L3 của S2 gồm một C giá 200.000đ, thuế mẫu 0%. Mã V100 giảm 100.000đ cho hàng S1 trước mã từ 900.000đ, phân bổ theo tiền nền; phí S1 là 30.000đ chưa thuế, được giảm 20.000đ nếu tiền S1 sau mã chưa thuế từ 900.000đ, thuế phí 10%; phí S2 là 50.000đ chưa thuế, không giảm, thuế phí 5%. Địa chỉ, quyền và báo phí đã xác định; không có khoản khác. Khách dùng số dư 100.000đ gắn L3, còn lại thẻ. Sau mua bảo lưu ưu đãi phần giữ; phí dịch vụ đã thực hiện không hoàn.

Trước điểm nhận, B chỉ còn một chiếc. Hai khách K1/K2 độc lập cùng xác nhận tổng 1.235.500đ; chính sách nguyên giỏ, mã đủ quyền cho cả hai nếu hàng được nhận. K1 thắng B thành O1; K2 không có B. K1 gửi lại R1 cùng nội dung hai lần. O1 thu đủ và giao đủ; sau đó chấp thuận trả một L1, chưa có hoàn trước. RF1 đang chờ rồi kết quả thành công 297.000đ tới hai lần.

1. Nêu bất biến về lượng, đơn, giữ quyền và tiền cho K1/K2.
2. Nếu K2 muốn mua phần còn lại, cần quyết định và bản tiền nào trước khi tạo đơn?
3. Nêu kết quả của R1 gửi lại và của cùng R1 nhưng đổi địa chỉ.
4. Phân biệt ba trạng thái tiền của RF1 và nêu lũy kế hoàn, thu ròng cuối cùng.

<details>
<summary>Hướng tự đối chiếu Bài 3</summary>

1. Chỉ một chiếc B được cam kết. O1 có đúng các dòng/lượng đã nhận và tổng 1.235.500đ. Yêu cầu nguyên giỏ của K2 không thành đơn nhận một phần, không thu tiền và không để các giữ tồn/lượt mã của lần thất bại bị treo. Tổng xem trước đúng không thay thế kiểm tra tại điểm nhận.
2. Cần khách chủ động chọn giỏ không có B/L2, tính lại theo dữ kiện hiện hành rồi xác nhận. Với các đầu vào khác còn đúng như nhánh 7.5, tổng là 945.500đ, mất V100 và giảm phí S1; không đặt thay khách theo tổng cũ. Nếu đầu vào khác cũng đổi, phải dùng kết quả mới tương ứng chứ không mặc định con số này luôn còn hiệu lực.
3. Cùng R1/cùng nội dung trả về O1, không thêm đơn, nhóm giao, giữ hàng, lượt mã hoặc khoản thu. R1 với địa chỉ khác là xung đột nội dung, không được hưởng xác nhận cũ; ý định mới cần một lần xác nhận phù hợp.
4. Khi chấp thuận: có nghĩa vụ hoàn 297.000đ. Khi RF1 đang xử lý: chưa được gọi là hoàn thành công, tra soát cùng tham chiếu. Khi có xác nhận thành công: lũy kế hoàn 297.000đ một lần, qua thẻ; thông báo lặp không tăng tiền. Thu ròng cuối cùng là 938.500đ theo lịch sử và chính sách nhánh 9.1.

</details>

### Bài 4. Thiết kế hợp đồng nhiều cơ sở giá và hai nhánh sau mua

Giỏ thử nghiệm mới dùng VND, đơn vị thu tiền 1đ, không có khoản ngoài các dữ kiện sau. D của S1 có ba chiếc, mỗi chiếc 110.000đ **đã gồm thuế mẫu 10%**. E của S2 có một chiếc, giá 200.000đ **chưa gồm thuế mẫu 5%**. Không có giảm dòng. Mã P33 giảm 33.000đ đã gồm thuế, chỉ cho D nếu tiền hàng S1 trước mã đã gồm thuế từ 330.000đ; phân bổ đều cho ba chiếc D, tách thuế sau giảm. G-S1 thu phí 20.000đ chưa thuế mẫu 10%; được giảm 10.000đ chưa thuế nếu hàng S1 sau mã đã gồm thuế từ 300.000đ. G-S2 thu phí 10.500đ đã gồm thuế mẫu 5%, không giảm. Mọi ngưỡng đều nhận dấu bằng.

Báo phí G-S2 ban đầu chưa có; sau đó địa chỉ H2 nhận báo phí đúng dữ kiện trên, còn hiệu lực. Một phản hồi cho H1 đến sau. Khách chọn số dư 60.000đ phân bổ vào E; phần còn lại dùng thẻ. Trước nhận cần xác nhận đầy đủ; sau nhận bảo lưu ưu đãi phần giữ. Xét hai nhánh **độc lập** bắt đầu từ cùng đơn gốc đã thu đủ: (a) giao đủ rồi chấp thuận trả một D, phí đã thực hiện không hoàn; (b) hủy trọn E/G-S2 trước dịch vụ, được hoàn cả hàng và phí nhóm. Không có hoàn trước ở mỗi nhánh.

1. Lập bảng cơ sở, thuế và tổng của D, E, G-S1, G-S2; xác định hai ngưỡng và hai nguồn trả. Nêu lỗi nếu dùng 330.000đ trước mã để xét giảm phí S1.
2. Viết kết quả trước khi có phí G-S2 và khi H1 phản hồi muộn; chỉ rõ điều kiện để bản H2 được xác nhận.
3. Tính nghĩa vụ hoàn, nguồn hoàn và phần giữ của từng nhánh độc lập; giải thích vì sao không chạy lại ngưỡng phí khi trả D.
4. Viết ba tiêu chí Given–When–Then: biên ngưỡng phí độc lập 300.000đ/299.999đ; hai người tranh chiếc E cuối với chính sách nguyên giỏ; kết quả hoàn chưa rõ rồi gửi lại.

<details>
<summary>Đáp án gợi ý Bài 4</summary>

1. D trước mã 330.000đ nên đủ P33. Sau giảm còn 297.000đ, tách cơ sở 270.000đ và thuế 27.000đ; mỗi D thực trả 99.000đ. E có cơ sở 200.000đ, thuế 10.000đ, tổng 210.000đ. Ngưỡng giảm phí S1 dùng 297.000đ nên **không đạt**; G-S1 có cơ sở 20.000đ, thuế 2.000đ, tổng 22.000đ. G-S2 tách cơ sở 10.000đ và thuế 500đ, tổng 10.500đ. Tổng cơ sở 500.000đ, thuế 39.500đ, nghĩa vụ **539.500đ**; số dư 60.000đ và thẻ 479.500đ. Dùng 330.000đ sai tầng sẽ giảm phí S1 trái quyền, làm tổng hụt 11.000đ gồm thuế.
2. Khi thiếu phí G-S2, phần biết là 297.000 + 210.000 + 22.000 = **529.000đ**, chưa phải tổng cuối. Không gán khoản thiếu bằng 0 để thu tiền. H1 đến muộn không thay phí, địa chỉ hoặc kết luận thuế của H2. H2 chỉ được xác nhận khi đủ lựa chọn bán, dữ kiện thuế/phí bắt buộc, phiên bản và hiệu lực cùng khớp; sau xác nhận vẫn phải kiểm quyền hàng/ưu đãi tại điểm nhận.
3. Nhánh (a): hoàn một D gồm cơ sở 90.000đ và thuế 9.000đ, tổng **99.000đ qua thẻ**; số dư vẫn ở E. Phần giữ **440.500đ** = hai D 198.000đ + E 210.000đ + phí 32.500đ. Ngưỡng và phí lịch sử không bị tính lại theo giỏ còn giữ vì chính sách bảo lưu đã cho. Nhánh (b) bắt đầu lại từ đơn gốc: hoàn E 210.000đ + G-S2 10.500đ = **220.500đ**, gồm số dư 60.000đ và thẻ 160.500đ; giữ S1 **319.000đ** = D 297.000đ + G-S1 22.000đ. Hai kết quả không cộng dồn thành một lịch sử.
4. **Biên:** Given dữ liệu kiểm thử độc lập có cơ sở ngưỡng phí sau mã đã xác định, các điều kiện khác đạt; When cơ sở bằng 300.000đ thì Then giảm 10.000đ chưa thuế, phí gồm thuế 11.000đ; với 299.999đ thì không giảm, phí gồm thuế 22.000đ. Đây là ca thử hợp đồng ngưỡng, không thay tiền của đơn gốc ở câu 3. **Chiếc cuối:** Given hai giỏ độc lập và E chỉ còn một; When cùng gửi nhận; Then tối đa một E được cam kết, nhánh nguyên giỏ thua không tự thành đơn một phần, không thu và không giữ treo quyền. **Hoàn chưa rõ:** Given nghĩa vụ nhánh (a) 99.000đ đã gửi nhưng chưa biết kết quả; When yêu cầu/kết quả được gửi lại; Then tra soát cùng tham chiếu, không nhân đôi quyền hoàn, chỉ ghi đã hoàn khi có bằng chứng thành công một lần.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao hai dòng cùng tỷ lệ thuế nhưng cùng nhóm giao chưa đủ điều kiện gộp thành một nhóm tính thuế?
2. Một tổng đã có số tiền và đồng tiền có chắc đã đủ để khách xác nhận không? Cần thêm loại bằng chứng nào?
3. Vì sao giảm phí giao và dùng số dư không thể cùng được xử lý như giảm tiền hàng?
4. Khi tách một kiện thành hai kiện sau nhận đơn, điều gì quyết định có được tăng số tiền khách phải trả?
5. Vì sao tổng thuế theo nhóm đã đúng vẫn có thể làm hoàn từng phần sai?
6. Nếu đang chờ kết quả hoàn của một dòng, có thể tạo yêu cầu hoàn mới để tránh chậm cho khách không?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Tỷ lệ chỉ là một thuộc tính. Chủ thể bán, địa bàn, phân loại, cơ sở gồm/chưa thuế và cấp làm tròn còn phải khớp theo hợp đồng. Nhóm giao phục vụ đáp ứng, không tự quyết định phạm vi thuế; mất các chiều này có thể làm tổng hoặc khoản hoàn không tái hiện được.
2. Không. Cần chứng minh các thành phần bắt buộc đã đủ, đúng dòng/lượng, ngữ cảnh và phiên bản, còn hiệu lực và có mức chắc chắn phù hợp. Số tiền phần đã biết hoặc ước tính không trở thành tổng cuối chỉ vì có thể cộng thành một số.
3. Giảm phí chỉ thay thành phần phí đủ quyền và phần thuế liên quan theo chính sách; nó không tự giảm hàng. Số dư trả nghĩa vụ đã có, không làm giảm cơ sở thuế. Trộn ba loại sẽ sai ngưỡng, đếm ưu đãi hai lần hoặc hoàn sai nguồn.
4. Hợp đồng và quyết định thay đổi có thẩm quyền, không phải số kiện nội bộ. Nếu cửa hàng đã nhận cam kết không thu thêm, việc tách phục vụ vận hành không tạo quyền thu mới. Khách chọn dịch vụ khác có phát sinh tiền cần báo giá và xác nhận riêng.
5. Nếu không giữ phân bổ tới thành phần/lượng, mỗi lần trả có thể làm tròn lại cùng phần lẻ hoặc chia lại khoản giảm. Lưu quy tắc và kết quả ổn định, theo dõi lượng/quyền đã xử lý giúp tổng hoàn cộng phần giữ luôn đối chiếu được với bản gốc.
6. Không tạo nghĩa vụ độc lập chỉ vì chưa rõ kết quả. Cần tra soát hoặc thử lại có kiểm soát trên cùng nghĩa vụ/tham chiếu; phần tiền chưa rõ vẫn phải được giữ khỏi quyền hoàn mới để tránh thành công hai lần. Thông báo cho khách đúng trạng thái và chỉ ghi hoàn thành công sau bằng chứng.

</details>

## Checklist nghiệm thu

- [ ] Mỗi dòng giữ đúng biến thể, chào bán, nhà bán, lượng/đơn vị và nguồn giá; không ghép giá với phương án giao của lựa chọn khác.
- [ ] Nhóm thuế, nhóm đáp ứng, tập đóng góp/hưởng ưu đãi và nguồn trả được định nghĩa riêng, có ca cùng tỷ lệ nhưng khác phạm vi.
- [ ] Tách đúng cơ sở đã gồm/chưa gồm thuế cho cả hàng và phí; kiểm thử không cộng trùng thuế vào số đã gồm.
- [ ] Mỗi ngưỡng chỉ rõ tập dòng, tầng tiền, phần thuế/phí được tính, dấu bằng và phụ thuộc; không dùng chính khoản giảm đang xét tạo vòng lặp.
- [ ] Khoản giảm hàng/giảm phí chỉ áp một lần trên đúng tập hưởng; nguồn trả tiền không bị ghi thành ưu đãi.
- [ ] Bản tiền phân biệt thiếu dữ kiện, lỗi báo giá, ước tính và đủ xác nhận; khoản bắt buộc chưa biết không bị coi bằng 0.
- [ ] Thay địa chỉ/dịch vụ/lượng làm mới đúng thành phần; phản hồi cũ không tạo bản lai thuế mới với phí cũ.
- [ ] Tổng từng dòng/nhóm, thuế, phí và nguồn trả đối chiếu được; phần dư có khóa phân bổ ổn định và được lưu đủ để trả từng lượng.
- [ ] Tách kiện vận hành sau nhận không tự tăng phí hoặc nhân đôi giảm phí; thay đổi có nghĩa vụ mới có căn cứ và xác nhận riêng.
- [ ] Hai khách tranh chiếc cuối và yêu cầu gửi lại không làm vượt lượng, tạo thêm nhóm, dùng trùng mã hoặc thu lặp.
- [ ] Trả một phần và hủy trọn nhóm dùng đúng nhánh lịch sử, thành phần phí, lượng và nguồn tiền gốc; không cộng các ca độc lập.
- [ ] Nghĩa vụ/yêu cầu/kết quả thu-hoàn được phân biệt; khoản chưa rõ có đối soát cùng tham chiếu và không làm tăng quyền hoàn lần hai.

## Kết luận

Giỏ nhiều nhóm thuế và điều kiện phí cần một mô hình nhiều phạm vi nhưng một kết quả đối chiếu được. Trước hết phải xác định đúng lựa chọn bán và dữ kiện, sau đó đặt tên cơ sở của từng phép xét, phân bổ giảm vào đúng tập hưởng, tính thuế/phí theo hợp đồng riêng rồi mới cộng nghĩa vụ và chia nguồn trả. Phần chưa rõ phải tiếp tục mang trạng thái chưa rõ, không biến thành số không cho thuận tiện.

Sau khi giao dịch đã được nhận, bản tiền lịch sử trở thành căn cứ cho từng lượng hủy hoặc trả. Nếu có thể chứng minh đồng thời tổng hàng, thuế, phí, các nguồn trả, khoản hoàn và phần giữ lại mà không chạy lại chính sách mua mới, đặc tả đã đi xa hơn một công thức cộng tổng: nó đã bảo vệ được quyền lợi của từng phần đơn trong cả vòng đời.


## Tài liệu tham khảo

Các nguồn dưới đây dùng để đối chiếu mô hình dữ liệu và phân biệt thành phần tiền. Thuế suất, quy tắc ngưỡng, nhóm phí và chính sách hoàn trong bài vẫn là giả định của tình huống, không phải mặc định nền tảng hoặc tư vấn pháp luật thuế.

1. [Stripe — Specify product tax codes and tax behavior](https://docs.stripe.com/tax/products-prices-tax-codes-tax-behavior): Tra cách phân biệt mã thuế của hàng/phí vận chuyển và cơ sở giá gồm hoặc chưa gồm thuế.
2. [Stripe — Standalone Tax APIs](https://docs.stripe.com/tax/standalone-tax-api): Đối chiếu thành phần hàng, phí giao, ngữ cảnh địa chỉ và xử lý giao dịch/đảo giao dịch thuế độc lập với lớp thu tiền.
3. [Shopify Storefront API — CartDeliveryGroup](https://shopify.dev/docs/api/storefront/latest/objects/CartDeliveryGroup): Tra quan hệ giữa dòng giỏ, đích nhận, lựa chọn giao và phần giảm của một nhóm đáp ứng.
4. [Shopify Storefront API — CartCost](https://shopify.dev/docs/api/storefront/latest/objects/CartCost): Đối chiếu các thành phần tổng tiền và trạng thái ước tính theo ngữ cảnh người mua; không xem số ở giỏ là cam kết thanh toán đã hoàn tất.
