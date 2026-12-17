# Quan hệ giữa một đơn hàng với nhiều kho xuất và nhiều vận đơn

> **Trọng tâm bài học:** Truy một đơn qua lượng của từng dòng, nguồn kho, nội dung kiện và phạm vi từng vận đơn để xác định phần hàng còn mở. **Nguyên tắc cốt lõi:** Mọi lần chia nguồn, đổi nhãn hoặc gửi lại sự kiện phải bảo toàn nghĩa vụ hàng và COD; số hồ sơ tăng không được làm lượng phải giao hoặc tiền phải thu tự tăng theo.

## Mục tiêu học tập

- Phân biệt kho dự kiến, kho xuất thực tế, phần thực hiện, kiện, vận đơn và lần giao trong cùng một đơn.
- Lập quan hệ dòng đơn–lượng–kho–kiện–vận đơn để truy ngược từ bằng chứng giao về đúng phần nhu cầu.
- Kiểm chứng lượng còn hiệu lực khi chia nguồn, chuyển kho, tách đợt hoặc hủy phần chưa bàn giao.
- Tính riêng COD phân bổ, thực thu, đã nộp và chênh lệch khi một đơn có nhiều vận đơn.
- Viết tiêu chí nghiệm thu chặn xuất kép, thu trùng và cập nhật lùi khi thay mã hoặc đồng bộ sau mất kết nối.

## Bối cảnh và phạm vi

Một đơn hàng là một cam kết thương mại, nhưng hàng để thực hiện cam kết đó có thể nằm ở nhiều kho và được bàn giao cho vận chuyển vào nhiều đợt. Nếu chỉ lưu một “kho xuất” và một “mã vận đơn” trên đầu đơn, người vận hành sẽ mất dấu phần hàng xuất sau, không biết vận đơn nào còn thiếu và dễ thu COD trùng cho cùng phần hàng.

Bài học tập trung vào quan hệ giữa **dòng đơn hàng, phần hàng được giao cho từng kho, kiện thực tế và vận đơn**. Các chính sách, mã và số tiền trong ví dụ là giả định phục vụ học tập; không phải quy định chung của mọi doanh nghiệp hoặc định nghĩa pháp lý của vận đơn.

## 1. Vì sao một đơn không nhất thiết chỉ có một kho và một vận đơn?

Có ít nhất ba quyết định khác nhau trong quá trình thực hiện đơn:

1. **Lấy hàng từ đâu:** kho nào có lượng hàng phù hợp, đủ điều kiện xuất và đáp ứng cam kết giao?
2. **Đóng thành những đơn vị nào:** phần hàng được đóng trong một kiện, nhiều kiện hay phải chờ gộp?
3. **Giao cho vận chuyển theo phạm vi nào:** các kiện được nhận cùng đợt, cùng dịch vụ và cùng vận đơn hay tách thành các đợt độc lập?

Ba quyết định không có cùng thời điểm và không đồng nghĩa với nhau. Chọn kho chưa phải đã lấy hàng; đóng kiện chưa phải hãng đã nhận; tạo vận đơn chưa chứng minh đã xuất khỏi kho.

| Tình huống thực tế | Quan hệ có thể phát sinh | Điều cần phân tích |
| --- | --- | --- |
| Kho A thiếu một phần SKU, kho B còn hàng | Một dòng đơn được chia lượng cho hai kho | Lượng nào thuộc kho nào, ai được phép thay đổi phân bổ |
| Một kho có hàng sẵn và hàng chờ xử lý | Một kho xuất cùng đơn qua nhiều đợt, nhiều vận đơn | Đợt nào còn chờ, người nhận có được nhận từng phần không |
| Hàng cần bao bì hoặc dịch vụ khác nhau | Một kho tạo nhiều kiện, có thể nhiều vận đơn | Đơn vị tách là kiện, dòng hàng hay dịch vụ; không chỉ dựa vào kích thước |
| Doanh nghiệp yêu cầu giao cùng một lần | Nhiều kho chuyển nội bộ về điểm gom trước giao cuối | Chứng từ chặng nội bộ khác vận đơn giao khách; ai xác nhận đã gom đủ |
| Kho ban đầu không thực hiện được trước bàn giao | Phần chưa xuất được phân bổ lại | Phải giải phóng phân bổ cũ trước khi kích hoạt phần thay thế |

**Không có quy tắc phổ quát “mỗi kho một vận đơn” hoặc “mỗi kiện một vận đơn”.** Số vận đơn phụ thuộc cách hãng tiếp nhận hàng, chính sách dịch vụ, thời điểm sẵn sàng và khả năng theo dõi nhiều kiện. Yêu cầu nghiệp vụ phải chốt các điều kiện này thay vì suy từ cấu trúc màn hình có sẵn.

## 2. Đọc đúng các lớp đối tượng

### 2.1. Đơn hàng và dòng đơn

Đơn hàng chứa nhu cầu đã được chấp nhận của khách. Dòng đơn xác định sản phẩm, số lượng, đơn vị tính và các thuộc tính cần phân biệt như biến thể, lô hoặc yêu cầu bảo quản nếu có.

Hai dòng cùng SKU không nhất thiết được gộp: chúng có thể khác giá, chương trình bán, người nhận, hạn giao hoặc điều kiện thực hiện. Khi lần ngược từ kiện về đơn, cần về **đúng mã dòng**, không chỉ đối chiếu SKU và tên hàng.

### 2.2. Phần thực hiện tại kho

Phần thực hiện là phạm vi công việc được giao cho một nguồn hàng: dòng nào, lượng bao nhiêu, từ kho nào, trong phiên bản phân bổ nào. Tên gọi thực tế có thể là lệnh xuất, yêu cầu hoàn tất đơn hoặc phiếu xử lý. Bài này dùng tên trung lập **phần thực hiện** để không đồng nhất chứng từ của các hệ thống khác nhau.

Cần phân biệt hai dữ kiện:

- **Kho dự kiến:** nguồn được chọn trong kế hoạch, còn có thể đổi khi chưa bàn giao theo quy tắc.
- **Kho xuất thực tế:** nơi phần hàng đã được xác nhận xuất và bàn giao. Dữ kiện lịch sử này không được sửa thành kho mới để che một lần đổi kế hoạch.

Nếu hàng đi từ kho A sang kho B rồi mới giao khách, A là nguồn của chặng điều chuyển, B có thể là kho xuất của chặng giao cuối. Không gọi mọi điểm quét trung gian là “kho xuất đơn”.

### 2.3. Kiện, vận đơn và lần giao

