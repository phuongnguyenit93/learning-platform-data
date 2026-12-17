# Thu phí tại điểm lấy và tách biệt với tiền thu hộ khi giao

> Phí thu ở điểm lấy trả cho một nghĩa vụ dịch vụ đã được chấp thuận, còn tiền thu hộ khi giao phải được theo dõi theo phần hàng, người trả và bên được hưởng đã xác định. Một kiện đã nhận, một khoản tiền đã thu và một bảng kê đã nộp là ba kết quả khác nhau; không dùng một nhãn “đã thanh toán” để đóng cả ba.

## Mục tiêu học tập

- Phân biệt nghĩa vụ phí tại lấy, COD khi giao và nghĩa vụ bàn giao tiền theo đúng bên trả, bên hưởng và phạm vi kiện.
- Lập bảng đối chiếu tiền khách đưa, tiền trả lại, thanh toán được chấp nhận và quỹ thực nhận mà không biến chênh nộp thành nợ của khách.
- Xác định số phí và COD được phép thu khi nhận một phần, thay đổi dịch vụ hoặc đề nghị đổi bên trả.
- Kiểm chứng giao dịch gửi lại, bản tin đến muộn và kết quả chuyển tiền chưa rõ tại một mốc chốt dữ liệu.
- Thiết kế tiêu chí nghiệm thu cho điều chỉnh, hoàn phí và xử lý chênh COD, giữ nguyên bằng chứng hàng và tiền đã phát sinh.

Bài học tập trung vào yêu cầu nghiệp vụ khi nhân viên lấy hàng được giao thu phí: xác định đúng khoản phải thu, ghi nhận tiền thực nhận, bàn giao tiền và giữ riêng chuỗi COD của các lần giao sau đó. Các tên, mã, mức phí, số tiền và thời hạn trong ví dụ là cấu hình của một dịch vụ giả định. Đây không phải bảng giá, quy tắc kế toán hay điều kiện pháp lý áp dụng cho mọi hãng vận chuyển.

## 1. Tách nghĩa vụ trước khi chọn cách thu tiền

Tại cùng một điểm lấy, người gửi có thể bàn giao hàng, trả phí vận chuyển, trả phí đóng gói và cung cấp yêu cầu thu hộ của người mua. Những dữ kiện đó có quan hệ, nhưng không cùng ý nghĩa.

| Khoản hoặc kết quả | Câu hỏi cần trả lời | Bên trả trong một cấu hình thường gặp | Căn cứ hoàn tất cần có |
|---|---|---|---|
| Phí dịch vụ thu tại lấy | Người gửi phải trả cho dịch vụ nào, phạm vi nào? | Người gửi hoặc bên được thỏa thuận trả | Nghĩa vụ phí hợp lệ và giao dịch thu được chấp nhận |
| Phí dịch vụ thu ở lần giao | Người nhận có được thông báo và đồng ý trả khoản này không? | Người nhận theo cấu hình đã chốt | Phân bổ rõ thành phần phí và giao dịch thu đúng người |
| COD của phần hàng | Hãng được yêu cầu thu bao nhiêu cho phần hàng người nhận chấp nhận? | Người nhận hoặc người được phép thanh toán | Kết quả giao đúng phạm vi, khoản thu và bên hưởng được xác minh |
| Bàn giao tiền từ nhân viên | Số tiền nào đang phải chuyển sang quỹ hoặc người giữ tiếp theo? | Nhân viên đang có nghĩa vụ bàn giao | Bên nhận tiền xác nhận số thực nhận |
| Chuyển trả COD cho chủ hàng | Khoản thu nào đã được đối chiếu và đủ điều kiện chuyển? | Đơn vị thực hiện chuyển theo thỏa thuận | Bằng chứng chuyển và kết quả nhận tiền theo quy trình |