| Đối tượng | Câu hỏi nó trả lời | Quan hệ cần lưu |
| --- | --- | --- |
| Kiện | Đơn vị vật lý nào đang được giữ, quét và bàn giao? | Nội dung kiện theo mã dòng đơn và số lượng; nguồn đóng gói |
| Vận đơn | Phạm vi hàng nào được đơn vị vận chuyển nhận xử lý theo một yêu cầu vận chuyển? | Danh sách kiện, đối tác, tài khoản dịch vụ, chặng và nguồn nhận |
| Lần giao | Lần thực hiện việc giao cho người nhận nào đang được xét? | Đúng vận đơn/kiện, người thực hiện, kết quả và bằng chứng giao |

Một vận đơn nhiều kiện có thể giao một phần, hoặc dịch vụ có thể bắt buộc giao cả bộ. Điều này phải được chốt với nhà vận chuyển. Chỉ biết “vận đơn đã giao” mà không biết phạm vi kiện được xác nhận là chưa đủ để cập nhật dòng đơn.

Trong bài, “vận đơn” là hồ sơ vận chuyển với mã theo dõi được doanh nghiệp sử dụng. Không mặc định mã này là GSIN, GINC, mã đơn bán hoặc số chứng từ có cùng ý nghĩa pháp lý ở mọi phương thức vận tải. GS1 phân biệt định danh đơn vị logistics với các nhóm hàng phục vụ shipment/consignment; sự phân biệt đó giúp tránh lấy một mã để đại diện tất cả các lớp.

## 3. Mô hình quan hệ để truy từ đơn tới từng phần hàng

Một cấu trúc dễ kiểm tra gồm hai bảng nối quan trọng:

- **Phân bổ dòng đơn–phần thực hiện:** dòng đơn nào, giao kho nào, lượng bao nhiêu, còn hiệu lực hay đã được thay thế.
- **Nội dung kiện:** kiện nào chứa phần nào của từng dòng đơn, lượng thực đóng bao nhiêu và thuộc phần thực hiện nào.

Vận đơn liên kết tới các kiện trong phạm vi hãng tiếp nhận; lần giao và POD liên kết tới phạm vi được bàn giao cuối. Không nối thẳng vận đơn với toàn bộ đơn rồi suy rằng mọi dòng đều đã đi.

```mermaid
flowchart TD
    O["Đơn hàng DH-7301"] --> L["Các dòng đơn L1, L2, L3"]
    L --> F1["Phần thực hiện tại kho HN"]
    L --> F2["Phần thực hiện tại kho BN"]
    F1 --> P1["Kiện K1 và K2, có lượng theo dòng"]
    F2 --> P2["Kiện K3 và K4, có lượng theo dòng"]
    P1 --> W1["Vận đơn VD-HN-01"]
    P2 --> W2["Vận đơn VD-BN-01: K3"]
    P2 --> W3["Vận đơn VD-BN-02: K4, đợt sau"]
    W1 --> D["Lần giao và bằng chứng theo phạm vi kiện"]
    W2 --> D
    W3 --> D
    D --> S["Tổng hợp kết quả từng dòng và COD"]
```

Sơ đồ minh họa quan hệ dự kiến. K4 chỉ được coi đã bàn giao khi có xác nhận nhận thực tế; nhánh có vận đơn không tự tạo sự kiện xuất kho.

### 3.1. Số lượng quan hệ không nên bị cố định sai

Trong phạm vi một đơn:

- Một dòng có thể chưa được phân bổ, được phân bổ một phần hoặc được chia qua nhiều kho.
- Một kho có thể thực hiện nhiều dòng và tạo nhiều đợt xuất cho cùng đơn.
- Một vận đơn có thể chứa một hoặc nhiều kiện nếu dịch vụ hỗ trợ.
- Một kiện có thể chứa nhiều dòng; một dòng có thể nằm trong nhiều kiện.
- Một lần giao có thể chỉ xác nhận một tập con của các kiện được phép giao tách.

Một số mô hình còn gộp hàng của nhiều đơn vào cùng lô vận chuyển. Khi đó phải giữ các bảng nối nhiều–nhiều và quy tắc tách bằng chứng/tiền của từng đơn. **Ví dụ trong bài không gộp nhiều đơn trên cùng vận đơn**, để tập trung vào một đơn xuất từ nhiều kho; đây là giới hạn của ví dụ, không phải giới hạn áp đặt cho mọi hệ thống.

### 3.2. Các trường nghiệp vụ tối thiểu

| Nhóm thông tin | Dữ kiện cần có | Quyết định mà dữ kiện hỗ trợ |
| --- | --- | --- |
| Dòng đơn | Mã đơn, mã dòng, SKU, đơn vị tính, lượng được chấp nhận, lượng hủy được duyệt | Còn phải thực hiện bao nhiêu theo từng dòng |
| Phân bổ | Mã phần thực hiện, kho dự kiến, mã dòng, lượng, phiên bản, hiệu lực | Phần hàng đang do kho nào chịu trách nhiệm chuẩn bị |
| Kiện | Mã kiện, nguồn đóng, nội dung theo dòng, lượng, tình trạng | Hàng nào nằm trong đơn vị vật lý đang được quét |
| Vận chuyển | Mã vận đơn, nhà vận chuyển, tài khoản dịch vụ, chặng, kiện thuộc phạm vi | Truy đúng hồ sơ, không nhầm mã của hai hãng hoặc hai tài khoản |
| Bàn giao | Bên giao, bên nhận, thời điểm, tập kiện được chấp nhận, bằng chứng và ngoại lệ | Ai đang giữ phần hàng thực tế |
| Giao cuối | Mã lần giao, kiện/dòng lượng xác nhận, POD, kết quả và lý do | Phần nào đã giao, phần nào cần giao lại hoặc hoàn |
| COD | Phương án phân bổ đã duyệt, khoản phải thu theo phần, khoản thực thu, bảng kê nộp | Còn phải thu, đã thu, đã nộp và lệch ở đâu |

Không nhất thiết biến mỗi nhóm thành một ứng dụng riêng. Điều quan trọng là người vận hành có thể đối chiếu và giải thích quan hệ, kể cả khi thông tin đi qua hệ thống bán hàng, kho và hãng vận chuyển khác nhau.

## 4. Giữ đúng số lượng khi chia nguồn và chia vận đơn

### 4.1. Kiểm tra theo mã dòng và đơn vị tính

Tại thời điểm lập kế hoạch, với từng dòng:

```text
Lượng cần thực hiện = Lượng đặt được chấp nhận - Lượng hủy được duyệt

Tổng phân bổ còn hiệu lực + Lượng chưa phân bổ = Lượng cần thực hiện
```

Ở đây, phân bổ còn hiệu lực bao gồm phần thực hiện được giữ làm căn cứ cho lượng đã xuất; không được xóa phần đó khỏi quan hệ chỉ vì kho đã làm xong. Nếu hệ thống gọi “phân bổ mở” chỉ là phần chưa xuất, phải dùng công thức riêng phù hợp, không đem hai nghĩa trộn vào một báo cáo.

Khi đã xuất, cần thêm các kiểm tra:

- Tổng lượng trong các kiện đã đóng cho một phần không vượt lượng được phép đóng của phần đó.
- Tổng lượng xác nhận bàn giao dựa trên các kiện được chấp nhận, không dựa trên số lần quét.
- Khi có tách/đóng lại kiện, nội dung kiện cũ và mới phải có hiệu lực theo thời điểm; không cộng cả hai như hai lần xuất.
- Quy đổi thùng, hộp, cái phải có quy tắc đã thống nhất. Không cộng “2 thùng” với “3 cái” thành “5 đơn vị” khi chưa biết hệ số.
- Kiện đang hoàn không trở lại tồn bán chỉ vì đã có lệnh hoàn. Việc nhận hoàn và đánh giá điều kiện hàng là mốc khác.

Không cộng số lượng ở các cột **đã đóng**, **đã xuất**, **đã giao** như ba nhóm độc lập: cùng một sản phẩm có thể đi qua cả ba mốc. Muốn đối chiếu tại một thời điểm, phải tạo các nhóm loại trừ nhau với định nghĩa rõ, ví dụ chưa xuất, đã xuất chưa giao, đã giao và hủy trước xuất; đồng thời tách các ngoại lệ hoàn/thay thế nếu có.

### 4.2. Đổi kho không phải thêm một nghĩa vụ mới

Giả sử L1 cần 3 cái, đã phân bổ HN 2 và BN 1. HN chỉ chuẩn bị được 1 cái; một cái chưa xuất được chuyển sang BN:

| Phiên bản | HN còn hiệu lực | BN còn hiệu lực | Tổng | Căn cứ |
| --- | ---: | ---: | ---: | --- |
| P1 | 2 | 1 | 3 | Phương án ban đầu |
| P2 | 1 | 2 | 3 | Thu hồi đúng 1 cái chưa xuất tại HN, giao BN phần thay thế |

P1 vẫn tồn tại trong lịch sử nhưng không được cộng với P2. Thay đổi phải xác định đúng lượng đã chuẩn bị, đã đóng và đã bàn giao. Nếu một cái đã được hãng nhận, không được coi nó là “chưa xuất” chỉ bằng cách sửa kho trên đơn.

Trước khi giao kho mới, cần có xác nhận phần cũ không tiếp tục được xuất, hoặc một cơ chế ngoại lệ có người chịu trách nhiệm ngăn xuất kép. Chỉ gửi thông báo “chuyển kho” trong khi kho cũ đang đóng chuyến là chưa đủ điều kiện.

## 5. Quy tắc tách, gộp và thay vận đơn

### 5.1. Chia một phần thực hiện thành nhiều vận đơn

Một kho có thể xuất hàng sẵn hôm nay và phần còn lại ngày sau. Việc tách phải trả lời:

- Khách có chấp nhận giao nhiều lần không? Có phần nào bắt buộc đi cùng không?
- Lượng nào đã được chuyển sang vận đơn thứ nhất, lượng nào còn chờ?
- Hạn giao áp dụng cho toàn đơn, từng dòng hay từng đợt?
- Phí và COD được phân bổ thế nào; khách nhìn thấy tổng và từng lần phải trả ra sao?
- Nếu vận đơn thứ nhất thất bại, vận đơn thứ hai có tiếp tục hay cần tạm giữ theo chỉ dẫn?

Tách vận đơn là tạo phạm vi vận chuyển, không tự tách đơn thương mại. Không phát sinh thêm số lượng bán chỉ vì số hồ sơ vận chuyển tăng.

### 5.2. Gộp tại điểm gom

Khi hai kho chuyển hàng về một điểm gom, cần tách hai mức:

1. Chặng nội bộ đưa đúng phần hàng đến điểm gom.
2. Chặng giao khách sau khi kiểm đếm, đóng gói và xác nhận đủ điều kiện xuất.

Một chứng từ điều chuyển đã nhận đủ không phải POD của khách. Nếu điểm gom đóng lại thành kiện mới, phải lưu quan hệ kiện nguồn–kiện đích và lượng theo dòng. Khi chưa nhận đủ một phần, người vận hành cần biết đang chờ gì; không che phần thiếu sau trạng thái chung “đã về kho”.

### 5.3. Hủy hoặc thay nhãn vận đơn

- **Trước bàn giao:** có thể hủy nhãn/yêu cầu cũ theo khả năng của hãng, chốt phạm vi ngừng hiệu lực và tạo nhãn mới. Kiện vật lý cần được xử lý nhãn cũ để không bị quét nhầm.
- **Sau bàn giao:** yêu cầu dừng, đổi dịch vụ hoặc chuyển hoàn chưa phải xác nhận đã dừng thành công. Tiếp tục theo dõi bên đang giữ hàng, chặng đã đi và bằng chứng kết quả.
- **Thay mã theo đối tác:** giữ mã nội bộ ổn định và quan hệ với các mã hãng theo hiệu lực. Không sửa đè mã cũ rồi làm các sự kiện trước đó mất khả năng tra cứu.

Một bản tin tạo nhãn được gửi lại không được sinh thêm một vận đơn nghiệp vụ cho cùng yêu cầu đã được xác nhận. Ngược lại, hai vận đơn khác nhau của cùng đơn không bị gộp chỉ vì cùng người nhận hoặc địa chỉ.

## 6. Tổng hợp tiến độ mà không che phần chưa xong

Trạng thái tổng chỉ có ý nghĩa khi truy xuống được phạm vi cấu thành. Nên theo dõi ít nhất ba trục độc lập:

| Trục | Ví dụ các kết quả cần phân biệt | Không được suy tự động |
| --- | --- | --- |
| Thực hiện tại kho | Chưa phân bổ, đang chuẩn bị, đã bàn giao một phần/đủ, hủy trước xuất | Tạo vận đơn là đã bàn giao |
| Giao nhận | Đang đi, giao một phần, thất bại chờ xử lý, đã giao, đang hoàn, đã nhận hoàn | Một POD thành công là toàn bộ đơn đã giao |
| Tiền thu hộ | Còn phải thu, đã thu, đã nộp, đã đối chiếu hoặc chờ xử lý lệch | Giao xong là COD đã nộp đủ |

Định nghĩa “đơn hoàn tất” cần nêu rõ mục đích. Bộ phận giao nhận có thể đóng phạm vi hàng đã có kết quả được duyệt, trong khi đối soát vẫn mở khoản chênh lệch. Nếu hiển thị một nhãn chung, phải kèm phần hàng và nghĩa vụ còn mở, không dùng nhãn đó để xóa tác vụ của bộ phận khác.

Tổng hợp theo **lượng của từng dòng và tập kiện hợp lệ**, không theo số vận đơn thành công chia tổng số vận đơn. Hai vận đơn có thể mang giá trị và lượng hàng rất khác nhau; một vận đơn bị hủy trước xuất còn có thể chỉ là hồ sơ lịch sử.

## 7. Ví dụ hoàn chỉnh: hai kho, ba vận đơn và một phần hủy trước xuất