Bài dùng “COD” để chỉ khoản thu hộ tiền hàng theo cấu hình minh họa. Trong dịch vụ thực tế, tên COD có thể bao gồm hoặc đi kèm thành phần phí khác. Vì vậy, yêu cầu quan trọng không phải bắt mọi hệ thống dùng hai tên giống bài, mà là **tách được nghĩa vụ, thành phần tiền, bên hưởng và bằng chứng của từng khoản**. [Tài liệu WorldShip của UPS](https://www.ups.com/worldshiphelp/WSA/ENG/AppHelp/mergedProjects/CORE/Codes/Shipment_and_Package_Options.htm), chẳng hạn, có tùy chọn thêm phí vận chuyển vào số thu khi giao. Tùy chọn đó cho thấy việc cộng phí là cấu hình cần chỉ rõ, không phải suy ra từ việc cùng một người đưa tiền.

Hai khoản cùng được nhân viên cầm không làm chúng trở thành một khoản. Ngược lại, một lần chuyển khoản có thể trả nhiều nghĩa vụ nếu có quy tắc phân bổ đã được chấp thuận. Người phân tích cần mô tả cả quan hệ đó, không chỉ thiết kế hai cột tổng tiền.

### 1.1. Những tên gần nhau phải làm rõ ngay với vận hành

- **Phí dự kiến:** số dùng để báo trước khi chưa kiểm đủ điều kiện. Chưa mặc nhiên là khoản cuối cùng được phép thu.
- **Phí đã chốt:** nghĩa vụ dịch vụ có căn cứ, phạm vi và bên trả đã được chấp thuận.
- **Phải thu:** phần nghĩa vụ còn chưa được thanh toán hợp lệ; khác với khoản tiền nhân viên đang phải nộp.
- **Đã thu:** có giao dịch được chấp nhận là đã nhận tiền từ đúng bên trả, bằng đúng phương thức.
- **Đã nộp:** bên nhận tiền tiếp theo đã xác nhận số thực nhận. Nhân viên bấm “nộp” chưa đủ.
- **Đã đối soát:** đã kiểm đúng phạm vi theo quy trình; cần nêu đang đối soát thu, nộp hay chuyển trả.

Trong giao tiếp với người dùng, tránh thông báo “đơn còn nợ 10.000” nếu thực chất khách đã trả đủ nhưng nhân viên nộp thiếu 10.000. Hai thông báo kéo theo hai hành động hoàn toàn khác nhau.

## 2. Đặt đúng đối tượng và chủ thể cho mỗi khoản

Đơn hàng là yêu cầu thương mại của khách; kiện là đơn vị vật lý được nhận và bàn giao; vận đơn mô tả phạm vi dịch vụ; lần giao là một lượt thực hiện có kết quả riêng. Khoản phí và khoản COD cần liên kết được với các đối tượng này, nhưng không được lấy số đối tượng làm công thức tiền một cách mặc định.

| Đối tượng | Vai trò với phí tại lấy | Vai trò với COD khi giao |
|---|---|---|
| Đơn hàng | Nối người yêu cầu, thỏa thuận trả phí, các phần dịch vụ | Nối nhu cầu tiền hàng và bên hưởng |
| Kiện | Chỉ ra phần thực nhận, loại xử lý hoặc mức phí áp dụng | Chỉ ra phần hàng đã được giao và khoản COD được phân bổ |
| Vận đơn | Nối bản giá/cấu hình, bên trả và phạm vi vận chuyển | Nối chỉ dẫn thu hộ, nhưng không chứng minh đã thu đủ mọi kiện |
| Lần lấy | Căn cứ nhân viên nào thực nhận hàng và thu phí tại đâu | Không tự tạo khoản COD thực thu từ người nhận |
| Lần giao | Có thể thu thành phần phí riêng nếu dịch vụ quy định | Liên kết POD, kết quả từng kiện và khoản thu phát sinh |
| Giao dịch tiền | Ghi người trả, số tiền, phương thức, phân bổ | Ghi số tiền thực thu; có định danh riêng, không chỉ dùng mã vận đơn |
| Bảng kê bàn giao tiền | Đối chiếu khoản phí phải nộp và số quỹ thực nhận | Đối chiếu các khoản COD phải nộp và số quỹ thực nhận |

Một vận đơn có ba kiện có thể có một phí chung, ba phí theo kiện hoặc cách tính khác. Cần mô tả quy tắc hiện hành và xử lý nhận một phần trước khi giao nhân viên thu. Không tự chia đều phí chung hoặc COD theo số kiện.

### 2.1. Các vai trò tiền cần phân biệt

Một hồ sơ nghĩa vụ nên trả lời tối thiểu:

1. **Ai trả?** Người gửi, chủ tài khoản, người nhận hay một bên thứ ba được xác định.
2. **Ai có quyền thu?** Nhân viên, bưu cục, nhà thầu hoặc kênh thanh toán được cấp quyền trong phạm vi phù hợp.
3. **Ai hưởng?** Đơn vị cung cấp dịch vụ, chủ hàng hoặc bên hưởng khác theo thỏa thuận.
4. **Ai đang chịu trách nhiệm bàn giao?** Người giữ tiền được xác nhận gần nhất hoặc đầu mối xử lý khoản chuyển chưa khớp.
5. **Ai xác nhận số thực nhận?** Quỹ, nhân viên nhận bàn giao hoặc kết quả kênh thanh toán được chấp nhận.
6. **Ai được sửa nghĩa vụ?** Người có quyền duyệt tăng, giảm, miễn, hoàn hoặc đổi bên trả. Quyền đi lấy hàng không bao hàm tất cả các quyền này.

Nếu nhà thầu lấy hàng được phép thu phí nhưng không được thu hộ tiền hàng, việc họ đã nhận kiện không mở quyền thu COD. Ngược lại, nhà thầu giao hàng có quyền thu COD không có nghĩa được tự sửa phí đã thu ở đầu gửi.

## 3. Quy trình thu phí tại điểm lấy phải có các cổng kiểm

Phí được thu sau khi vượt qua những điều kiện nào là lựa chọn của dịch vụ. Có nơi thu trước nhận, có nơi chốt sau kiểm hàng, có nơi ghi nợ tài khoản. Bài chọn luồng chốt theo kiện thực nhận để giải thích rõ các ranh giới. Khi áp dụng cho doanh nghiệp khác, cần giữ cấu trúc kiểm soát nhưng thay quy tắc bằng thỏa thuận thật.

```mermaid
flowchart TD
    A["Yêu cầu và cấu hình bên trả phí"] --> B["Kiểm đúng người gửi, kiện và phạm vi nhận"]
    B --> C["Xác định dịch vụ thực hiện và phí có căn cứ"]
    C --> D["Chốt nghĩa vụ, bên trả và phương thức thu"]
    D --> E{"Nhân viên có quyền và điều kiện thu?"}
    E -->|Không| F["Chuyển đầu mối phù hợp, giữ rõ hàng và nghĩa vụ"]
    E -->|Có| G["Thu và xác minh số thực nhận"]
    G --> H["Lập chứng từ và phân bổ đúng khoản phí"]
    H --> I["Bàn giao kiện bằng bằng chứng riêng"]
    H --> J["Bàn giao tiền phí và xác nhận quỹ thực nhận"]
    I --> K["Giao từng kiện và thu COD theo chỉ dẫn riêng"]
    K --> L["Đối chiếu khoản COD và số tiền được bàn giao"]
    J --> M["Theo dõi riêng phần phí hoặc COD còn mở"]
    L --> M
```

Sơ đồ thể hiện quan hệ thông tin, không buộc mọi dịch vụ phải bàn giao kiện sau khi thu. Nếu hợp đồng cho nhận trước rồi mới thu hoặc ghi nợ, thay thứ tự ở cổng đó và nêu ai phê duyệt. Không dùng sơ đồ để tự cầm giữ hàng trái với điều kiện đã được chấp thuận.

### 3.1. Trước khi nhân viên được phép thu

- Có phiên bản chỉ dẫn và bảng phí áp dụng đúng khách, tuyến, dịch vụ và thời điểm.
- Phần hàng được dùng để tính phí đã được xác định: dự kiến, thực nhận hoặc nghĩa vụ tối thiểu theo hợp đồng phải được ghi rõ.
- Bên trả và hình thức trả đã được chấp nhận; người đứng ở kho có quyền thanh toán trong phạm vi đó.
- Các khoản phí bổ sung có lý do và phê duyệt cần thiết; không cộng “phí phát sinh” chỉ vì nhân viên báo số khác.
- Nhân viên còn quyền thu, có đủ phương tiện tạo chứng từ và đáp ứng giới hạn giữ tiền của dịch vụ.
- Quy trình quy định hành động khi không thu được: chờ, đổi kênh, ghi nợ được duyệt hoặc không nhận phần hàng. Không để nhân viên tự chọn cách miễn phí hay tăng COD.

Nếu đang mất mạng và chỉ dẫn cũ không đủ căn cứ, kết quả phù hợp có thể là chờ xác minh chứ không phải cố thu một số để hoàn tất lượt lấy.

### 3.2. Khi nhận tiền

Với tiền mặt, phân biệt tiền khách đưa, tiền trả lại và tiền thanh toán. Nếu người gửi đưa 200.000 đồng để trả phí 120.000 đồng, nhân viên trả lại 80.000 đồng thì giao dịch thanh toán là **120.000 đồng**. Không ghi “thực thu 200.000” rồi dùng một khoản chi không rõ nguồn để xử lý tiền thừa.

Với chuyển khoản, cần trạng thái theo kênh: được khởi tạo, đang chờ, có kết quả nhận được chấp nhận hoặc không thành công. Ảnh chụp lệnh chuyển do bên trả cung cấp có thể là tài liệu để tra soát, không mặc nhiên là xác nhận bên thụ hưởng đã nhận tiền. Quy tắc chấp nhận nguồn nào phải do dịch vụ và bộ phận phụ trách thanh toán xác định.

Nếu một khoản tiền thanh toán cho nhiều nghĩa vụ, chứng từ cần có bảng phân bổ. Tổng phân bổ phải bằng số thanh toán được chấp nhận; mọi phần chưa phân giải giữ riêng và có người xử lý. Không đưa toàn bộ tiền vào khoản dễ khớp nhất chỉ để đóng màn hình.

### 3.3. Sau khi thu

Nhân viên cấp thông tin để người gửi đối chiếu: khoản gì, phạm vi nào, tổng phải trả, đã trả bao nhiêu, phương thức, thời điểm và mã giao dịch. Nếu chứng từ nội bộ không phải hóa đơn thuế, hệ thống không được hiển thị như đã phát hành hóa đơn pháp lý. Việc cần lập chứng từ nào theo quy định là vấn đề riêng phải được xác minh trong triển khai thật.

Tiếp đó, theo dõi số phải bàn giao theo từng khoản tiền, người thu và kỳ nộp. Bằng chứng nhận kiện không thay cho bằng chứng nhận tiền. Một lượt lấy có thể hoàn tất công việc hàng trong khi bảng kê tiền của nhân viên vẫn chưa khớp.

## 4. Mô hình trạng thái và dấu vết tiền không phụ thuộc một ô trên đơn

Nên nhìn ít nhất ba lớp tách biệt.

| Lớp theo dõi | Trạng thái hoặc kết quả minh họa | Điều kiện chuyển mẫu |
|---|---|---|
| Nghĩa vụ phí | Đang dự kiến, đã chốt, cần điều chỉnh, đã giảm theo quyết định | Có cấu hình và phê duyệt đúng phạm vi |
| Thanh toán của bên trả | Chưa thu, thu một phần, chờ xác minh, đã thu đủ, có tiền thừa | Có giao dịch và phân bổ được chấp nhận |
| Bàn giao tiền đã thu | Chưa đến kỳ, chờ xác nhận, nộp một phần, khớp, có chênh lệch | Bên nhận xác nhận số thực nhận và đối chiếu được các khoản |

COD có những lớp tương tự nhưng thêm quan hệ với kết quả giao và bên hưởng. Chốt “COD đã thu đủ” chưa chốt “đã nộp đủ” hoặc “đã chuyển cho chủ hàng”. Tại mỗi thời điểm báo cáo, cần biết hệ thống đã có căn cứ đến đâu.

### 4.1. Hợp đồng dữ liệu nghiệp vụ của một khoản thu

Không cần bắt mọi doanh nghiệp dùng đúng tên trường dưới đây, nhưng bộ yêu cầu phải trả lời được chúng:

| Nhóm | Nội dung cần lưu và kiểm |
|---|---|
| Nhận diện | Mã giao dịch ổn định; loại khoản; bên cấp mã; liên kết với nghĩa vụ gốc |
| Phạm vi | Đơn, vận đơn, tập kiện, lần lấy hoặc lần giao liên quan; phiên bản nghĩa vụ |
| Bên tham gia | Người trả, người nhận thu, bên hưởng, người tạo và người chấp nhận kết quả |
| Số tiền | Đơn vị tiền tệ, số thanh toán, tiền đưa/tiền trả lại nếu cần, bảng phân bổ |
| Phương thức | Tiền mặt hoặc kênh đã chọn; tham chiếu giao dịch của kênh theo đúng nguồn |
| Thời gian | Lúc giao dịch xảy ra, lúc gửi/nhận dữ liệu, lúc kiểm và chấp nhận |
| Bằng chứng | Phiếu thu, biên nhận, chứng từ kênh thanh toán hoặc tài liệu xác minh phù hợp |
| Bàn giao tiếp | Bảng kê, kỳ nộp, người nhận tiền tiếp theo, số thực nhận và phần chênh lệch |
| Sửa sai | Giao dịch bị xét lại, lý do, quyền duyệt, kết quả thay thế/bù trừ theo quy trình và lịch sử |

Chỉ lưu số điện thoại người trả cùng số tiền là không đủ để phân biệt thu lại một khoản với thu cho một nghĩa vụ khác.

### 4.2. Hai phép đối chiếu phục vụ hai câu hỏi

**Đối chiếu với bên trả** xác định họ còn phải thanh toán bao nhiêu trong phạm vi nghĩa vụ đã chốt. Với dữ liệu cùng đơn vị tiền, không có hoàn tiền và không có khoản thanh toán đang tranh chấp, có thể dùng:

`Còn phải thu = Nghĩa vụ hợp lệ sau điều chỉnh − Tổng thanh toán được phân bổ hợp lệ`.

Kết quả âm là dấu hiệu thu thừa hoặc phân bổ sai cần xử lý, không tự trở thành doanh thu hay quyền giữ tiền. Khi có hoàn tiền, phải theo dõi quyết định hoàn và tiền hoàn thực trả riêng, không chỉ sửa công thức cho hết số âm.

**Đối chiếu với người thu** xác định nghĩa vụ bàn giao tiền đã thu. Trong một kỳ không có tiền đầu kỳ, chuyển người giữ hay hoàn tiền, có thể dùng:

`Còn phải bàn giao = Tổng tiền thực thu hợp lệ trong kỳ − Tổng tiền bên nhận xác nhận thực nhận`.

Số còn phải bàn giao không chứng minh từng ấy tiền đang hiện hữu trong túi nhân viên. Nó cho biết khoản chưa có đủ bằng chứng hoàn tất bàn giao. Nếu có chuyển tiền giữa nhân viên, phải nối cả hai phía của cùng giao dịch; không trừ cho bên giao trước khi bên nhận xác nhận theo quy trình.

## 5. Quy tắc riêng cho nhận một phần, thay đổi phí và điều kiện thanh toán

### 5.1. Nhận một phần không được suy phí bằng tỷ lệ tùy ý

Một vận đơn có A, B, C nhưng chỉ nhận A và B phải được áp quy tắc đã chốt: thu theo kiện nhận, thu phí tối thiểu cho lượt lấy hay giữ phí vận đơn chung. Mỗi cách có thể hợp lệ trong một dịch vụ riêng. Người phân tích phải nêu dữ liệu và kết quả cụ thể, không tự mặc định nhận hai trong ba kiện thì thu hai phần ba tổng phí.

Nếu chưa đủ căn cứ chốt phí sau khi nhận tách, phần nghĩa vụ cần ở trạng thái chờ xử lý theo chính sách. Không giữ nguyên khoản dự kiến rồi ghi rằng người gửi đã trả thiếu, trừ khi chính khoản đó thực sự vẫn là nghĩa vụ có hiệu lực.

### 5.2. Phí thay đổi sau cân hoặc thay dịch vụ

Số cân được xác minh có thể làm thay căn cứ tính cước, nhưng số phí mới chỉ có hiệu lực sau bước cần thiết của thỏa thuận. Cần giữ bản phí cũ, lý do thay, phạm vi, người duyệt và kết quả thông báo/chấp thuận. Phần tăng được thu bổ sung hoặc ghi nợ đúng bên trả, không tự cộng vào COD của người nhận để thu hộ nhân viên lấy hàng.

Nếu nghĩa vụ được giảm sau khi đã thu đủ, phải xác định có tiền thừa, quyết định hoàn và người thực hiện hoàn. Giảm nghĩa vụ không làm tiền đã thu biến mất; xóa phiếu thu cũng không chứng minh người gửi đã nhận lại tiền.

### 5.3. Người gửi không có đủ tiền hoặc yêu cầu đổi bên trả

Các hướng có thể được dịch vụ cho phép gồm thu qua kênh khác, ghi nợ tài khoản được duyệt, thu một phần với nghĩa vụ còn mở hoặc đổi bên trả sau chấp thuận. Mỗi hướng cần điều kiện và thẩm quyền. Nếu không hướng nào được phép, ghi rõ phần hàng và công việc chưa được thực hiện theo quy trình.

Yêu cầu “nhờ thu thêm của khách lúc giao” là một đề nghị thay cấu hình, không phải quyền của nhân viên. Cần tránh thu cả hai đầu vì bản cũ chưa được thu hồi hoặc vì cùng một nghĩa vụ phí bị tạo lại dưới tên COD.

### 5.4. Một lần thanh toán có nhiều thành phần

Trong một **nhánh độc lập** của dịch vụ, giả sử người nhận đã được chấp thuận trả 400.000 đồng tiền hàng và 45.000 đồng phí vận chuyển. Một giao dịch 445.000 đồng có thể có hai dòng phân bổ: 400.000 cho nghĩa vụ thu hộ với bên hưởng chủ hàng, 45.000 cho nghĩa vụ dịch vụ với bên hưởng hãng. Chỉ dùng cấu hình này khi hợp đồng cho phép; không áp nó vào ví dụ chính, nơi người gửi đã trả phí ở đầu lấy.

Nếu sau đó chuyển trả COD cho chủ hàng, không tự chuyển cả 445.000 hoặc chỉ 355.000. Phải theo bảng phân bổ và quy tắc đối soát đã chốt. Nếu có cơ chế khấu trừ phí hợp lệ thì tạo bảng kê riêng thể hiện khoản COD gốc, nghĩa vụ phí, căn cứ khấu trừ và số chuyển ròng; không sửa giao dịch khách đã trả để che mất thành phần.

## 6. Ví dụ hoàn chỉnh: phí đã nộp đủ nhưng COD vẫn còn chênh lệch

### 6.1. Dữ kiện và cấu hình đã chốt

Khách hàng `CH-77` tạo đơn `DH-77`, vận đơn `VD-77`, dự kiến ba kiện hàng thông thường. Đơn vị vận chuyển `VT-77` được yêu cầu thu phí từ người gửi ở điểm lấy và thu hộ tiền hàng từ người nhận khi giao. Nhân viên lấy `NV-L` có quyền thu phí; nhân viên giao `NV-G` có quyền thu COD. Quỹ `Q-PHI` và `Q-COD` được phép nhận từng nhóm tiền tương ứng.

| Kiện | Phí vận chuyển theo kiện | Dịch vụ đóng gói bổ sung | COD tiền hàng đã phân bổ |
|---|---:|---:|---:|
| `K-A` | 45.000 | 0 | 400.000 |
| `K-B` | 55.000 | 20.000 | 300.000 |
| `K-C` | 40.000 | 0 | 200.000 |
| Tổng dự kiến | 140.000 | 20.000 | 900.000 |

Đơn vị tiền trong toàn bộ ví dụ là VND. Các quy tắc giả định:

- Phí tại lấy tính trên kiện thực nhận; phí đóng gói chỉ tính khi dịch vụ đó được xác nhận đã thực hiện. Không có phí tối thiểu cho lượt lấy trong tình huống này.
- Cho nhận từng kiện. Người gửi rút `K-C` trước nhận giữ và hai bên xác nhận `K-C` không bàn giao. Hai kiện A/B vẫn được chấp thuận vận chuyển.
- Việc đóng gói thêm cho B đã hoàn thành có bằng chứng trước thu phí. Phí cuối là `45.000 + 55.000 + 20.000 = 120.000`.
- A/B được giao riêng; người nhận chỉ trả COD tương ứng phần được giao. COD chưa thu của C không phát sinh khoản phải nộp.
- Không khấu trừ phí tại lấy vào COD; không tự dùng tiền nhóm này bù chênh nhóm kia. Không có hoàn tiền, phí phát sinh hoặc khoản tiền đầu kỳ trong luồng chính.
- Thu tiền, nộp quỹ và chuyển trả chủ hàng là các mốc riêng. Ví dụ dừng ở đối chiếu nộp quỹ; chưa cung cấp bằng chứng chuyển trả COD cho `CH-77`.

### 6.2. Nhật ký sự việc và bản tin

D0 là ngày lấy; D1, D2 là hai ngày sau. Mốc nhận dữ liệu được tách với mốc sự việc để giải thích mất kết nối.

| Sự việc | Phạm vi và bằng chứng | Kết luận nghiệp vụ |
|---|---|---|
| D0 09:00 | Chốt chỉ dẫn dự kiến theo ba kiện | Chưa có hàng thực nhận và chưa có tiền thực thu |
| D0 09:12 | `BG-01` xác nhận VT-77 nhận A/B; người gửi rút C, nhân viên chưa từng nhận C | Hãng giữ hai kiện; C hủy trước nhận theo phạm vi đã duyệt |
| D0 09:15 | Đóng gói B được xác nhận; nghĩa vụ phí `PHI-77-v2` chốt 120.000 | Thay bản dự kiến 160.000 bằng bản phí cuối có căn cứ |
| D0 09:18 | Người gửi đưa 200.000 tiền mặt; NV-L trả 80.000; phiếu `THU-PHI-01` xác nhận 120.000 | Người gửi đã thanh toán đủ phí 120.000 |
| D0 10:05 | Thiết bị gửi `THU-PHI-01` lần đầu sau mất mạng | Kiểm và chấp nhận khoản thu xảy ra lúc 09:18 |
| D0 10:07 | Thiết bị gửi lại cùng `THU-PHI-01`, cùng nội dung | Lưu dấu nhận lại; không tạo giao dịch phí thứ hai |
| D0 17:00 | NV-L lập bảng kê `NOP-PHI-01` cho khoản 120.000; Q-PHI kiểm nhận thực tế 115.000 | Có 5.000 chưa hoàn tất nghĩa vụ nộp; người gửi không còn nợ phí |
| D1 08:20 | NV-L nộp bổ sung 5.000; Q-PHI xác nhận và nối `NOP-PHI-02` với cùng khoản còn mở | Phí đã nộp đủ tổng 120.000; không tạo thêm phí hoặc thu lại của người gửi |
| D1 14:00 | `LG-A-01` giao A; POD-A hợp lệ; khoản `THU-COD-A` là 400.000 | A giao thành công; COD thực thu 400.000 |
| D1 14:30 | `LG-B-01` không giao được vì người nhận vắng; B vẫn được NV-G giữ theo quy trình | B chưa giao; COD B thực thu 0, phần phải thu còn 300.000 |
| D1 15:00 | Cùng sự kiện kết quả A và `THU-COD-A` được gửi lại | Không tăng số lần giao thành công hoặc COD A |
| D2 10:00 | `LG-B-02` giao B, POD-B và `THU-COD-B` xác nhận 300.000 | B giao thành công; tổng COD thực thu 700.000 |
| D2 10:15 | Bản tin phân công cũ của `LG-B-01` đến muộn | Bổ sung lịch sử; không đưa B về đang giao và không mở lại khoản thu đã hoàn tất |
| D2 17:00 | Bảng kê `NOP-COD-01` đối chiếu A/B; Q-COD xác nhận thực nhận 690.000 | COD còn chênh nộp 10.000; không sửa số khách đã trả |

Các dòng quét hay bản tin trong bảng phải nối với đúng sự việc. Nếu cùng mã nhưng nội dung số tiền khác, không áp quy tắc bỏ bản trùng một cách máy móc; đó là xung đột cần xác minh trước khi đưa vào tổng được chấp nhận.

### 6.3. Sản phẩm đầu ra: các bảng đối chiếu không đánh tráo đối tượng

**Bảng hàng sau D2 17:00**:

| Phạm vi | Kết quả | Phần còn phải theo dõi |
|---|---|---|
| A | Đã nhận lúc lấy, đã giao tại LG-A-01, có POD-A | Không còn công việc giao cho A trong tình huống |
| B | Đã nhận lúc lấy; LG-B-01 thất bại; LG-B-02 thành công, có POD-B | Giữ lịch sử hai lần giao, không gộp thành hai lần thu |
| C | Rút trước nhận, có quyết định và danh sách không bàn giao | Không hiển thị là hãng đã nhận rồi hoàn; không có COD thực thu |
| VD-77 | Hai kiện được nhận đều đã giao; một phần dự kiến bị rút trước nhận | Lịch sử phạm vi ba kiện ban đầu vẫn còn; hiện rõ căn cứ thu hẹp |
| DH-77 | Hai phần A/B hoàn tất giao; C xử lý thương mại theo quyết định của khách | Không dùng tiền nộp thiếu để đảo kết quả giao A/B |

**Bảng thanh toán của bên trả**:

| Nghĩa vụ | Phải thanh toán hợp lệ | Thực trả được chấp nhận | Còn phải thu từ bên trả |
|---|---:|---:|---:|
| Phí dịch vụ của A/B và đóng gói B | 120.000 | 120.000 từ người gửi | 0 |
| COD A | 400.000 | 400.000 từ người nhận | 0 |
| COD B | 300.000 | 300.000 từ người nhận | 0 |
| COD C trong luồng đã rút trước nhận | Không còn yêu cầu thu theo cấu hình đã duyệt | 0 | 0 |

Số 200.000 của COD C trong bản dự kiến được giữ như dữ liệu lịch sử, không được gọi là tiền nhân viên làm thất thoát. Đối với nghĩa vụ thương mại giữa người mua và người bán, hệ thống vận chuyển không tự kết luận đã được thanh toán hoặc xóa nợ ngoài phạm vi thỏa thuận thu hộ.

**Bảng tiền đã thu và bàn giao quỹ**:

| Nhóm tiền | Số thực thu hợp lệ | Số quỹ đã xác nhận | Chênh nghĩa vụ nộp tại D2 17:00 |
|---|---:|---:|---:|
| Phí tại lấy | 120.000 | 115.000 + 5.000 = 120.000 | 0 |
| COD A/B | 700.000 | 690.000 | 10.000 |

Tổng hai nhóm thực thu là 820.000; số quỹ xác nhận tổng là 810.000. Tổng gộp này dùng để kiểm bảo toàn dữ liệu trong tình huống, không phải kết luận doanh thu, tiền phải chuyển chủ hàng hoặc cơ sở cho phép bù trừ. Người vận hành vẫn cần hai dòng vì bên hưởng và việc phải làm tiếp khác nhau.

**Hồ sơ chênh COD `CL-COD-01`** cần ghi: bảng kê và kỳ liên quan; hai khoản THU-COD-A/B; 700.000 phải nộp; 690.000 quỹ thực nhận; chênh 10.000; người đang chịu nghĩa vụ giải trình/nộp theo quy trình; người xác minh; thời hạn xử lý và kết quả phê duyệt. Không mặc định chênh là phí, tiền tip, mất cắp hoặc lỗi đếm khi chưa đủ bằng chứng.

### 6.4. Vì sao thiết kế các ranh giới này?

1. **Chốt phạm vi nhận trước khi chốt phí theo cấu hình của ví dụ.** Nếu lấy toàn bộ 160.000 từ bản dự kiến, người gửi bị thu cả phí C chưa được thực hiện. Vẫn phải giữ bản cũ để giải thích thay đổi, thay vì sửa âm thầm.
2. **Giao dịch thanh toán có định danh riêng.** Hai lần gửi THU-PHI-01 không làm phí tăng từ 120.000 lên 240.000; khoản nộp bổ sung 5.000 lại là giao dịch bàn giao mới hợp lệ, không phải một bản gửi lại để loại bỏ.
3. **Kết quả hàng và tiền được liên kết nhưng không thay thế nhau.** B giao thành công tại LG-B-02 có COD 300.000; lần thất bại trước đó không tạo tiền phải nộp. Q-COD nhận thiếu không làm khách phải trả lại lần nữa.
4. **Bàn giao tiền đòi xác nhận hai phía.** Nếu chỉ tin NV-L bấm nộp 120.000, chênh 5.000 ở D0 biến mất. Khi bổ sung thật và quỹ xác nhận, chỉ đóng phần 5.000 còn mở.
5. **Bên hưởng giúp ngăn bù chéo.** Tiền phí đã khớp không được dùng để chứng minh COD đã khớp. Muốn khấu trừ theo hợp đồng khác phải có căn cứ và bảng kê thể hiện riêng, không đổi lịch sử khoản thu.

### 6.5. Nhánh ngoại lệ độc lập: phí tăng sau khi đã thu

Giả sử thay cho luồng phí cuối ở trên, sau lấy xuất hiện một căn cứ điều chỉnh được phép xem xét tăng 15.000 đồng. Đây là nhánh riêng, **không cộng vào tổng 820.000 của luồng chính**. Cần kiểm phiên bản bảng giá, dữ liệu đo được xác minh, điều kiện tăng phí và thẩm quyền/chấp thuận. Trong lúc đề nghị còn chờ, không tự sửa THU-PHI-01 thành 135.000 hay COD B thành 315.000.

Nếu tăng được chấp thuận cho đúng bên trả, tạo nghĩa vụ bổ sung 15.000 và giao dịch thu bổ sung nếu thực sự nhận tiền. Nếu không được chấp thuận, giữ quyết định và hướng xử lý theo hợp đồng, không tạo khoản đã thu. Nếu người gửi đã thanh toán 15.000 nhưng kết quả kênh còn chưa rõ, cần trạng thái chờ xác minh, không yêu cầu trả thêm chỉ để nhanh đóng hồ sơ.

## 7. Ngoại tuyến, quét trùng và sửa sai trong chuỗi tiền

### 7.1. Tách thời điểm sự việc với thời điểm hệ thống biết

Cần giữ thời điểm thu thực tế, thời điểm nộp thực tế và thời điểm nhận dữ liệu. [GS1 EPCIS](https://ref.gs1.org/standards/epcis/2.0.1/) phân biệt thông tin thời gian xảy ra sự kiện với thời gian ghi nhận ở kho sự kiện; mô hình đó hữu ích khi diễn đạt nhật ký logistics. Tuy vậy, EPCIS không tự quy định nghĩa vụ phí, chuẩn mực kế toán hoặc quyền ghi nhận tiền của dịch vụ trong bài.

Ở D0 09:30, máy chủ có thể chưa biết khoản phí đã thu lúc 09:18. Trạng thái báo cáo cần thể hiện dữ liệu còn chờ, không tự kết luận khách chưa trả. Sau khi bản tin đến và được chấp nhận, có thể cập nhật báo cáo hồi cứu với căn cứ và mốc biết dữ liệu; không sửa lịch sử hiển thị như thể máy chủ đã biết từ đầu.

### 7.2. Một giao dịch gửi lại khác hai giao dịch thật

Chống trùng cần xem định danh nguồn, loại giao dịch, nghĩa vụ, người thực hiện và nội dung được chấp nhận. Không dùng “cùng vận đơn, cùng số tiền, cùng ngày” làm điều kiện duy nhất: khách có thể thanh toán hai phần bằng nhau, hoặc nhân viên nộp bổ sung một phần cùng giá trị với khoản trước.

Khi hai bản cùng mã khác số tiền hoặc khác bên hưởng, giữ nguồn và mở xung đột. Đừng chọn bản đến sau để thay vì có thể làm mất dấu sai phạm vi hoặc lỗi nhập. Kết quả tài chính chỉ thay đổi sau xác minh và quyết định đúng quyền.

### 7.3. Sửa chứng từ không đồng nghĩa sửa tiền thực tế

Nếu phiếu ghi nhầm số hoặc sai nghĩa vụ, cần liên kết phiếu gốc, lý do sửa, bằng chứng, người duyệt và kết quả cập nhật tới các bảng kê liên quan. Nếu khách đã trả tiền thật, hủy hiệu lực phiếu không tự trả tiền cho khách. Nếu khoản đã lên bảng kê chốt, việc sửa phải chỉ ra bảng kê nào bị ảnh hưởng và việc theo sau đã được nhận xử lý chưa.

Không dùng thao tác xóa giao dịch 120.000 rồi tạo lại 115.000 để làm khớp số nộp quỹ của D0. Cách đó đẩy chênh lệch của nhân viên sang người gửi và làm sai cả hai lớp đối chiếu.

### 7.4. Đổi người giữ hoặc hết quyền thu

Chuyển nhiệm vụ lấy không tự chuyển tiền đã thu. Bàn giao tiền cần chỉ ra khoản, số tiền, người giao/nhận và mốc xác nhận; trong lúc chỉ có phía giao khai, không đóng nghĩa vụ một cách mặc định. Thu hồi quyền hiện tại không được xóa giao dịch trước đó đã có căn cứ, nhưng bản thu phát sinh trong thời gian quyền bị tranh chấp phải được xét đúng mốc hiệu lực và bằng chứng.

Nếu nhiều đơn đi chung một túi tiền hoặc một lần nộp quỹ, bảng kê phân bổ phải nối được từng khoản thu. Gộp để vận chuyển tiền không được làm mất loại phí/COD, bên hưởng hoặc quyền phát hiện thiếu của một khoản cụ thể.

## 8. Quy tắc nghiệp vụ và tiêu chí nghiệm thu

Bộ quy tắc dưới đây phù hợp với dịch vụ giả định của bài. Khi đưa vào backlog, cần thay bằng cấu hình thật của doanh nghiệp và gắn với mẫu bằng chứng được chấp nhận.

| Mã | Điều kiện đầu vào | Kết quả được nghiệm thu |
|---|---|---|
| NT-01 | A/B được thực nhận, C rút trước nhận; quy tắc phí theo kiện nhận | Phí cuối 120.000, có bản v2 và lịch sử 160.000 dự kiến; không mở nợ 40.000 cho C |
| NT-02 | Người gửi đưa 200.000 và được trả 80.000 | THU-PHI-01 có thanh toán 120.000; tiền đưa/tiền thừa là thông tin giải thích, không tăng nghĩa vụ |
| NT-03 | Cùng THU-PHI-01 được gửi lại không đổi nội dung | Một thanh toán được tính vào tổng; lịch sử nhận lại không tạo phiếu thu thứ hai |
| NT-04 | Người gửi đã trả 120.000, quỹ mới xác nhận 115.000 | Hiển thị khách còn phải trả 0, nhân viên còn nghĩa vụ nộp 5.000; mở đúng đầu mối xử lý |
| NT-05 | Quỹ xác nhận nộp bổ sung 5.000 cho phần còn mở | Tổng phí đã nộp 120.000; không tạo khoản thu phí mới hoặc thu lại của khách |
| NT-06 | B chưa giao ở LG-B-01, chưa nhận tiền người nhận | Không tạo COD thực thu 300.000; vẫn giữ nhiệm vụ/bước xử lý của B theo chính sách |
| NT-07 | A/B giao có POD, các khoản thu được xác nhận 400.000/300.000 | Tổng COD thực thu 700.000, không lấy 900.000 dự kiến hoặc tổng phí để thay |
| NT-08 | COD thực thu 700.000, quỹ nhận 690.000 | Chênh nộp 10.000; không sửa POD hoặc yêu cầu khách thanh toán lại 10.000 |
| NT-09 | Có đề nghị đổi phí nhưng chưa đủ phê duyệt | Chỉ dẫn thu cũ còn hiệu lực theo quy tắc; đề nghị chưa tự tăng tiền phải thu hoặc COD |
| NT-10 | Đã nộp đủ COD nhưng chưa có chứng từ chuyển trả chủ hàng | Chỉ chốt mốc nộp đủ; chưa hiển thị đã chuyển trả chủ hàng |
| NT-11 | Hai bản cùng định danh giao dịch nhưng số tiền khác | Lưu cả nguồn, có trạng thái xung đột/người xử lý; không cộng hai bản hoặc lấy bản mới nhất tự động |
| NT-12 | Một giao dịch thanh toán chứa phí và COD theo cấu hình cho phép | Tổng phân bổ đúng số thanh toán, từng dòng có nghĩa vụ/bên hưởng; không bị tính hai lần ở tổng tiền |

Ví dụ Given–When–Then cho NT-04:

- **Given:** THU-PHI-01 được chấp nhận là người gửi đã thanh toán 120.000; không có quyết định giảm hoặc hoàn.
- **When:** Q-PHI xác nhận chỉ nhận 115.000 từ NV-L trong NOP-PHI-01.
- **Then:** Nghĩa vụ với người gửi vẫn đã trả đủ; tạo chênh bàn giao 5.000 gắn NV-L và bảng kê, hiển thị người xử lý; không thay THU-PHI-01 hoặc trạng thái nhận hai kiện.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Ghi một số “tiền của đơn” cho cả phí và COD | Không xác định được bên trả, bên hưởng và khoản đang thiếu ở bước nào | Lập nghĩa vụ theo loại/thành phần, nối giao dịch và bảng kê đúng phạm vi |
| Thu toàn bộ phí dự kiến dù số kiện thực nhận đã giảm | Khách bị coi trả thiếu hoặc bị thu cho dịch vụ không phát sinh theo thỏa thuận | Chốt lại bằng quy tắc tính phí của dịch vụ, giữ phiên bản và quyết định nhận tách |
| Ghi tiền khách đưa thay số thanh toán sau trả lại | Thực thu tăng giả, nhân viên bị yêu cầu nộp cả tiền thừa đã trả | Ghi giao dịch thanh toán 120.000, lưu 200.000/80.000 làm dữ kiện đối chiếu |
| Thấy quỹ thiếu thì sửa giảm phiếu khách đã trả | Chênh nộp bị đẩy sang khách, mất căn cứ tra soát | Giữ khoản thu được xác minh; mở hồ sơ chênh đúng người/bảng kê |
| Coi ảnh chuyển tiền hoặc nút “đã nộp” là quỹ đã nhận | Đóng nghĩa vụ khi giao dịch chưa thành công hoặc số thực nhận chưa khớp | Dùng nguồn xác nhận được quy trình chấp nhận; giữ chờ xác minh khi chưa đủ |
| Gửi lại bản quét hoặc phiếu làm tăng tổng thu | Thu trùng, chuyển trả dư và báo cáo sai | Nhận diện giao dịch nghiệp vụ ổn định, xử lý xung đột nội dung riêng |
| Cộng phí phát sinh vào COD mà không đổi cấu hình có quyền | Thu sai bên, có nguy cơ thu phí hai lần và chuyển trả sai | Tạo đề nghị điều chỉnh/đổi bên trả; chỉ áp khi đủ điều kiện, có phân bổ và lịch sử |
| Dùng “giao thành công” để đóng thu, nộp và chuyển chủ hàng | Không còn hàng chờ nhưng tiền vẫn thiếu mà không có đầu mối | Tách ba mốc giao/thu/nộp và mốc chuyển trả; chỉ đóng mốc đã có bằng chứng |

## Bài thực hành

Các bài sau là tình huống độc lập, không cộng số liệu vào luồng DH-77. Hãy giải theo dữ kiện được nêu; nếu còn thiếu căn cứ, ghi rõ trạng thái chờ và người cần xác minh thay vì tự bổ sung giao dịch.

### Bài 1 — Tiền đưa, tiền thanh toán và tiền nộp

Lượt lấy có nghĩa vụ phí đã chốt 85.000 đồng. Người gửi đưa 100.000, nhân viên trả 15.000, phiếu thu hợp lệ. Cuối ca quỹ xác nhận nhận 80.000 cho đúng khoản đó. Không có khoản khác, hoàn tiền hoặc chi phí được phép trừ.

Yêu cầu: lập bảng gồm nghĩa vụ với người gửi, thanh toán hợp lệ, khách còn phải trả, số phải nộp, quỹ thực nhận và chênh. Nêu hai hành động cần giao cho vận hành và một thao tác bị cấm dù nó làm bảng kê khớp.


### Bài 2 — Nhận hai kiện nhưng phí không chia đều

Vận đơn dự kiến A/B/C. Cấu hình giả định tính phí theo kiện thực nhận: A 30.000, B 50.000, C 70.000. Chỉ A/B được bàn giao; C chưa sẵn sàng và có chủ thể xử lý phần còn lại, chưa hủy nghĩa vụ thương mại. Dịch vụ cho nhận tách, không có phí tối thiểu. Người gửi trả 80.000 hợp lệ. COD đã phân bổ A 200.000, B 500.000, C 300.000; A giao thành công và thu 200.000, B chưa giao, C chưa nhận. Máy chủ nhận hai bản cùng mã khoản COD của A.

Yêu cầu: chốt phí lần lấy; xác định phí người gửi còn phải trả cho lần đã nhận; lập kết quả hàng và COD từng kiện; phân biệt tiền chưa thu của B/C với chênh nộp. Chưa có dữ liệu quỹ, nên nêu kết luận nào chưa được phép đưa ra.


### Bài 3 — Đề nghị chuyển phí sang người nhận khi thiết bị mất mạng

Nghĩa vụ phí 60.000 đang có hiệu lực với người gửi. NV-L đã thu 60.000 lúc 09:05 và cấp phiếu `P-03`; do mất mạng, 09:40 máy chủ mới nhận và chấp nhận bản tin. Lúc 09:10, chủ tài khoản gửi đề nghị để người nhận trả khoản phí này ở lần giao. Đề nghị chưa được duyệt. COD tiền hàng 450.000 không thay đổi. Hệ thống điều phối muốn in nhãn mới ghi thu khi giao 510.000 để “đỡ bỏ sót phí”.

Yêu cầu: lập kết quả theo mốc 09:12 và 09:45, tách điều máy chủ biết với giao dịch được xác minh. Nêu số được giao thu cho người nhận và điều kiện cần nếu sau này được phép đổi bên trả. Đề xuất ba tiêu chí nghiệm thu chống thu kép/sửa lịch sử.


### Bài 4 — Giảm phí đã nộp và hoàn tiền không được bù chéo COD

Đây là tình huống độc lập, đơn vị VND. Phí `PHI-04-v1` là 100.000, người gửi đã trả đủ bằng giao dịch `THU-04`; không có tiền đầu kỳ. Lúc 12:00, quỹ phí xác nhận nhận đủ 100.000 từ nhân viên lấy. Lúc 13:00, người có quyền duyệt giảm nghĩa vụ phí xuống 80.000 bằng `PHI-04-v2`, đồng thời duyệt hoàn 20.000 cho người gửi. Tại 13:10, chưa có giao dịch hoàn được thực hiện. Đến 14:00, quỹ phí trả 20.000 cho đúng người gửi và có xác nhận nhận tiền hợp lệ `HOAN-04`; dữ liệu được hệ thống chấp nhận lúc 14:05. Cùng `HOAN-04` được gửi lại không đổi lúc 14:08.

Một vận đơn khác của cùng khách có hai kiện D/E đã giao trong các lần giao riêng, POD hợp lệ và COD thực thu lần lượt 350.000/250.000. Quỹ COD xác nhận chỉ nhận 590.000 lúc 15:00. Chính sách không cho bù trừ giữa hai nhóm tiền, không có phí hoặc giao dịch khác. Mọi sự việc trên đều đã được chấp nhận trước mốc 15:10.

Yêu cầu:

- Lập bảng tại 13:10 và 15:10: nghĩa vụ phí hiện hành, thanh toán gốc, tiền hoàn được xác nhận, phần hoàn còn phải làm và tình trạng người gửi còn phải trả hay không.
- Lập hai dòng đối chiếu quỹ riêng cho phí và COD tại 15:10; thể hiện thu vào, chi hoàn và số nhân viên đã nộp, không sửa lịch sử nộp phí 100.000 thành 80.000.
- Xác định người phải xử lý phần còn mở và số tiền; nêu vì sao không lấy hoàn phí 20.000 để đóng chênh COD 10.000.
- Viết ba tiêu chí nghiệm thu cho bản gửi lại hoàn tiền, điều chỉnh nghĩa vụ và kết quả giao D/E.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

1. **Bài 1 — Đối chiếu đúng bên:** Thanh toán hợp lệ là 85.000, khách không còn phải trả. Quỹ nhận 80.000 nên còn chênh bàn giao 5.000, không phải khách nợ 5.000. Cần đối chiếu biên nhận/quỹ và giao người xử lý/nộp phần còn thiếu theo quy trình. Không được sửa phiếu 85.000 thành 80.000 chỉ vì số nộp thấp hơn.

   | Đại lượng | Kết quả (VND) |
   |---|---:|
   | Nghĩa vụ phí với người gửi | 85.000 |
   | Tiền khách đưa / đã trả lại | 100.000 / 15.000 |
   | Thanh toán hợp lệ / khách còn phải trả | 85.000 / 0 |
   | Nhân viên phải nộp / quỹ thực nhận | 85.000 / 80.000 |
   | Chênh bàn giao còn mở | 5.000 |

2. **Bài 2 — Không chia theo số kiện:** Phí A/B là 80.000, đã trả đủ; không tính hai phần ba của tổng 150.000 thành 100.000. A thực thu 200.000 một lần; B thực thu 0 và còn phải xử lý giao; C chưa được hãng nhận giữ, không tự có khoản COD phải nộp. Chưa có bảng kê và xác nhận quỹ thì chưa xác định nộp đủ/thiếu. Việc C chưa bàn giao không tự đóng hay xóa phần việc theo hợp đồng; cần giữ người xử lý và quyết định tiếp theo.

   | Kiện | Kết quả hàng theo dữ kiện | COD thực thu (VND) | Kết luận về nộp quỹ |
   |---|---|---:|---|
   | A | Đã giao với căn cứ được nêu | 200.000, bản gửi lại không cộng thêm | Chưa có dữ liệu xác nhận |
   | B | Đã nhận lúc lấy, chưa giao | 0 | Chưa có tiền thực thu để suy chênh nộp |
   | C | Chưa bàn giao cho hãng, phần việc còn mở | 0 | Không tạo khoản nhân viên phải nộp từ COD kế hoạch |

3. **Bài 3 — Chỉ dẫn chưa duyệt không tạo lần thu thứ hai:** Tại 09:12, hệ thống chưa đủ dữ liệu để khẳng định thu thực tế, phải giữ phần chờ xác minh; đề nghị chưa duyệt không đổi nghĩa vụ. Tại 09:45, đã có căn cứ phí 60.000 được người gửi trả lúc 09:05. Người nhận chỉ được yêu cầu trả COD 450.000 trong cấu hình hiện tại. Nếu đổi bên trả về sau, cần căn cứ chấp thuận và xử lý khoản người gửi đã trả bằng quy trình hoàn/điều chỉnh thích hợp, không in thêm 60.000 ngay. Tiêu chí kiểm: bản gửi lại P-03 chỉ tính một khoản; đề nghị chưa duyệt không tăng COD; mọi hoàn tiền phải có chứng từ thực trả riêng, không chỉ hủy phiếu P-03. Có thể bổ sung kiểm báo cáo theo mốc biết dữ liệu để không giả vờ hệ thống đã biết khoản thu từ 09:05.

   | Mốc chốt | Phí mà máy chủ có thể kết luận | Cấu hình được giao thu cho người nhận |
   |---|---|---|
   | 09:12 | Chưa xác minh giao dịch ngoại tuyến; đề nghị đổi bên trả còn chờ | Chỉ COD tiền hàng 450.000, không cộng 60.000 |
   | 09:45 | Đã chấp nhận người gửi trả phí 60.000 tại 09:05 | Vẫn chỉ COD 450.000; chưa có đổi cấu hình được duyệt |

4. **Bài 4 — Theo dõi hoàn phí và chênh COD như hai việc khác nhau:** kết quả phí là bảng dưới. Tại 13:10, nghĩa vụ hợp lệ đã giảm nhưng tiền chưa hoàn; phải mở công việc hoàn 20.000 cho quỹ phí, không tạo nợ mới cho người gửi. Tại 15:10, chỉ một giao dịch hoàn 20.000 được tính vì bản 14:08 là gửi lại cùng kết quả. Thanh toán gốc 100.000 và lần nộp 100.000 vẫn là sự việc lịch sử, không được đổi thành 80.000.

   | Mốc | Nghĩa vụ phí hiện hành | Thanh toán gốc | Hoàn thực trả đã xác nhận | Còn phải hoàn | Người gửi còn phải trả |
   |---|---:|---:|---:|---:|---:|
   | 13:10 | 80.000 | 100.000 | 0 | 20.000 | 0 |
   | 15:10 | 80.000 | 100.000 | 20.000 | 0 | 0 |

   | Nhóm tại 15:10 | Thu từ bên trả | Nhân viên đã nộp, quỹ xác nhận | Quỹ chi hoàn đã xác nhận | Kết quả cần theo dõi |
   |---|---:|---:|---:|---|
   | Phí | 100.000 gốc | 100.000 | 20.000 | Thanh toán ròng 80.000; không còn chênh nộp hoặc việc hoàn trong bài |
   | COD D/E | 600.000 | 590.000 | 0 | Còn chênh nộp 10.000, giao đầu mối nộp/xác minh theo bảng kê |

   Quỹ phí đã thực trả 20.000 cho người gửi, còn chênh COD liên quan tiền người giao đã thu và phải bàn giao cho nhóm thu hộ. Khác nghĩa vụ, bên hưởng và chiều chuyển nên không được bù chéo; cũng không được đòi người nhận trả thêm 10.000. Ba tiêu chí nghiệm thu: (a) nhận lại cùng `HOAN-04` không tăng hoàn lên 40.000; (b) duyệt `PHI-04-v2` tạo phần hoàn còn mở 20.000 nhưng chỉ chứng từ thực trả mới đóng nó; (c) thiếu nộp COD không đổi POD hoặc 350.000/250.000 đã thu của D/E, phải tạo chênh riêng 10.000. Mọi bảng đều nối được chứng từ gốc, quyết định giảm và giao dịch hoàn.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một lượt lấy hoàn tất không chứng minh tiền phí đã được nộp đủ vào quỹ?
2. Người gửi đã trả phí, vậy trong trường hợp nào một lần thanh toán ở đầu giao vẫn có thể chứa cả phí và COD mà không phải thu trùng?
3. Vì sao không thể loại bản trùng chỉ bằng điều kiện cùng vận đơn và cùng số tiền?
4. Một POD hợp lệ cho kiện A cho phép kết luận gì về COD của kiện B chưa giao?
5. Khi phí đã thu được duyệt giảm, điều gì còn thiếu để kết luận người gửi đã nhận lại tiền thừa?
6. Tại mốc báo cáo chưa nhận dữ liệu ngoại tuyến, vì sao cần phân biệt chưa biết khoản thu với đã xác minh là chưa thu?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Hoàn tất lượt lấy chỉ xác nhận phần công việc hàng theo phạm vi và bằng chứng của lần đó. Nghĩa vụ nộp tiền cần xác nhận thực nhận từ quỹ; nếu khách trả đủ mà quỹ thiếu thì người gửi không bị biến thành bên còn nợ.
2. Chỉ khi đó là các thành phần nghĩa vụ còn hiệu lực, chưa được thanh toán, có đúng bên trả/bên hưởng và cấu hình cho phép phân bổ chung. Phí đã thu ở đầu gửi không được tạo lại dưới tên COD; nếu đổi bên trả phải xử lý khoản cũ và điều chỉnh có căn cứ trước khi thu mới.
3. Hai lần trả một phần hoặc hai lần nộp bổ sung có thể bằng nhau trong cùng vận đơn. Cần định danh giao dịch ổn định, nguồn và nội dung; cùng mã nhưng nội dung khác là xung đột phải xét, không phải hai khoản tự cộng hoặc bản mới tự thắng.
4. Chỉ có căn cứ kết quả giao trong phạm vi A; tiền thực thu của A vẫn cần căn cứ tiền phù hợp. POD A không chứng minh B đã giao hay đã thu, nên không làm COD kế hoạch của B thành khoản nhân viên phải nộp.
5. Cần giao dịch hoàn thực tế cho đúng người nhận cùng bằng chứng được quy trình chấp nhận. Quyết định giảm xác định quyền được hoàn hoặc khoản thừa, nhưng không tự chuyển tiền hay xóa lịch sử phiếu thu và lần nộp trước đó.
6. Chưa nhận dữ liệu là giới hạn của điều hệ thống biết; sự việc có thể đã phát sinh ngoài hiện trường. Cần giao người xác minh, giữ mốc biết/chấp nhận và cập nhật hồi cứu có căn cứ, không yêu cầu khách trả lại chỉ vì máy chủ chưa có bản tin.

</details>

## Checklist nghiệm thu

- [ ] Mỗi nghĩa vụ ghi rõ loại/thành phần, bên trả, bên hưởng, tiền tệ, phạm vi kiện và phiên bản được áp dụng.
- [ ] Phí khi nhận tách được tính bằng quy tắc đã chốt; không chia tỷ lệ theo số kiện nếu chưa được phép.
- [ ] Giao dịch tiền mặt phân biệt tiền đưa, tiền trả lại và thanh toán hợp lệ; tổng phân bổ khớp số thanh toán.
- [ ] Nhân viên và kênh thu có quyền đúng loại khoản, thời điểm và hạn mức theo cấu hình dịch vụ.
- [ ] Gửi lại cùng giao dịch không tăng tổng thu/nộp/hoàn; cùng mã khác nội dung mở xung đột có người xử lý.
- [ ] Kết quả giao gắn đúng kiện, lần giao và POD; không tự tạo COD thực thu từ kế hoạch hay lần giao thất bại.
- [ ] Quỹ chỉ đóng phần nộp đã xác nhận thực nhận; khách đã trả đủ không bị gán nợ khi nhân viên nộp thiếu.
- [ ] Điều chỉnh nghĩa vụ và hoàn tiền giữ chứng từ gốc, quyền duyệt và bằng chứng thực trả; không chỉ sửa số cho khớp.
- [ ] Phí và COD được đối chiếu riêng, không bù chéo hay suy đã chuyển trả chủ hàng khi chưa có căn cứ.
- [ ] Báo cáo giữ mốc phát sinh/tiếp nhận/chấp nhận, phần còn mở, người chịu trách nhiệm và thời hạn xử lý.

## 9. Ghi nhớ khi thiết kế màn hình và báo cáo

Màn hình lấy hàng nên giúp nhân viên biết **được nhận kiện nào, được thu khoản nào, của ai và phải xử lý phần chưa rõ ra sao**. Báo cáo tiền cần trả lời riêng: bên trả đã thanh toán đến đâu; người thu đã bàn giao đến đâu; bên hưởng đã nhận đến đâu. Trạng thái giao của kiện hỗ trợ đối chiếu, nhưng không thay thế bất cứ bằng chứng tiền nào trong ba câu hỏi đó.

Điểm kiểm quan trọng nhất của bài là luôn chỉ đúng **khoản còn mở**. Người gửi trả đủ nhưng quỹ nhận thiếu cần một hồ sơ chênh bàn giao; người nhận chưa được giao hàng có thể chưa phát sinh COD thực thu; một bản gửi lại không tạo khoản tiền mới; một quyết định sửa phí không làm tiền đã nhận tự đổi người trả hoặc người hưởng.

## Tài liệu tham khảo

- [DHL Paket: Cash On Delivery shipping made easy](https://www.dhl.de/service-nachnahme-en): tham khảo một dịch vụ thu khoản đã chỉ định ở lần giao và chuyển cho bên gửi. Phạm vi sản phẩm/thị trường của nguồn là riêng; bài không áp mức giá, hạn mức hoặc thời gian chuyển tiền của nguồn thành quy tắc chung.
- [UPS WorldShip: Shipment, Parcel, and Pallet Options](https://www.ups.com/worldshiphelp/WSA/ENG/AppHelp/mergedProjects/CORE/Codes/Shipment_and_Package_Options.htm): tra mục Collect On Delivery và tùy chọn thêm shipping charges để thấy cần làm rõ thành phần và phạm vi thu. Không suy một lựa chọn trên công cụ là cấu hình hợp lệ cho mọi dịch vụ hoặc địa bàn.
- [GS1: EPCIS Standard](https://ref.gs1.org/standards/epcis/2.0.1/): tra ý nghĩa eventTime/recordTime và quan hệ giữa sự kiện với đối tượng, thời gian, địa điểm; phục vụ diễn đạt nhật ký quét và dữ liệu tải muộn. Đây không phải quy định về hạch toán, thu phí hoặc đối soát COD của ví dụ.