### 7.1. Nhu cầu và chính sách đã được chấp nhận

Đơn `DH-7301` của một người nhận có ba dòng, tất cả tính bằng **cái**:

| Mã dòng | SKU | Lượng đặt | Giá trị COD mỗi cái | Tổng giá trị |
| --- | --- | ---: | ---: | ---: |
| L1 | A | 3 | 200.000 đồng | 600.000 đồng |
| L2 | B | 2 | 150.000 đồng | 300.000 đồng |
| L3 | C | 1 | 100.000 đồng | 100.000 đồng |
| **Tổng** | | **6** | | **1.000.000 đồng** |

Chính sách của tình huống:

- Được giao tách theo kiện; không mở kiện để giao một phần bên trong kiện.
- Phí vận chuyển được người gửi trả riêng; không có giảm giá, thuế hoặc phụ phí cần phân bổ trong phép tính COD này.
- COD được thu đúng phần hàng của kiện người nhận chấp nhận; không có vận đơn thu thay toàn bộ tiền của đơn.
- Được hủy phần chưa bàn giao nếu có phê duyệt và xác nhận dừng xuất tại kho; hủy nhãn chỉ là một bước trong việc đó.
- Mỗi vận đơn trong ví dụ lấy hàng tại một kho xuất, cho một người nhận. HN và BN là mã hai kho nguồn, không phải các điểm trung chuyển.

### 7.2. Phương án chia nguồn và đóng kiện

| Phần thực hiện | Kho | Dòng và lượng | Kiện | Vận đơn dự kiến | COD theo kiện |
| --- | --- | --- | --- | --- | ---: |
| F-HN | HN | L1: 2 cái A | K1 | VD-HN-01 | 400.000 đồng |
| F-HN | HN | L2: 1 cái B | K2 | VD-HN-01 | 150.000 đồng |
| F-BN | BN | L1: 1 cái A; L2: 1 cái B | K3 | VD-BN-01 | 350.000 đồng |
| F-BN | BN | L3: 1 cái C | K4 | VD-BN-02, đợt sau | 100.000 đồng |

Bảng cho thấy đồng thời ba quan hệ:

1. L1 và L2 mỗi dòng được chia cho hai kho.
2. Kho HN có một vận đơn nhiều kiện.
3. Kho BN tạo hai vận đơn do hai phần sẵn sàng ở hai đợt, không phải vì phát sinh đơn bán mới.

Kiểm tra trước xuất: L1 được phân bổ 2 + 1 = 3; L2 là 1 + 1 = 2; L3 là 1. Tổng COD theo các kiện là 400.000 + 150.000 + 350.000 + 100.000 = **1.000.000 đồng**. Phân bổ này chưa chứng minh bất kỳ khoản tiền nào đã được thu.

### 7.3. Diễn biến thực tế và bằng chứng

Các mốc dưới đây là thứ tự nghiệp vụ của tình huống; thời điểm xảy ra và thời điểm hệ thống nhận dữ liệu được lưu riêng.

| Mốc | Bằng chứng | Kết quả hợp lệ |
| --- | --- | --- |
| E1 | HN bàn giao K1 và K2, hãng nhận đúng hai kiện theo bảng kê BG-HN-01 | VD-HN-01 đã được nhận đủ phạm vi; L1 có 2 cái A và L2 có 1 cái B đã xuất |
| E2 | BN bàn giao K3 theo BG-BN-01 | VD-BN-01 đã nhận K3; K4 vẫn ở BN, chưa được bàn giao |
| E3 | Lần giao LG-1 xác nhận K1, POD-1 hợp lệ; khoản thu THU-1 là 400.000 đồng | K1 đã giao; K2 trên cùng vận đơn vẫn đang vận chuyển |
| E4 | Chủ hàng duyệt hủy L3 trước xuất; BN xác nhận chặn xuất K4, hoàn tác phần chuẩn bị và hủy yêu cầu VD-BN-02 | L3 hủy 1 cái; không phát sinh khoản phải thu 100.000 đồng; hồ sơ nhãn cũ được giữ lịch sử |
| E5 | Thiết bị giao K3 đang mất mạng; LG-2 có POD-2 và khoản THU-2 là 350.000 đồng, sau đó tải lên | K3 đã giao sau khi bằng chứng được kiểm tra, phần hàng L1/L2 tương ứng được xác nhận |
| E6 | Thiết bị gửi lại E5 với cùng định danh sự kiện và khoản thu | Không có lần giao mới, không tăng số lượng đã giao hoặc COD |
| E7 | Bản quét K3 “đến điểm phát” xảy ra trước LG-2 nhưng tới máy chủ sau E5 | Bổ sung lịch sử, không kéo K3 từ đã giao về đang ở điểm phát |
| E8 | Bảng kê nộp tiền BK-COD-01 xác nhận nộp 740.000 đồng cho THU-1 và THU-2 | Thực thu 750.000 đồng, đã nộp 740.000 đồng, chênh lệch cần xử lý 10.000 đồng |

Việc “hủy K4” ở E4 là hủy phần thực hiện trước bàn giao; kiện đã chuẩn bị không bị xóa khỏi lịch sử, còn hàng được xử lý lại theo quy trình kho. Nếu hãng đã nhận K4 trước khi chặn xuất có hiệu lực, E4 không được áp dụng như hủy trước xuất: phải mở ngoại lệ dừng/hoàn và tiếp tục theo dõi.

### 7.4. Sản phẩm đầu ra: bảng kết quả theo dòng

Tại thời điểm sau E8, chưa có bằng chứng giao hoặc hoàn K2:

| Dòng | Đã giao người nhận | Đã xuất, chưa giao | Hủy trước xuất | Tổng đối chiếu |
| --- | ---: | ---: | ---: | ---: |
| L1 — A | 3 | 0 | 0 | 3 |
| L2 — B | 1 | 1 | 0 | 2 |
| L3 — C | 0 | 0 | 1 | 1 |

Ba nhóm ở bảng này loại trừ nhau trong **đúng tình huống chưa có hàng hoàn hoặc thay thế**. Tổng cộng 4 cái đã giao, 1 cái đang đi, 1 cái hủy; tổng số cái chỉ dùng để kiểm tra khối lượng đối chiếu, không thay việc theo dõi từng SKU/dòng.

Bảng tiền độc lập:

| Khoản | Số tiền | Ý nghĩa |
| --- | ---: | --- |
| COD đã được thu hợp lệ | 750.000 đồng | K1 là 400.000; K3 là 350.000 |
| COD còn gắn phần hàng chưa giao | 150.000 đồng | K2, không coi đã thu hoặc đã mất |
| COD kế hoạch đã loại bỏ do hủy trước xuất | 100.000 đồng | K4/L3, không phải khoản người giao phải nộp |
| Tiền đã nộp theo bảng kê | 740.000 đồng | Đối chiếu với hai khoản thực thu được chỉ rõ |
| Chênh lệch thu–nộp chưa giải thích | 10.000 đồng | Phải có đầu mối xử lý; không tự đổi thành phí hoặc quy kết gian lận |

Không cộng 740.000 đồng đã nộp vào 750.000 đồng đã thu thành doanh thu hay COD mới. Đây là hai mốc trên cùng dòng tiền. Cũng không đưa 150.000 đồng của K2 vào chênh lệch thu–nộp khi khoản đó chưa phát sinh thu.

Nhãn điều hành phù hợp là: **“Giao một phần; K2 còn đang vận chuyển; L3 đã hủy trước xuất; COD đã thu 750.000 đồng, đối soát nộp còn lệch 10.000 đồng.”** Không ghi “giao đủ” vì hai vận đơn đã có ít nhất một lần giao thành công.

### 7.5. Vì sao chọn cách tổ chức này?

- **Giữ mã dòng trong nội dung kiện:** xác định ngay A đã đủ, B còn một cái, C đã hủy; không dùng tổng số kiện để suy tiến độ từng sản phẩm.
- **Tách phân bổ khỏi xuất thực tế:** nhãn VD-BN-02 vẫn có thể tồn tại trong lịch sử mà không khiến C bị báo đã xuất; hủy có thể kiểm tra tới xác nhận dừng tại kho.
- **Tổng hợp từ kiện và bằng chứng:** K1 thành công không đóng K2; E5 gửi lại không tạo một lần giao hay khoản tiền thứ hai.
- **Phân bổ COD trước khi giao:** người giao biết chính xác phần nào được thu. Khoản của phần hủy không bị chuyển sang K1/K3 chỉ để đủ tổng tiền ban đầu.
- **Giữ riêng thu và nộp:** chênh lệch 10.000 đồng đi vào quy trình đối soát, không làm sai trạng thái hàng hoặc sửa số tiền người nhận thực tế đã trả.

## 8. Xử lý ngoại lệ khi quan hệ thay đổi

| Ngoại lệ | Cần giữ nguyên | Cách xử lý và điều kiện được chốt |
| --- | --- | --- |
| HN báo thiếu sau phân bổ nhưng trước bàn giao | Lượng đặt, lịch sử phân bổ và phần đã xử lý | Xác minh lượng có thể thu hồi, giảm hiệu lực phần cũ rồi cấp phần thay thế; không để hai kho cùng được xuất một lượng |
| Hai kho cùng báo đã xuất cho một lượng được chuyển nguồn | Hai bằng chứng xuất, quan hệ phiên bản và người duyệt | Mở nghi vấn xuất kép; kiểm đếm/tra soát, chặn kết luận “đủ đúng” chỉ vì khách đã nhận một phần |
| K2 bị quét lặp trong bảng kê | Danh sách định danh kiện và mã sự kiện | Hai lần đọc K2 không được dùng thay bằng chứng nhận K1 và K2; phát hiện thiếu theo tập kiện |
| Một kiện có hàng sai so với nội dung đã khai | Nội dung khai, thực kiểm và biên bản sai lệch | Không tự cập nhật đơn thành đã giao đúng SKU; xác minh, xử lý thiếu/thừa/nhầm theo quyết định có thẩm quyền |
| Vận đơn thay thế còn nhận sự kiện của mã cũ | Quan hệ mã cũ–mới và phạm vi từng hồ sơ | Kiểm tra sự kiện thuộc lần xử lý nào; không bỏ bản tin chỉ vì mã cũ, cũng không dùng nó cho phạm vi mới một cách máy móc |
| K3 giao thành công nhưng POD không thể hiện phạm vi lượng | Toàn bộ bằng chứng đã nhận và trạng thái chờ xác minh | Yêu cầu bổ sung căn cứ; không suy ra mọi dòng trong đơn đã giao |
| Kho gửi yêu cầu hủy trong lúc hãng nhận hàng | Thời điểm xảy ra, hiệu lực xác nhận và bên đang giữ kiện | Đối chiếu bằng chứng bàn giao; nếu đã nhận thì theo nhánh dừng/hoàn, không xóa lượng đã xuất |
| Thu tiền cả đơn ở một vận đơn, vận đơn khác tiếp tục giao | Phương án thu đã duyệt và các khoản đã thu | Chỉ áp dụng nếu dịch vụ cho phép; thông báo các phần giao còn lại không được thu lại, xác định cách xử lý khi thiếu/hoàn |

Trường hợp thu cả đơn qua một vận đơn là chính sách khác ví dụ. Khi áp dụng, không thể tiếp tục lấy “COD của kiện giao” làm công thức thực thu cho mọi kiện. Phải có một phương án thu chung theo đơn, chỉ rõ khoản đã thu bao phủ những dòng nào và phần tiền cần hoàn/điều chỉnh nếu hàng không giao. Không tự chuyển đổi chính sách trong lúc tài xế đang thực hiện.

Đối với quét sai thứ tự hoặc mất mạng, yêu cầu dữ liệu tối thiểu gồm mã sự kiện, đối tượng, nơi phát sinh, thời điểm xảy ra, thời điểm tiếp nhận, bên thực hiện và chứng từ liên quan. Cùng một sự kiện bị gửi lại khác với một lần giao lại hợp lệ: lần giao lại có mã lần mới, nhiệm vụ và kết quả riêng, không chỉ một bản tin đến lần thứ hai.

## 9. Quy tắc nghiệm thu có thể kiểm chứng

Các tiêu chí dưới đây là sản phẩm phân tích cho mô hình minh họa, không phải yêu cầu phải triển khai theo một công nghệ cụ thể:

| Mã | Given — Bối cảnh | When — Tác động | Then — Kết quả cần thấy |
| --- | --- | --- | --- |
| AC-01 | L1 cần 3 cái A, HN nhận 2 và BN nhận 1 | Xác nhận phương án chia nguồn | Tổng lượng còn hiệu lực bằng 3; màn hình chỉ ra từng kho và phần chưa phân bổ nếu có |
| AC-02 | L1 đã được phân bổ đủ 3 | Một thao tác khác muốn cấp thêm 1 cái mà không thu hồi phần cũ | Không chấp nhận như nhu cầu mới; báo phần vượt hoặc yêu cầu quy trình điều chỉnh đã được duyệt |
| AC-03 | VD-HN-01 gồm K1 và K2 | Chỉ K1 có POD hợp lệ | Chỉ lượng trong K1 được ghi giao; K2 và phần L2 tương ứng còn mở |
| AC-04 | Cùng một sự kiện giao K3 đã áp dụng | Thiết bị gửi lại sau mất kết nối | Không tăng lượng giao, số lần giao hoặc thực thu; vẫn truy được dấu vết gửi lại |
| AC-05 | K3 đã có POD hợp lệ | Bản quét cũ trước giao được nhận muộn | Lưu thêm lịch sử, không làm lùi trạng thái chỉ vì thời điểm tiếp nhận mới hơn |
| AC-06 | K4 chưa bàn giao, lệnh hủy đã duyệt | BN xác nhận chặn xuất và xử lý phần chuẩn bị | L3 có lượng hủy 1, yêu cầu cũ không còn hiệu lực xuất/thu; lịch sử nhãn vẫn tra được |
| AC-07 | Bằng chứng cho thấy hãng đã nhận K4 | Có yêu cầu hủy sau mốc nhận | Không ghi hủy trước xuất; mở xử lý dừng/hoàn với bên giữ hàng và chưa giải phóng nghĩa vụ bằng một nút hủy |
| AC-08 | THU-1 và THU-2 tổng 750.000 đồng | Bảng kê chỉ xác nhận nộp 740.000 đồng | Mở chênh lệch 10.000 đồng; không đổi thực thu thành 740.000 và không tính COD chưa thu của K2 vào thiếu nộp |

Ngoài kết quả hiển thị, cần yêu cầu truy ngược từ nhãn tổng về dòng đơn, kiện, vận đơn, lần giao và bằng chứng đã dùng. Nếu không truy được, rất khó nghiệm thu một ca lệch dù trạng thái cuối có vẻ đúng.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả vận hành | Cách sửa |
| --- | --- | --- |
| Chỉ có một trường mã vận đơn trên đơn và ghi đè khi xuất đợt hai | Mất truy vết đợt một, bản tin cũ gắn sai | Giữ danh sách quan hệ vận đơn–kiện–dòng và lịch sử hiệu lực |
| Mỗi kho tạo yêu cầu thu toàn bộ COD của đơn | Khách bị thu lặp, khiếu nại không chỉ ra khoản nào | Phê duyệt phương án phân bổ theo phần hoặc một cơ chế thu chung rõ ràng trước giao |
| Đếm số vận đơn để kết luận tỷ lệ hoàn thành | Một vận đơn ít hàng có trọng số như vận đơn chứa phần lớn hàng | Đối chiếu lượng từng dòng; hiển thị phạm vi hàng còn mở |
| Đổi kho bằng sửa giá trị trên đầu đơn | Không biết kho cũ đã xuất hay chưa; có thể xuất kép | Lưu phân bổ phiên bản và bằng chứng thu hồi phần chưa xuất |
| Hủy nhãn đồng nghĩa hủy toàn bộ nhu cầu khách | Mất phần vẫn đang đi từ kho khác hoặc giải phóng nhầm tồn | Tách hủy hồ sơ vận chuyển, hủy phần thực hiện và hủy dòng đơn |
| Quét lặp được tính thành thêm kiện đã nhận | Bàn giao thiếu bị báo đủ | Kiểm tra tập mã kiện và phạm vi sự kiện, không đếm lượt đọc |
| Dùng thời điểm hệ thống nhận tin để chọn “trạng thái mới nhất” | Đồng bộ muộn kéo lùi tiến độ và mở thu lần nữa | Xét quan hệ nghiệp vụ, thời điểm phát sinh và bằng chứng trước khi áp dụng |
| Giao xong hai vận đơn là đóng cả hàng lẫn tiền | Phần hàng đợt sau và chênh lệch COD không còn người xử lý | Định nghĩa gate đóng theo từng trục, có chủ sở hữu cho ngoại lệ |

## Bài thực hành

Bốn bài sau là các tình huống độc lập, không cộng lượng hoặc tiền giữa các bài. Mọi mã, giá trị và chính sách đều là dữ liệu học tập giả định.

### Bài 1 — Chia một dòng qua hai kho

Dòng L10 của đơn DH-810 cần 8 cái SKU X. Phương án đầu giao kho A 5 cái, kho B 3 cái. Trước khi bàn giao, A báo chỉ có thể thực hiện 4 cái. B còn khả năng nhận thêm 1 cái. Chưa có kiện nào được hãng nhận.

Hãy lập bảng lượng còn hiệu lực sau điều chỉnh; chỉ ra dữ kiện phải xác nhận tại A trước khi cấp phần thay thế cho B. Nêu hai lỗi có thể gây xuất vượt 8 cái.

### Bài 2 — Một vận đơn nhiều kiện, một đơn nhiều vận đơn

Đơn DH-811 có L1: 2 cái M và L2: 3 cái N. Kho A đóng K-A1 chứa L1: 2, K-A2 chứa L2: 1; cả hai thuộc VD-A. Kho B đóng K-B1 chứa L2: 2, thuộc VD-B. Có POD hợp lệ cho K-A1 và K-B1; chưa có kết quả K-A2. Dịch vụ cho phép giao theo kiện.

Hãy lập bảng đã giao/chưa giao theo từng dòng; đề xuất nhãn điều hành và giải thích vì sao không được dùng kết luận “VD-A có thành công và VD-B thành công nên đơn đã giao đủ”.

### Bài 3 — COD và hủy phần chưa xuất

Đơn DH-812 có ba phần COD được duyệt: K1 là 240.000 đồng, K2 là 360.000 đồng, K3 là 100.000 đồng; phí vận chuyển không nằm trong COD. K1 và K2 đã giao, có hai khoản thu hợp lệ. Bản ghi thu K2 được gửi lại cùng định danh. K3 được hủy trước xuất đúng quy trình, không phát sinh thu. Bảng kê nộp chỉ xác nhận 590.000 đồng cho hai khoản thu.

Hãy tính thực thu, giá trị kế hoạch loại bỏ do hủy và chênh lệch thu–nộp. Nêu dữ kiện cần giữ để gửi lại bản ghi K2 không làm tăng nghĩa vụ nộp.

### Bài 4 — Thay vận đơn và tổng hợp hàng–tiền xuyên hai kho

Đơn DH-813 có L1: 4 cái P, COD 100.000 đồng/cái; L2: 2 cái Q, COD 150.000 đồng/cái. Phí do chủ hàng trả riêng. Khách được nhận từng kiện và chỉ trả COD của kiện nhận; không có phí, giảm giá hoặc khoản khấu trừ COD.

| Kho | Kiện và nội dung | Vận đơn ban đầu | COD của kiện |
| --- | --- | --- | ---: |
| A | K41 chứa L1: 3 cái P | VD-A41 | 300.000 đồng |
| B | K42 chứa L1: 1 cái P và L2: 2 cái Q | VD-B41 | 400.000 đồng |

K41 được hãng nhận rồi giao thành công trong LG-41, có POD-41 và khoản thu THU-41 là 300.000 đồng. Trước khi hãng nhận K42, chủ hàng duyệt đổi dịch vụ: kho B xác nhận dừng nhãn VD-B41, xử lý nhãn vật lý cũ và thay bằng VD-B42 cho **cùng K42, cùng nội dung và COD**. Lịch sử thể hiện rõ VD-B41 không có bàn giao thực tế.

Sau đó, hãng nhận K42 theo VD-B42. LG-42 có POD-42 đủ phạm vi kiện và khoản THU-42 là 400.000 đồng. Do mất kết nối, sự kiện EV-42 cùng khoản THU-42 được gửi hai lần; một bản quét đến điểm phát, xảy ra trước LG-42, đến máy chủ sau kết quả giao. Bảng kê BK-813 xác nhận nộp 680.000 đồng cho THU-41 và THU-42.

Hãy lập sản phẩm gồm: (a) bảng đã giao/còn mở theo dòng; (b) bảng COD phân bổ, thực thu, đã nộp và chênh lệch; (c) ba tiêu chí Given–When–Then cho thay nhãn, gửi lại EV-42 và nhận bản quét muộn. Nêu nhãn điều hành và hai loại bằng chứng phải giữ khi chuyển từ VD-B41 sang VD-B42.

<details>
<summary>Đáp án gợi ý cho Bài 1–4</summary>

1. **Bài 1:** Phương án mới A 4, B 4, tổng 8. Thu hồi đúng 1 cái chưa xuất tại A và xác nhận lệnh cũ không tiếp tục thực hiện phần đó; giữ lịch sử điều chỉnh. Giữ A 5 rồi thêm B 1, hoặc cho cả phiên bản cũ và mới cùng được xuất, đều có thể làm vượt. Căn cứ thu hồi giúp phần chuyển sang B thay thế nghĩa vụ cũ, thay vì nhân đôi nghĩa vụ.

   | Kho | Lượng cũ | Điều chỉnh | Lượng còn hiệu lực |
   | --- | ---: | ---: | ---: |
   | A | 5 | −1 | 4 |
   | B | 3 | +1 | 4 |
   | Tổng | 8 | 0 | 8 |

2. **Bài 2:** M đã giao 2/2, còn 0; N đã giao 2/3, còn 1 cái trong K-A2. Đơn giao một phần, K-A2 còn mở. Thành công ở phạm vi một kiện không bao phủ phần kiện khác trên cùng vận đơn; POD của K-A1 và K-B1 chỉ xác nhận lượng nằm trong hai kiện đó.

   | Dòng | Nhu cầu | Đã giao | Chưa xác nhận giao | Căn cứ |
   | --- | ---: | ---: | ---: | --- |
   | L1 — M | 2 | 2 | 0 | POD của K-A1 |
   | L2 — N | 3 | 2 | 1 | POD của K-B1 xác nhận 2; K-A2 còn mở 1 |

3. **Bài 3:** Thực thu 240.000 + 360.000 = 600.000 đồng; phần kế hoạch loại bỏ do hủy là 100.000 đồng; chênh lệch thu–nộp 600.000 − 590.000 = 10.000 đồng. Khoản K2 chỉ được tính một lần theo định danh khoản thu và căn cứ sự kiện/lần giao; dữ liệu gửi lại được giữ dấu vết nhưng không tạo khoản thu mới. Lưu liên kết kiện–lần giao–POD–khoản thu, mã sự kiện và thời điểm phát sinh/tiếp nhận để đối chiếu được một khoản gốc với các lần gửi lại.

4. **Bài 4:** K41 giao 3 cái P; K42 giao 1 cái P và 2 cái Q. Kết quả theo dòng là L1 đã giao 4/4, L2 đã giao 2/2, không còn lượng mở trong phạm vi ví dụ. COD phân bổ 300.000 + 400.000 = 700.000 đồng; thực thu hợp lệ 700.000 đồng; đã nộp 680.000 đồng; chênh lệch 20.000 đồng. Không cộng COD của VD-B41 lần nữa vì đó là hồ sơ đã thay thế, không có phần hàng hoặc khoản thu độc lập.

   | Dòng | Đã giao | Còn mở | Đối chiếu bằng chứng |
   | --- | ---: | ---: | --- |
   | L1 — P | 4 | 0 | 3 từ K41/POD-41 và 1 từ K42/POD-42 |
   | L2 — Q | 2 | 0 | 2 từ K42/POD-42 |

   | Khoản COD | Số tiền | Căn cứ |
   | --- | ---: | --- |
   | Phân bổ còn hiệu lực | 700.000 đồng | K41: 300.000; K42: 400.000 |
   | Thực thu | 700.000 đồng | THU-41 và THU-42, mỗi khoản chỉ tính một lần |
   | Đã nộp | 680.000 đồng | BK-813 |
   | Chênh lệch cần xử lý | 20.000 đồng | 700.000 − 680.000, không có khấu trừ được duyệt |

   Ba tiêu chí mẫu:

   - **Thay nhãn:** Given K42 chưa bàn giao và VD-B41 đã được xác nhận dừng; When VD-B42 thay cho cùng kiện; Then chỉ VD-B42 có hiệu lực nhận/giao tiếp theo, COD vẫn 400.000 đồng và lịch sử VD-B41 vẫn tra được.
   - **Gửi lại:** Given EV-42 và THU-42 đã được chấp nhận; When nhận lại cùng định danh và cùng nội dung; Then không tăng lượng giao, số lần giao hoặc thực thu; lưu dấu vết gửi lại. Bản tin cùng mã nhưng nội dung xung đột phải được đưa đi xác minh, không lặng lẽ ghi đè.
   - **Tin muộn:** Given K42 có POD-42 hợp lệ; When nhận bản quét đến điểm phát xảy ra trước LG-42; Then bổ sung lịch sử, không lùi kết quả đã giao chỉ vì bản tin đến sau.

   Nhãn điều hành: **“Đã giao đủ hàng; đối soát nộp COD còn lệch 20.000 đồng.”** Phải giữ bằng chứng dừng phạm vi cũ/nhãn cũ tại kho cùng quan hệ cũ–mới đã duyệt, và bằng chứng hãng nhận K42 theo VD-B42. Hai nhóm căn cứ cho biết việc đổi hồ sơ không tạo lần xuất thứ hai và không che mất người giữ kiện.

</details>

## 10. Những câu hỏi cần chốt với đơn vị vận hành

Trước khi chốt yêu cầu, hãy dùng một đơn cụ thể để trả lời:

1. Có cho chia một dòng qua nhiều kho và giao nhiều lần không? Phần nào bắt buộc đi cùng?
2. Kho được chọn là kế hoạch hay đã xác nhận xuất? Ai có quyền thu hồi một phần trước bàn giao?
3. Hãng có hỗ trợ một vận đơn nhiều kiện và trả kết quả từng kiện không? Khi không có, cần quy trình xác minh nào?
4. Đơn, dòng, kiện, vận đơn, mã hãng và lần giao được nối bằng căn cứ nào qua các hệ thống?
5. Khi tách/gộp/đóng lại kiện hoặc thay vận đơn, mốc hiệu lực và lịch sử được giữ ra sao?
6. Ai phê duyệt phân bổ COD, xử lý làm tròn/giảm giá/phí nếu có và thông báo người giao phải thu bao nhiêu?
7. Khi một phần hủy, thất bại hoặc hoàn, ai quyết định số lượng còn phải thực hiện và tiền còn phải thu/hoàn?
8. Điều kiện đóng phạm vi hàng khác điều kiện đóng đối soát thế nào; ngoại lệ còn mở được giao cho ai?

## Câu hỏi tự kiểm tra

1. Vì sao một dòng đơn có thể được chia qua hai kho mà không tạo thêm một đơn bán mới?
2. Tại sao “đã tạo nhãn vận đơn” chưa đủ để coi hàng đã xuất và chuyển trách nhiệm giữ hàng?
3. Một kho tạo ba vận đơn có làm tăng lượng phải giao hoặc COD của đơn không? Cần đối chiếu theo phạm vi nào?
4. Khi điểm gom nhận hàng từ hai kho rồi đóng lại kiện, cần giữ quan hệ nào để không tính cả kiện cũ và mới như hai lần xuất?
5. Vì sao “sự kiện tới máy chủ sau cùng thắng” có thể làm sai tiến độ và nghĩa vụ COD?
6. Đã giao đủ phần không hủy nhưng tiền nộp thiếu so với thực thu: có được sửa lượng đã giao hoặc số tiền khách đã trả để đóng đơn không?

<details>
<summary>Đáp án gợi ý cho Câu hỏi 1–6</summary>

1. **Câu 1:** Hai kho cùng thực hiện các phần lượng của một nhu cầu thương mại đã có. Giữ mã dòng và tổng lượng còn hiệu lực giúp chứng minh 2 cái từ kho A cộng 1 cái từ kho B là 3 cái của cùng dòng, không phải hai nhu cầu độc lập.
2. **Câu 2:** Nhãn phản ánh yêu cầu/kế hoạch vận chuyển; hãng có thể chưa nhận kiện. Cần xác nhận bên nhận thực sự chấp nhận đúng tập kiện và các ngoại lệ theo quy tắc bàn giao, nên nhãn tự nó không đủ căn cứ chuyển nhận giữ.
3. **Câu 3:** Không tự tăng. Phải đối chiếu lượng theo mã dòng và nội dung kiện còn hiệu lực, đồng thời đối chiếu phương án COD đã duyệt và các khoản thu thực tế. Ba hồ sơ có thể là ba phần của cùng nghĩa vụ hoặc gồm một hồ sơ đã hủy/thay thế.
4. **Câu 4:** Giữ quan hệ kiện nguồn–kiện đích, mã dòng, lượng và mốc hiệu lực đóng lại, kèm xác nhận nhận tại điểm gom. Một lượng chuyển từ kiện cũ sang kiện mới chỉ được tính một lần tại mỗi mốc báo cáo; chặng điều chuyển không phải giao khách.
5. **Câu 5:** Sự kiện phát sinh trước có thể gửi muộn do mất mạng và kéo trạng thái đã giao về đang đi nếu chọn theo lúc nhận tin. Cần xét thời điểm phát sinh, định danh và quan hệ bằng chứng; bản gửi lại không được tạo thêm lần giao hay khoản thu.
6. **Câu 6:** Không. Giữ kết quả hàng theo POD và thực thu theo khoản tiền đã được xác nhận, rồi mở chênh lệch thu–nộp với người xử lý. Sửa hàng hoặc thực thu chỉ để cân bảng kê sẽ làm sai cả truy vết và đối soát; việc đóng phạm vi hàng không thay gate chốt tiền.

</details>

## Checklist nghiệm thu

- [ ] Truy từ mọi kiện tới đúng mã dòng và lượng, không chỉ tới tên SKU hoặc mã đầu đơn.
- [ ] Tổng phân bổ còn hiệu lực và phần chưa phân bổ khớp nhu cầu đã trừ hủy theo cùng đơn vị tính.
- [ ] Phân biệt kho dự kiến với kho đã xuất thực tế; điểm trung chuyển không tự trở thành nguồn xuất đơn.
- [ ] Chuyển kho có căn cứ thu hồi phần chưa xuất và ngăn hai kho cùng thực hiện một lượng.
- [ ] Danh sách kiện của từng vận đơn có phạm vi và hiệu lực rõ; nhãn thay thế không bị tính thêm lần xuất hoặc COD.
- [ ] Tách/đóng lại kiện giữ quan hệ nguồn–đích theo lượng, không cộng chồng các mốc đóng, xuất và giao.
- [ ] Giao một phần chỉ cập nhật lượng được POD xác nhận; phần kiện/dòng còn mở vẫn có người xử lý.
- [ ] Cùng sự kiện gửi lại không tăng lượng, số lần giao hoặc tiền; tin muộn không tự lùi kết quả đã được chứng minh.
- [ ] COD phân bổ, thực thu và đã nộp được đối chiếu riêng; phần chưa thu không bị gọi thành thiếu nộp.
- [ ] Nhãn tổng truy ngược được tới bằng chứng và giữ mở ngoại lệ hàng/tiền chưa đạt điều kiện đóng.

## 11. Ghi nhớ

Một đơn nhiều kho và nhiều vận đơn không chỉ cần thêm danh sách mã theo dõi. Cần bảo toàn quan hệ **mã dòng + lượng + nguồn thực hiện + kiện + phạm vi vận đơn + bằng chứng giao**, rồi mới tổng hợp kết quả và COD.

Kế hoạch được phép thay đổi theo quy tắc; lịch sử xuất, bàn giao, giao nhận và thu tiền phải được giữ để giải thích thay đổi đó. Không dùng một trạng thái thành công của vận đơn hoặc một lần quét để đóng phần hàng chưa có bằng chứng. Khi tách nguồn và tách đợt, số hồ sơ có thể tăng, nhưng nghĩa vụ hàng và tiền không được tự nhân lên.

## Tài liệu tham khảo

- [GS1 — Glossary](https://ref.gs1.org/glossary/): tra cứu cách phân biệt đơn vị logistics, shipment và consignment; không đồng nhất các khóa định danh này với mã đơn bán hoặc mã vận đơn nội bộ trong ví dụ.
- [GS1 — The difference between the GINC and the GSIN](https://support.gs1.org/support/solutions/articles/43000734353-what-is-the-difference-between-the-ginc-and-the-gsin-): tham khảo lý do nhóm hàng thương mại và nhóm hàng tổ chức vận chuyển có thể không có quan hệ một–một.
- [Microsoft Learn — DOM rules](https://learn.microsoft.com/en-us/dynamics365/commerce/dom-rules): tham khảo một ví dụ sản phẩm về chính sách giới hạn số nguồn hoàn tất đơn và điều kiện chia đơn; dùng để đặt câu hỏi nghiệp vụ, không coi cấu hình của sản phẩm là quy tắc chung cho mọi doanh nghiệp.
