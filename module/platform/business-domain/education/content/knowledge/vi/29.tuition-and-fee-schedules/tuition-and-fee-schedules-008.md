# Tính lại học phí khi thay đổi tín chỉ hoặc học phần

> **Trọng tâm bài học:** Xác lập nghĩa vụ học phí đích sau thay đổi học vụ đã được duyệt, rồi đối chiếu với nghĩa vụ đã ghi nhận để tạo đúng phần chênh lệch. **Nguyên tắc cốt lõi:** Tính theo cơ sở, khóa và phiên bản chính sách áp dụng cho từng lần đăng ký; không đồng nhất giảm phí với hoàn tiền hoặc lấy biểu phí hiện hành để sửa ngược lịch sử.

## Mục tiêu học tập

- Phân biệt tín chỉ đang học, tín chỉ tích lũy và tín chỉ tính phí trong một tình huống thêm/rút học phần.
- Xác định phạm vi tính lại cùng cơ sở, khóa, phiên bản chương trình và chính sách làm căn cứ.
- Tính nghĩa vụ đích, khoản điều chỉnh, nợ còn lại và số dư có từ dữ kiện đăng ký và thanh toán.
- Kiểm chứng giao dịch đổi học phần, sự kiện lặp và thay đổi đồng thời mà không thu trùng hoặc mất lịch sử.
- Thiết kế hồ sơ giải thích kết quả và tiêu chí nghiệm thu cho trường hợp mất ưu đãi hoặc đổi học phần thất bại.

## 1. Phạm vi và kết quả cần đạt

Trong quản lý đào tạo từ tuyển sinh đến tốt nghiệp, học phí không chỉ được tính một lần khi sinh viên đăng ký kỳ học. Sinh viên có thể thêm học phần, đổi lớp học phần, rút đăng ký, học lại hoặc được điều chỉnh số tín chỉ theo chương trình. Mỗi thay đổi có thể làm thay đổi nghĩa vụ tài chính, nhưng **thay đổi học vụ không mặc nhiên đồng nghĩa với thay đổi số tiền phải thu**.

Bài này thuộc chủ đề **Biểu phí đào tạo** của miền nghiệp vụ giáo dục. Trọng tâm là xác định khi nào phải tính lại, tính trên dữ kiện nào, điều chỉnh khoản nào và giải thích được kết quả cho sinh viên, phòng đào tạo và bộ phận tài chính. Không trình bày lại phương pháp phân tích nghiệp vụ tổng quát.

Sau bài học, người học cần phân biệt được:

- Số tín chỉ đang học, số tín chỉ tích lũy và số tín chỉ làm căn cứ tính phí.
- Nghĩa vụ học phí mới với khoản điều chỉnh tăng/giảm và số tiền còn phải thanh toán.
- Đổi lớp học phần với đổi học phần, lần đăng ký mới với lần thi mới.
- Thay đổi danh mục học phần với thay đổi đã được duyệt trên một lần đăng ký cụ thể.
- Chính sách đang có hiệu lực với phiên bản đã được dùng để chốt một khoản thu trong quá khứ.

Mọi quy định và con số trong các ví dụ dưới đây đều là **giả định phục vụ học tập**, không phải quy định chung của các cơ sở giáo dục.

## 2. Các đối tượng phải giữ tách biệt

| Đối tượng | Ý nghĩa khi tính lại học phí | Không được suy diễn |
|---|---|---|
| Học phần | Đơn vị nội dung đào tạo, có mã và phiên bản phù hợp với chương trình | Đổi số tín chỉ trong danh mục không tự sửa mọi đăng ký đã phát sinh |
| Lớp học phần | Một đợt tổ chức giảng dạy học phần, có cơ sở, kỳ, hình thức, lịch và đơn vị tổ chức | Đổi sang lớp khác của cùng học phần không mặc nhiên là học lại |
| Kỳ học | Phạm vi tổng hợp đăng ký, ngưỡng tín chỉ, gói phí hoặc mức trần nếu có | Không cộng các kỳ khác nhau để đạt ngưỡng khi chính sách không cho phép |
| Lần đăng ký | Một lần sinh viên đăng ký học phần theo trạng thái và thời điểm cụ thể | Học lại cùng mã học phần không được ghi đè lên lần đăng ký trước |
| Lần thi | Một lần dự đánh giá trong hoặc liên quan đến một lần đăng ký | Thi lại không tự tạo thêm tín chỉ học phí; có thể chỉ phát sinh lệ phí thi |
| Phiên bản chương trình | Căn cứ xác định yêu cầu học phần, số tín chỉ và điều kiện công nhận | Tín chỉ được công nhận để tốt nghiệp không luôn bằng tín chỉ chịu học phí |
| Phiên bản chính sách phí | Quy định phạm vi, thời điểm, đơn giá, cách làm tròn, hoàn/rút và ưu đãi | Không lấy biểu phí mới nhất để thay thế lịch sử mà chưa có quyết định áp dụng |

Ví dụ, sinh viên chuyển từ lớp HP-A-01 sang HP-A-02 của cùng học phần 3 tín chỉ. Nếu hai lớp có cùng căn cứ tính phí và chính sách cho phép chuyển ngang, nghĩa vụ có thể không đổi. Nếu lớp mới thuộc chương trình đặc thù có đơn giá khác, phải kiểm tra phạm vi áp dụng và quyết định chuyển, không chỉ so sánh mã học phần.

Một học phần được công nhận tương đương có thể làm giảm số tín chỉ sinh viên cần học để tốt nghiệp. Điều đó chưa đủ kết luận học phí của một lần đăng ký đang có sẽ giảm: còn cần quyết định miễn học, trạng thái đăng ký và chính sách tài chính tương ứng.

## 3. Khi nào cần tính lại?

### 3.1. Những thay đổi thường tạo yêu cầu tính lại

| Sự kiện đã có hiệu lực | Phạm vi cần xem xét | Điểm quyết định |
|---|---|---|
| Thêm một lần đăng ký hợp lệ | Dòng phí mới và tổng phí của kỳ | Có đạt ngưỡng giảm giá, vượt mức trần hoặc phát sinh phụ phí không? |
| Hủy/rút một lần đăng ký | Học phí, phí kèm theo và ưu đãi liên quan | Hủy trước hạn, rút sau hạn hay được miễn theo quyết định riêng? |
| Đổi học phần A sang B | Cả nghĩa vụ của A, B và các khoản phụ thuộc | Có phải một giao dịch đổi được phê duyệt hay hai yêu cầu độc lập? |
| Đổi lớp của cùng học phần | Các thuộc tính tính phí thay đổi | Đơn giá, cơ sở thu, hình thức học hoặc phí thực hành có đổi không? |
| Điều chỉnh tín chỉ được tính phí của một đăng ký | Dòng học phí và tổng phí chịu ngưỡng | Có quyết định áp dụng cho đăng ký này và hiệu lực từ lúc nào? |
| Mở lại/hủy quyết định rút | Khoản đã giảm, khoản phải khôi phục và ưu đãi | Trạng thái mới có hiệu lực thực sự hay còn chờ duyệt? |
| Sửa sai dữ liệu hoặc áp dụng chính sách hồi tố được phê duyệt | Những đăng ký nằm trong phạm vi quyết định | Phải tái lập được căn cứ cũ và mới, không dùng sửa danh mục để thay quyết định |

Một yêu cầu đang chờ duyệt, vị trí trong danh sách chờ hoặc thao tác xem trước biểu phí chưa tạo nghĩa vụ học phí, trừ khi cơ sở có chính sách đặt chỗ riêng. Phí đặt chỗ, nếu có, phải được xác định là khoản thu riêng với điều kiện chuyển đổi/hoàn riêng.

### 3.2. Những thay đổi thường không đủ để tự động tính lại

- Sửa tên hiển thị học phần nhưng không đổi thuộc tính chịu phí.
- Thay phòng học hoặc giảng viên khi chính sách không dùng các thuộc tính đó để định giá.
- Phát sinh lần thi mới trong cùng lần đăng ký, nếu chỉ liên quan lệ phí thi.
- Sửa bản danh mục học phần áp dụng cho khóa sau, không áp dụng cho đăng ký hiện tại.
- Thay đổi dự kiến chưa có hiệu lực hoặc quyết định đổi học phần chưa được duyệt.

Cần ghi nhận lý do “không phát sinh điều chỉnh” thay vì tạo dòng tăng và giảm giả chỉ để thể hiện đã xử lý.

## 4. Chốt căn cứ theo cơ sở và phiên bản chính sách

Trước khi tính tiền, cần trả lời được **cơ sở nào chịu trách nhiệm áp dụng chính sách cho đăng ký này**. Cơ sở quản lý sinh viên, cơ sở tổ chức lớp và đơn vị thu có thể không trùng nhau. Không mặc định lớp học ở đâu thì dùng biểu phí của nơi đó.

Một căn cứ tính lại nên bao gồm:

1. Sinh viên, khóa tuyển sinh, chương trình, đối tượng thu và kỳ học.
2. Cơ sở/đơn vị có thẩm quyền áp dụng chính sách; cơ sở tổ chức lớp nếu liên quan.
3. Mã phiên bản chính sách, thời gian hiệu lực và phạm vi đối tượng.
4. Quy tắc chọn ngày: ngày đăng ký có hiệu lực, ngày yêu cầu rút, ngày được duyệt hoặc ngày khác được chính sách quy định.
5. Phiên bản học phần/chương trình; số tín chỉ được dùng tại lần đăng ký đó.
6. Loại lần đăng ký: học lần đầu, học lại, học cải thiện hoặc loại khác theo cơ sở.
7. Căn cứ miễn giảm, hạn mức, phí không hoàn và quyết định ngoại lệ nếu có.
8. Quy tắc khóa số liệu, làm tròn và xử lý điều chỉnh sau khi đã phát hành chứng từ.

Ví dụ, chính sách của cơ sở CS-A dùng ngày nộp yêu cầu rút hợp lệ để xét mức hoàn. Sinh viên nộp đúng hạn nhưng phòng đào tạo duyệt sau hạn thì không được tự dùng ngày duyệt để làm giảm quyền hoàn của sinh viên. Ngược lại, nếu chính sách quy định ngày duyệt là mốc hiệu lực, phải áp dụng đúng mốc đó.

**Ngày sự kiện có hiệu lực, ngày được ghi nhận vào hệ thống và ngày ghi nhận tài chính là ba mốc khác nhau.** Lưu cả ba khi chúng khác nhau. Sự kiện đến muộn không được tự biến thành một sự kiện xảy ra muộn.

Nếu hai chính sách cùng khớp mà chưa có quy tắc ưu tiên, kết quả phải chuyển sang chờ xác định chính sách. Không tự chọn mức thấp hơn, cao hơn hoặc phiên bản mới hơn. Nếu chuyển cơ sở, còn cần xác định khoản do cơ sở cũ xử lý, khoản do cơ sở mới thu và cách chuyển số dư đã được phép; không tự bù trừ giữa các đơn vị thu độc lập.

## 5. Từ trạng thái học vụ đến nghĩa vụ tài chính

### 5.1. Ba đại lượng tín chỉ không thay thế cho nhau

- **Tín chỉ đang học:** dùng để mô tả khối lượng đăng ký còn hiệu lực học vụ.
- **Tín chỉ tích lũy:** dùng cho tiến độ hoàn thành chương trình, sau công nhận kết quả.
- **Tín chỉ làm căn cứ học phí:** đại lượng dùng theo chính sách để tính khoản thu.

Khi rút một học phần 3 tín chỉ sau hạn hoàn toàn phần, số tín chỉ đang học có thể giảm 3 nhưng học phí vẫn được giữ lại một phần. Không nên sửa đăng ký thành “1,5 tín chỉ học vụ” chỉ vì cơ sở giữ 50% học phí. Lưu nguyên 3 tín chỉ của đăng ký và tách tỷ lệ giữ lại vào phép tính phí.

Tương tự, học lại học phần 3 tín chỉ là một lần đăng ký khác. Kết quả tích lũy có thể chỉ công nhận một lần theo chương trình, trong khi hai lần đăng ký có các nghĩa vụ học phí riêng.

### 5.2. Mô hình tiền đích và tiền điều chỉnh

Với mô hình thu theo tín chỉ đơn giản:

- Học phí gốc của một dòng = tín chỉ tính phí × đơn giá áp dụng.
- Học phí phải chịu của dòng = học phí gốc × tỷ lệ phải chịu sau thay đổi.
- Nghĩa vụ đích = tổng học phí phải chịu + các phí thuộc phạm vi − các khoản miễn/giảm đủ điều kiện.
- Khoản điều chỉnh = nghĩa vụ đích − nghĩa vụ đã ghi nhận hợp lệ trong cùng phạm vi.

“Nghĩa vụ đã ghi nhận” phải bao gồm cả lần tính ban đầu và những điều chỉnh đã ghi nhận trước đó. Không lấy tiền đích trừ số tiền sinh viên đã nộp để tạo khoản điều chỉnh.

Sau khi ghi nhận điều chỉnh:

- Số còn phải nộp = max(nghĩa vụ hiện tại − số đã thanh toán được phân bổ còn hiệu lực, 0).
- Số dư có = max(số đã thanh toán được phân bổ còn hiệu lực − nghĩa vụ hiện tại, 0).

Công thức này giả định không có khoản khác, khoản thanh toán bị thu hồi hoặc số tiền đang chờ xác nhận. Trường hợp thực tế có các khoản đó cần thể hiện riêng, không gộp vào “đã nộp”.

**Điều chỉnh giảm không đồng nghĩa với hoàn tiền.** Nếu sinh viên còn nợ, điều chỉnh giảm có thể chỉ làm giảm nợ. Nếu xuất hiện số dư có, việc hoàn, chuyển kỳ hoặc cấn trừ cần theo quy trình và thẩm quyền của cơ sở.

### 5.3. Không phải cơ sở nào cũng thu tuyến tính theo tín chỉ

| Mô hình phí | Cách tiếp cận khi thay đổi |
|---|---|
| Theo tín chỉ | Tính lại lượng chịu phí, đơn giá và các điều kiện phụ thuộc tổng kỳ |
| Gói học phí theo kỳ | Kiểm tra thay đổi còn nằm trong gói hay vượt điều kiện gói; không chia đều gói rồi hoàn theo từng tín chỉ nếu chưa có quy tắc |
| Có mức tối thiểu/tối đa | Tính lại phạm vi áp dụng mức sàn/trần; giảm một dòng chưa chắc làm tổng thu giảm |
| Đơn giá theo bậc | Xác định bậc áp dụng cho toàn bộ khối lượng hay chỉ phần vượt bậc theo chính sách |
| Học phần có thành phần thực hành/đặc thù | Tách học phí cơ bản với thành phần có đơn giá hoặc điều kiện hoàn riêng |

## 6. Tính lại đúng phạm vi ảnh hưởng

Một dòng đăng ký thay đổi có thể ảnh hưởng nhiều hơn chính dòng đó. Phạm vi tính lại là **tập nhỏ nhất bao phủ đầy đủ các khoản phụ thuộc**, không phải luôn chỉ một học phần và cũng không phải toàn bộ lịch sử học tập.

Cần xem xét:

- Tổng tín chỉ làm điều kiện nhận ưu đãi theo kỳ.
- Mức sàn, trần hoặc gói phí chung cho nhóm đăng ký.
- Phí thực hành, vật tư, dịch vụ đã phát sinh theo điều kiện riêng.
- Miễn giảm áp dụng theo học phần, toàn kỳ hoặc hạn mức còn lại.
- Khoản thu đã được phân bổ cho nhiều học phần.
- Chuyển cơ sở hoặc kỳ học làm thay đổi đơn vị chịu trách nhiệm khoản thu.

Ví dụ, sinh viên tăng từ 8 lên 10 tín chỉ và đủ điều kiện giảm 5% học phí kỳ. Không chỉ tạo học phí cho 2 tín chỉ mới; còn phải tính quyền giảm cho phần học phí thuộc phạm vi ưu đãi. Khi rút học phần làm mất ngưỡng, cần tính lại ưu đãi theo chính sách, không mặc định giữ ưu đãi ban đầu.

Thứ tự tính phải được chính sách xác định rõ, chẳng hạn:

1. Chốt trạng thái học vụ sau sự kiện.
2. Chốt lượng tính phí và đơn giá cho từng đăng ký.
3. Xác định tỷ lệ phải chịu hoặc khoản miễn do hủy/rút.
4. Xác định ưu đãi đủ điều kiện trên cơ sở tính được quy định.
5. Áp dụng hạn mức và làm tròn tại bước quy định.
6. Đối chiếu với nghĩa vụ đã ghi nhận để tạo chênh lệch.

Không đổi thứ tự “giảm giá trước hay sau tỷ lệ rút” để làm kết quả đẹp hơn. Nếu chính sách chưa xác định, cần làm rõ trước khi chốt thu.

## 7. Quy trình nghiệp vụ đề xuất

### Bước 1: Tiếp nhận thay đổi đã đủ điều kiện

Định danh sự kiện, người yêu cầu, căn cứ phê duyệt và các lần đăng ký liên quan. Kiểm tra sự kiện là thêm, rút, đổi lớp, đổi học phần hay sửa sai; không dựa riêng vào mô tả tự do.

### Bước 2: Xác minh trạng thái và mốc hiệu lực

Kiểm tra trạng thái trước/sau, kỳ có cho phép thay đổi không và sự kiện có cần ngoại lệ không. Sự chấp thuận về học vụ và sự chấp thuận miễn/giảm tài chính có thể là hai quyết định khác nhau.

### Bước 3: Chụp căn cứ và xác định phạm vi tính lại

Giữ số tín chỉ, đơn giá, cơ sở, phiên bản chính sách, miễn giảm và các khoản đã ghi nhận. Liệt kê các dòng khác bị tác động bởi ngưỡng hoặc gói phí.

### Bước 4: Tính kết quả dự kiến và giải thích chênh lệch

Tách phần tăng do thêm học phần, phần giảm do rút, phần thay đổi ưu đãi và phí không hoàn. Nếu sinh viên cần xác nhận số tiền trước khi đổi, cung cấp bản dự kiến có thời hạn và điều kiện, không coi bản dự kiến là nghĩa vụ đã ghi nhận.

### Bước 5: Xử lý đổi học phần như một thay đổi nhất quán

Nếu A sang B là một giao dịch đổi, cần bảo đảm chỗ học ở B và điều kiện phê duyệt trước khi chốt bỏ A. Không tính học phí theo trạng thái trung gian “vừa A vừa B” hoặc “không có cả hai” rồi gửi thông báo thu sai.

Nếu B không được chấp thuận, giao dịch đổi không hoàn tất. Không giữ khoản tăng của B hoặc tự rút A, trừ khi sinh viên đã yêu cầu rút A độc lập và được xử lý theo yêu cầu đó.

### Bước 6: Ghi nhận điều chỉnh và cập nhật số dư

Kết quả hợp lệ tạo dòng điều chỉnh có liên kết với sự kiện, dòng gốc và kết quả tính. Giữ lịch sử đã chốt; không xóa hoặc sửa âm thầm khoản đã phát hành. Chứng từ điều chỉnh hoặc cách ghi nhận sau khóa sổ phải theo quy trình của cơ sở và yêu cầu áp dụng tại thời điểm xử lý.

### Bước 7: Đối chiếu và thông báo

Đối chiếu trạng thái học vụ, nghĩa vụ học phí và số thanh toán. Thông báo cho sinh viên căn cứ, tổng trước/sau, khoản tăng/giảm, số còn phải nộp hoặc số dư có. Không tuyên bố “đã hoàn tiền” khi mới ghi nhận giảm phí.

### Sơ đồ kiểm soát từ học vụ đến tài chính

```mermaid
flowchart TD
    A["Tiếp nhận sự kiện và lần đăng ký"] --> B{"Học vụ đã được duyệt?"}
    B -->|Chưa| C["Giữ yêu cầu hoặc danh sách chờ, chưa chốt học phí"]
    B -->|Rồi| D["Chốt cơ sở, khóa, chương trình và chính sách"]
    D --> E{"Căn cứ đầy đủ và duy nhất?"}
    E -->|Không| F["Chuyển đơn vị có thẩm quyền xác định"]
    E -->|Có| G["Tái lập tập đăng ký và khoản phí phụ thuộc"]
    G --> H["Tính nghĩa vụ đích và phân rã chênh lệch"]
    H --> I{"Sự kiện chưa ghi nhận và trạng thái nền còn đúng?"}
    I -->|Nền đã đổi| G
    I -->|Đã xử lý| J["Trả kết quả cũ, không ghi trùng"]
    I -->|Hợp lệ| K["Ghi điều chỉnh có liên kết lịch sử"]
    K --> L["Đối chiếu khoản nộp, thông báo nợ hoặc số dư có"]
```

Nhánh chờ học vụ không phải quyết định miễn phí. Khi yêu cầu đủ điều kiện được duyệt sau đó, hồ sơ đi lại từ bước chốt căn cứ; không sử dụng một bản dự tính đã hết hiệu lực.

## 8. Ví dụ hoàn chỉnh: thêm, đổi và rút học phần

### 8.1. Dữ kiện và chính sách giả định

Cơ sở CS-A áp dụng chính sách **HP-CS-A-2027.1** cho sinh viên S01, khóa tuyển sinh K2027, chương trình CT01 phiên bản **CT01-K2027.1**, kỳ K1. Các sự kiện trong ví dụ đều thuộc phạm vi chính sách này; đơn vị tiền là đồng.

- Đơn giá của các học phần được nêu: 520.000 đồng/tín chỉ, không thay đổi giữa các sự kiện.
- Đăng ký còn hiệu lực học vụ chịu 100% học phí.
- Thêm/đổi hoàn tất trong đợt điều chỉnh được tính theo tập đăng ký sau khi hoàn tất; học phần thay ra được bỏ toàn bộ nghĩa vụ học phí trong đợt này.
- Giảm 5% học phí của các đăng ký còn hiệu lực khi tổng tín chỉ đang học trong kỳ từ 9 trở lên; không áp dụng cho phí thực hành hoặc phần học phí giữ lại của đăng ký đã rút.
- Khi rút trong giai đoạn rút muộn của ví dụ: giữ 50% học phí gốc của học phần rút; học phần đó không còn được tính vào ngưỡng 9 tín chỉ.
- Học phần C có phí thực hành 240.000 đồng, tính một lần theo đăng ký C. Đến sự kiện rút muộn, phí này đã thuộc diện không hoàn.
- Không có gói phí, mức sàn/trần, thuế tính thêm hay ưu đãi khác. Các kết quả đều là số nguyên đồng; chưa phát sinh tình huống cần làm tròn.

Đây là quy tắc riêng của ví dụ. Một cơ sở cho phép giữ ưu đãi sau rút hoặc hoàn phí thực hành sẽ có kết quả khác.

Các ký hiệu A, B, C, D, E dưới đây chỉ học phần; mỗi học phần đang học có một lần đăng ký xác định và một lớp học phần trong K1. Trong chuỗi thành công, phòng đào tạo đã kiểm tra điều kiện tiên quyết theo CT01-K2027.1, không trùng lịch và xác nhận chỗ học cho D, E. Danh sách chờ chưa được coi là lần đăng ký có hiệu lực. Đây là đầu vào kiểm soát học vụ, không phải điều kiện có thể thay bằng việc nộp đủ học phí.

### 8.2. Trạng thái ban đầu

Sinh viên có ba lần đăng ký còn hiệu lực: A = 3 tín chỉ, B = 2 tín chỉ, C = 3 tín chỉ.

| Khoản | Cách tính | Số tiền |
|---|---|---:|
| Học phí gốc | 8 × 520.000 | 4.160.000 |
| Giảm theo ngưỡng | 8 tín chỉ, chưa đạt ngưỡng | 0 |
| Phí thực hành C | Theo đăng ký C | 240.000 |
| Tổng nghĩa vụ ban đầu | 4.160.000 + 240.000 | 4.400.000 |

Sinh viên đã nộp và được phân bổ 3.000.000 đồng. Số còn phải nộp ban đầu là 1.400.000 đồng.

### 8.3. Sự kiện E1: thêm D, 2 tín chỉ

Tổng tín chỉ đang học tăng lên 10. Học phí gốc là 5.200.000 đồng, giảm theo ngưỡng 260.000 đồng. Nghĩa vụ đích:

**5.200.000 − 260.000 + 240.000 = 5.180.000 đồng.**

Khoản điều chỉnh E1 = 5.180.000 − 4.400.000 = **tăng 780.000 đồng**.

Giải thích: học phí gốc tăng 1.040.000 đồng nhưng đồng thời phát sinh quyền giảm 260.000 đồng. Sau E1, còn phải nộp 2.180.000 đồng.

### 8.4. Sự kiện E2: đổi B, 2 tín chỉ sang E, 3 tín chỉ

Giao dịch đổi được phê duyệt trong đợt điều chỉnh. Tập đăng ký sau đổi là A, C, D, E với tổng 11 tín chỉ. B không còn nghĩa vụ học phí trong ví dụ này.

- Học phí gốc: 11 × 520.000 = 5.720.000 đồng.
- Giảm theo ngưỡng: 5.720.000 × 5% = 286.000 đồng.
- Nghĩa vụ đích: 5.720.000 − 286.000 + 240.000 = **5.674.000 đồng**.
- Khoản điều chỉnh E2: 5.674.000 − 5.180.000 = **tăng 494.000 đồng**.
- Số còn phải nộp: 5.674.000 − 3.000.000 = **2.674.000 đồng**.

Không tính thêm 3 tín chỉ E mà quên bỏ 2 tín chỉ B. Cũng không dùng lại nghĩa vụ ban đầu 4.400.000 đồng làm mốc điều chỉnh, vì E1 đã được ghi nhận.

### 8.5. Sự kiện E3: rút C trong giai đoạn rút muộn

C còn lịch sử là một lần đăng ký 3 tín chỉ nhưng không còn thuộc tập đang học. Tập đang học A, D, E có 8 tín chỉ nên không còn đủ ngưỡng ưu đãi.

| Khoản sau E3 | Cách tính | Số tiền |
|---|---|---:|
| Học phí A, D, E còn hiệu lực | 8 × 520.000 | 4.160.000 |
| Học phí giữ lại của C | 3 × 520.000 × 50% | 780.000 |
| Giảm theo ngưỡng | 8 tín chỉ đang học | 0 |
| Phí thực hành C không hoàn | Giữ nguyên | 240.000 |
| Nghĩa vụ đích | 4.160.000 + 780.000 + 240.000 | 5.180.000 |

Khoản điều chỉnh E3 = 5.180.000 − 5.674.000 = **giảm 494.000 đồng**.

Có thể giải thích chênh lệch thành hai phần: giảm 780.000 đồng học phí gốc phải chịu của C và thu hồi 286.000 đồng ưu đãi trước đó. Phí thực hành không đổi.

Nếu chỉ hoàn 50% học phí C mà bỏ qua điều kiện ưu đãi, kết quả giảm 780.000 đồng là sai với chính sách giả định. Nếu tính C còn “1,5 tín chỉ đang học” để xét ngưỡng cũng sai: tỷ lệ giữ tiền không phải số tín chỉ học vụ.

### 8.6. Bảng đối chiếu toàn chuỗi

| Mốc | Tín chỉ đang học | Tổng nghĩa vụ | Điều chỉnh tại mốc | Đã nộp còn hiệu lực | Còn phải nộp |
|---|---:|---:|---:|---:|---:|
| Ban đầu | 8 | 4.400.000 | Chưa có điều chỉnh | 3.000.000 | 1.400.000 |
| E1 | 10 | 5.180.000 | +780.000 | 3.000.000 | 2.180.000 |
| E2 | 11 | 5.674.000 | +494.000 | 3.000.000 | 2.674.000 |
| E3 | 8 | 5.180.000 | −494.000 | 3.000.000 | 2.180.000 |

Kiểm tra bảo toàn: 4.400.000 + 780.000 + 494.000 − 494.000 = 5.180.000 đồng.

Sau E3, sinh viên vẫn còn nợ 2.180.000 đồng nên không có khoản hoàn tiền nào chỉ từ việc điều chỉnh giảm. Trong một biến thể độc lập, nếu số đã nộp còn hiệu lực là 5.500.000 đồng thì số dư có là 320.000 đồng; số đó vẫn cần được xử lý hoàn hoặc chuyển theo chính sách.

### 8.7. Sản phẩm bàn giao và các quyết định thiết kế

Bảng đối chiếu tại mục 8.6 cùng thông báo E3 tại mục 11 là đầu ra hoàn chỉnh của chuỗi. Hồ sơ bàn giao còn phải liên kết từng E1/E2/E3 với quyết định học vụ, tập lần đăng ký trước/sau, HP-CS-A-2027.1 và bản tính đã ghi nhận. Dùng các tiêu chí sau để nghiệm thu:

| Mã | Given — Điều kiện ban đầu | When — Sự kiện | Then — Kết quả cần ghi nhận |
|---|---|---|---|
| AC1 | Nghĩa vụ ban đầu 4.400.000; đã nộp 3.000.000 | E1 thêm D được duyệt | Điều chỉnh +780.000; nghĩa vụ 5.180.000; còn nợ 2.180.000 |
| AC2 | E1 đã ghi nhận; có chỗ E và đủ điều kiện CT01-K2027.1 | E2 đổi B sang E hoàn tất | B ngừng chịu phí; điều chỉnh +494.000; tổng 5.674.000, không thu đồng thời B và E |
| AC3 | E2 đã ghi nhận; C đủ điều kiện rút muộn | E3 được duyệt | Giảm ròng 494.000, gồm giảm học phí C 780.000 và thu hồi ưu đãi 286.000; phí thực hành giữ 240.000 |
| AC4 | E3 đã ghi nhận đầy đủ | Nhận lại cùng mã và phiên bản E3 | Trả kết quả E3 cũ; không tạo thêm dòng giảm hoặc lệnh hoàn tiền |
| AC5 | Biến thể độc lập: đang ở sau E1; suất cuối của E đã thuộc về người khác | Yêu cầu đổi B sang E chỉ vào danh sách chờ | B vẫn hiệu lực; nghĩa vụ giữ 5.180.000; không ghi +494.000 của E2 |

Bốn lựa chọn thiết kế cần giải thích được:

1. **Tính lại toàn phạm vi phụ thuộc của kỳ:** E1 và E3 đổi quyền giảm trên nhiều dòng, nên chỉ tính riêng D hoặc C sẽ bỏ sót chênh lệch ưu đãi.
2. **Gắn tiền với lần đăng ký và bản chính sách:** B bị thay ra không bị xóa khỏi lịch sử; C đã rút vẫn lưu tín chỉ gốc và phần học phí giữ lại. Phiên bản chương trình khóa sau không tự thay dữ liệu của S01.
3. **Tách nghĩa vụ, điều chỉnh và khoản nộp:** Khoản nộp 3.000.000 giữ nguyên qua chuỗi; E3 giảm nghĩa vụ nhưng không tạo hoàn tiền. Dòng điều chỉnh dựa trên tổng đã ghi nhận, không dựa trên số nợ.
4. **Chốt đổi học phần theo kết quả cuối cùng:** Nhánh AC5 là ngoại lệ tranh suất cuối; không rút B hoặc thu E trong trạng thái trung gian. Nếu kiểm tra lại thấy trùng lịch hoặc thiếu tiên quyết, cũng không hoàn tất đổi và không chốt khoản tăng.

## 9. Điều chỉnh tín chỉ của học phần: không sửa ngược lịch sử

Giả sử danh mục cập nhật học phần A từ 3 lên 4 tín chỉ cho phiên bản chương trình mới. Cần phân biệt ba trường hợp:

1. **Chỉ áp dụng cho các đăng ký tương lai:** đăng ký A hiện tại vẫn theo 3 tín chỉ đã chốt. Không có căn cứ tính tăng chỉ vì danh mục hiện hành đã đổi.
2. **Sửa sai số tín chỉ của đăng ký hiện tại:** cần quyết định xác nhận dữ liệu đúng, phạm vi áp dụng và chính sách tính lại. Ghi nhận bản sửa cùng căn cứ, không xóa dấu vết số cũ.
3. **Thay thế học phần theo chương trình chuyển tiếp:** xác định học phần thay thế, công nhận kết quả và lần đăng ký phải học thực tế. Số tín chỉ được công nhận không tự tạo khoản phải thu.

Nếu trường hợp 2 được phê duyệt và việc sửa tăng tổng đang học từ 8 lên 9, tác động không chỉ là một tín chỉ tăng thêm: có thể đồng thời mở quyền ưu đãi toàn kỳ. Phải xác định lại toàn bộ phạm vi phụ thuộc.

Đối với thay đổi sau khi khóa kỳ hoặc sinh viên đã tốt nghiệp, tách việc chỉnh hồ sơ học vụ khỏi thẩm quyền mở lại nghĩa vụ tài chính. Không tự mở lại công nợ lịch sử chỉ vì một bản chương trình mới được xuất bản.

## 10. Tính nhất quán khi sự kiện lặp, đến muộn hoặc đồng thời

### 10.1. Một sự kiện không tạo hai lần điều chỉnh

Mỗi sự kiện được duyệt cần có định danh ổn định và phiên bản xử lý. Nếu nhận lại E2 đã ghi nhận, kết quả phải tham chiếu lần xử lý cũ, không tạo thêm khoản tăng 494.000 đồng. Tính lại kiểm chứng có thể cho cùng nghĩa vụ đích nhưng không được ghi thêm nghĩa vụ.

Một quyết định thay thế E2 phải được phân biệt với bản gửi lại của E2. Nó có lý do, phạm vi và liên kết với quyết định bị thay thế.

### 10.2. Sự kiện đến muộn phải được đặt vào đúng bối cảnh

Nếu E1 được ghi nhận muộn sau E3, không cộng chênh lệch E1 vào số dư hiện tại một cách máy móc. Cần tái lập trạng thái và căn cứ có hiệu lực của chuỗi liên quan, so với toàn bộ nghĩa vụ đã ghi nhận trong phạm vi đó, rồi xác định phần chênh lệch chưa xử lý.

Khi kỳ tài chính đã khóa, cách ghi nhận khoản điều chỉnh ở kỳ hiện tại cần được phê duyệt theo quy trình; ngày học vụ có hiệu lực vẫn phải được giữ đúng.

### 10.3. Thay đổi đồng thời phải dùng cùng trạng thái nền hợp lệ

Hai yêu cầu cùng thêm/rút học phần có thể cùng làm thay đổi ngưỡng ưu đãi. Không chốt hai kết quả tính độc lập trên cùng số liệu cũ rồi cộng chúng lại. Trước khi ghi nhận, kiểm tra tập đăng ký và phiên bản kết quả nền còn hiện hành; nếu đã thay đổi thì tính lại.

Nếu đang có thanh toán trong lúc tính lại, phân biệt xác định nghĩa vụ với phân bổ khoản nộp. Không được đánh mất khoản thanh toán hoặc dùng một khoản nộp hai lần để làm giảm nợ.

## 11. Hồ sơ giải thích kết quả cho từng lần tính lại

Một hồ sơ đủ dùng cần trả lời được “tại sao tăng/giảm từng này?” mà không phải tra lại biểu phí đang thay đổi.

| Nhóm dữ liệu | Nội dung cần giữ |
|---|---|
| Sự kiện | Mã sự kiện, loại thay đổi, trạng thái duyệt, lý do, quyết định liên quan |
| Đối tượng | Sinh viên, kỳ, chương trình, cơ sở áp dụng, các lần đăng ký trước/sau |
| Căn cứ phí | Phiên bản chính sách, đơn giá, tín chỉ tính phí, tỷ lệ giữ/hoàn, căn cứ ưu đãi |
| Thời gian | Mốc quyết định điều kiện, ngày hiệu lực, ngày ghi nhận và mốc xử lý tài chính |
| Kết quả | Nghĩa vụ trước/sau, phân rã chênh lệch, phạm vi các dòng bị ảnh hưởng |
| Ghi nhận | Dòng điều chỉnh, liên kết dòng gốc, người phê duyệt nếu cần, trạng thái ghi nhận |
| Thanh toán | Số nộp được phân bổ còn hiệu lực, số còn phải nộp hoặc số dư có sau xử lý |

Mẫu thông báo ngắn cho E3:

> Yêu cầu rút C đã có hiệu lực. Theo chính sách HP-CS-A-2027.1 của CS-A, học phí C giảm 780.000 đồng; ưu đãi theo ngưỡng bị thu hồi 286.000 đồng; phí thực hành 240.000 đồng không đổi. Tổng điều chỉnh giảm là 494.000 đồng. Nghĩa vụ kỳ còn 5.180.000 đồng; đã nộp 3.000.000 đồng; còn phải nộp 2.180.000 đồng.

Thông báo không nên chỉ có “đã tính lại thành công” hoặc ghi “hoàn 494.000 đồng” khi sinh viên vẫn còn nợ.

## 12. Tình huống cần chặn hoặc chuyển xử lý

- Không xác định được cơ sở có thẩm quyền hoặc có hai phiên bản chính sách cùng khớp mà thiếu quy tắc ưu tiên.
- Số tín chỉ trong đăng ký mâu thuẫn với quyết định áp dụng, chưa rõ đâu là dữ liệu đúng.
- Giao dịch đổi chưa xác nhận được lớp/học phần đích.
- Đang có điều chỉnh khác chưa hoàn tất cho cùng phạm vi nghĩa vụ.
- Không tái lập được khoản phí đã ghi nhận, có nguy cơ trừ hoặc thu cùng khoản hai lần.
- Kỳ/chứng từ đã khóa và chưa có quyền điều chỉnh phù hợp.
- Quy định hoàn phí, duy trì ưu đãi hoặc phí thực hành chưa được xác định cho trường hợp đang xử lý.

Chặn ở đây là **chưa chốt kết quả tài chính**, không tự ý xóa yêu cầu học vụ. Cần giữ trạng thái yêu cầu, căn cứ còn thiếu và đơn vị có trách nhiệm giải quyết. Không đưa ra số tiền thu chính thức từ một phép tính còn thiếu căn cứ.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Lấy nghĩa vụ đích trừ tiền đã nộp để ghi điều chỉnh | Nhầm công nợ với nghĩa vụ; thu trùng phần đã ghi nhận | Sai: sau E1 điều chỉnh 5.180.000 − 3.000.000. Đúng: 5.180.000 − 4.400.000 = +780.000; sau đó mới đối chiếu khoản nộp |
| Rút C rồi giảm thẳng 780.000 | Chỉ tính dòng rút, bỏ qua ngưỡng ưu đãi; tổng kỳ thấp hơn chính sách 286.000 | Tính lại 8 tín chỉ đang học, thu hồi ưu đãi 286.000 và ghi giảm ròng 494.000 |
| Đổi số tín chỉ danh mục mới rồi tính tăng mọi đăng ký cũ | Không giữ phiên bản áp dụng theo khóa; mở nợ lịch sử không có căn cứ | Gắn CT01-K2027.1 và 3 tín chỉ đã chốt của A; chỉ sửa khi có quyết định áp dụng rõ cho đăng ký hiện tại |
| Thu học phí E ngay khi sinh viên vào danh sách chờ | Nhầm nguyện vọng với đăng ký đã được duyệt; mất B nhưng không có E khi tranh suất cuối | Xác nhận chỗ, tiên quyết và lịch trước khi hoàn tất đổi; AC5 giữ B và nghĩa vụ sau E1 |
| Ghi thêm +494.000 khi nhận lại E2 | Thiếu nhận diện mã/phiên bản sự kiện; một quyết định sinh hai khoản thu | Tra lần ghi nhận E2 trước, trả hồ sơ cũ; quyết định thay thế phải có định danh và liên kết riêng |
| Gửi thông báo “đã hoàn 494.000” ngay sau E3 | Đồng nhất giảm nghĩa vụ với chuyển tiền; sinh viên hiểu nhầm quyền nhận tiền | Thông báo “giảm nghĩa vụ 494.000, còn nợ 2.180.000”; chỉ xác nhận hoàn khi quy trình hoàn thực sự hoàn tất |
| Tự tạo lần đăng ký học lại sau thi lại hoặc phúc khảo | Nhầm lần thi/kết quả điểm với lần đăng ký; học phí bị nhân đôi | Phúc khảo cập nhật kết quả theo quyết định, không tự sinh học phí; học lại chỉ tính trên lần đăng ký mới được duyệt và chính sách tương ứng |

## Bài thực hành

Bốn bài sau là các ca độc lập, không cộng dồn. Tất cả dùng dữ liệu giả định tại CS-A, khóa K2027, phiên bản chương trình CT01-K2027.1; chỉ áp dụng các quy tắc phí được nêu ở từng bài.

### Bài 1 — Thêm học phần không có ưu đãi

Kỳ K2, khóa K2027 theo CT01-K2027.1, chính sách HP-CS-A-K2.1 thu 520.000 đồng/tín chỉ, không có ưu đãi hay phí khác. Sinh viên đang học 6 tín chỉ; nghĩa vụ đã ghi nhận 3.120.000 đồng, đã nộp 2.000.000 đồng. Thêm 2 tín chỉ được duyệt và chưa ghi điều chỉnh. Hãy lập một dòng gồm nghĩa vụ đích, khoản điều chỉnh và số còn phải nộp; ghi rõ công thức.

### Bài 2 — Rút học phần và mất ngưỡng giảm

Kỳ K3 theo chính sách HP-CS-A-K3.1: 500.000 đồng/tín chỉ; giảm 10% học phí của đăng ký còn hiệu lực nếu đang học từ 9 tín chỉ; rút muộn giữ 50% học phí gốc, không áp dụng ưu đãi cho phần giữ lại. Không có phí khác. Trước rút có 10 tín chỉ, đã ghi nghĩa vụ 4.500.000 đồng và đã nộp 5.000.000 đồng. Một đăng ký 3 tín chỉ được duyệt rút muộn. Hãy tính nghĩa vụ đích, điều chỉnh, số dư có và viết một câu thông báo không nhầm với hoàn tiền.

### Bài 3 — Đổi học phần thất bại do suất cuối

Kỳ K4, chính sách HP-CS-A-K4.1 thu 520.000 đồng/tín chỉ, không ưu đãi/phí khác. Sinh viên đang học 8 tín chỉ, trong đó X là 2 tín chỉ; nghĩa vụ đã ghi nhận 4.160.000 đồng, chưa nộp tiền. Yêu cầu đổi X sang Y 3 tín chỉ đã qua kiểm tra tiên quyết và lịch theo CT01-K2027.1, nhưng khi xác nhận, suất cuối Y đã được người khác nhận. CS-A chỉ đưa yêu cầu vào danh sách chờ; không có yêu cầu rút X độc lập, không có phí đặt chỗ. Hãy nêu tập đăng ký phải giữ, nghĩa vụ/điều chỉnh, thông báo cho sinh viên và điều kiện để tính lại khi sau này được nhận Y.

### Bài 4 — Sự kiện lặp và thay đổi đồng thời

Kỳ K5, chính sách HP-CS-A-K5.1 thu 500.000 đồng/tín chỉ, không ưu đãi/phí khác. Tại bản nền V10 có 6 tín chỉ, nghĩa vụ đã ghi nhận 3.000.000 đồng, đã nộp 2.500.000 đồng. R1 thêm 2 tín chỉ đã được ghi nhận: bản V11 có 8 tín chỉ, nghĩa vụ 4.000.000 đồng và điều chỉnh R1 là +1.000.000 đồng. Sau đó hệ thống nhận lại đúng R1, đồng thời nhận yêu cầu R2 rút một lần đăng ký 1 tín chỉ có từ V10 và vẫn hiệu lực ở V11, được giảm toàn bộ học phí của đăng ký này; bản dự tính R2 vẫn dùng V10. Hãy lập phương án xử lý hai yêu cầu, kết quả cuối sau R2 và tối thiểu bốn thông tin phải lưu để giải thích, không dùng lại dự tính lỗi thời.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **Bài 1:** Nghĩa vụ đích = 8 × 520.000 = **4.160.000 đồng**. Điều chỉnh = 4.160.000 − 3.120.000 = **+1.040.000 đồng**; còn phải nộp = 4.160.000 − 2.000.000 = **2.160.000 đồng**. Số đã nộp chỉ dùng tính nợ, không làm căn cứ tạo điều chỉnh.
2. **Bài 2:** Còn 7 tín chỉ đang học, không đủ ngưỡng giảm. Nghĩa vụ = 7 × 500.000 + 3 × 500.000 × 50% = **4.250.000 đồng**. Điều chỉnh = 4.250.000 − 4.500.000 = **−250.000 đồng**, do giảm học phí gốc 750.000 nhưng thu hồi ưu đãi cũ 500.000. Số dư có = 5.000.000 − 4.250.000 = **750.000 đồng**. Thông báo: “Nghĩa vụ giảm 250.000 đồng; số dư có 750.000 đồng chờ xử lý theo chính sách, chưa xác nhận hoàn tiền.”
3. **Bài 3:** Giữ toàn bộ 8 tín chỉ và lần đăng ký X; Y mới là nguyện vọng chờ. Nghĩa vụ vẫn **4.160.000 đồng**, điều chỉnh **0 đồng**, nợ 4.160.000 đồng. Thông báo đổi chưa hoàn tất, X còn hiệu lực, chưa thu Y. Khi nhận được Y, kiểm tra lại chỗ, tiên quyết và trùng lịch theo CT01-K2027.1, chính sách và trạng thái nền; nếu đổi hoàn tất trong cùng điều kiện thì còn 9 tín chỉ, nghĩa vụ 4.680.000 và tăng 520.000 đồng. Không giữ một báo giá cũ khi dữ kiện đã đổi.
4. **Bài 4:** Bản lặp R1 trả lại kết quả cũ, không ghi thêm +1.000.000. Loại dự tính R2 trên V10 và tính lại từ V11: còn 7 tín chỉ, nghĩa vụ **3.500.000 đồng**, điều chỉnh R2 = 3.500.000 − 4.000.000 = **−500.000 đồng**; nợ còn **1.000.000 đồng**. Kiểm chứng 3.000.000 + 1.000.000 − 500.000 = 3.500.000. Lưu mã/phiên bản R1, R2; tập lần đăng ký trước/sau; V11 dùng làm nền; HP-CS-A-K5.1 cùng CT01-K2027.1; ngày hiệu lực và ghi nhận; dòng điều chỉnh và khoản nộp được phân bổ. Các thông tin này chứng minh vì sao không ghi trùng và vì sao phải bỏ dự tính cũ.

</details>

## Câu hỏi tự kiểm tra

Dùng chính sách và số liệu tại mục 8 cho câu 1–5, xem mỗi câu là một tình huống độc lập.

1. Ở trạng thái sau E2, sinh viên chỉ chuyển A sang lớp khác của cùng học phần, vẫn 3 tín chỉ, cùng cơ sở áp dụng, cùng đơn giá và không thêm phí. Có cần ghi khoản tăng/giảm không?
2. Hệ thống nhận lại đúng sự kiện E2 sau khi đã xử lý đủ E1, E2, E3. Có được ghi thêm 494.000 đồng không?
3. Sau E3, danh mục học phần A có phiên bản mới 4 tín chỉ, chỉ áp dụng cho khóa sau. Nghĩa vụ S01 có thay đổi không?
4. Sau E3, số đã nộp được phân bổ còn hiệu lực là 5.500.000 đồng thay vì 3.000.000 đồng. Số dư có là bao nhiêu? Có thể kết luận đã hoàn tiền chưa?
5. Vì sao E3 không được giảm thẳng 780.000 đồng trên nghĩa vụ sau E2?
6. Phúc khảo đổi điểm hoặc công nhận tín chỉ tương đương có tự tạo hay xóa học phí của một lần đăng ký không? Cần kiểm tra căn cứ nào?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Không phát sinh chênh lệch với các giả định đã cho. Có thể giữ kết quả xác minh “không đổi”; không tạo dòng thu mới chỉ vì đổi mã lớp, vì đối tượng đăng ký và căn cứ chịu phí không đổi.
2. Không. Đó là bản lặp của sự kiện đã xử lý, không phải một đăng ký hoặc quyết định mới. Tham chiếu hồ sơ E2 cũ thay vì ghi thêm nghĩa vụ.
3. Không. Phiên bản mới không thuộc phạm vi đăng ký hiện tại của khóa K2027; phải giữ phiên bản CT01-K2027.1 và tín chỉ đã chốt khi chưa có quyết định sửa sai áp dụng.
4. Số dư có là 5.500.000 − 5.180.000 = 320.000 đồng. Chưa thể kết luận hoàn tiền; mới xác định số dư cần xử lý, chưa chứng minh đã chuyển tiền cho sinh viên.
5. Vì rút C làm số tín chỉ đang học giảm còn 8 và mất ưu đãi 286.000 đồng. Phần giảm ròng là 780.000 − 286.000 = 494.000 đồng; chỉ hoàn phần C sẽ bỏ sót ảnh hưởng toàn kỳ.
6. Không tự động. Phúc khảo liên quan kết quả của lần thi; công nhận tín chỉ liên quan yêu cầu chương trình. Phải kiểm tra quyết định học vụ theo khóa, trạng thái lần đăng ký có bị hủy/rút hay không và chính sách phí của cơ sở có cho điều chỉnh trường hợp đó không. Phí phúc khảo/công nhận, nếu có, là khoản riêng, không phải thêm tín chỉ học phí mặc định.

</details>

## Checklist nghiệm thu

- [ ] Xác định được sinh viên, khóa, kỳ, phiên bản chương trình và từng lần đăng ký chịu tác động; không lấy lần thi thay cho lần đăng ký.
- [ ] Chốt được một cơ sở có thẩm quyền và một phiên bản chính sách phù hợp; trường hợp xung đột chính sách được chặn để xử lý.
- [ ] Lưu được mốc hiệu lực học vụ, ngày ghi nhận và ngày xử lý tài chính khi các mốc này khác nhau.
- [ ] Xác minh đổi học phần đã có chỗ, đủ tiên quyết, không trùng lịch theo chương trình khóa; danh sách chờ chưa bị thu như đăng ký chính thức.
- [ ] Phân biệt được tín chỉ đang học, tích lũy và tính phí; phần học phí giữ lại không biến thành tín chỉ học vụ lẻ.
- [ ] Tính đủ ưu đãi theo ngưỡng, phí không hoàn, gói hoặc mức sàn/trần trong phạm vi phụ thuộc được xác định.
- [ ] Đối chiếu nghĩa vụ đích với tổng ban đầu cộng các điều chỉnh hợp lệ, không trừ khoản nộp để tạo điều chỉnh.
- [ ] Kiểm tra mã/phiên bản sự kiện và trạng thái nền trước khi ghi; sự kiện lặp không sinh thêm dòng thu/giảm.
- [ ] Giữ nguyên lịch sử đăng ký và dòng phí cũ; sửa sai, học lại hay công nhận tín chỉ có căn cứ riêng, không sửa ngược theo danh mục mới.
- [ ] Đối chiếu số đã nộp được phân bổ còn hiệu lực; nợ và số dư có không cùng dương trong phạm vi công thức đã chọn.
- [ ] Thông báo phân rã được chênh lệch và phân biệt giảm nghĩa vụ với hoàn tiền; số liệu khớp hồ sơ đã ghi nhận.
- [ ] Với kỳ/chứng từ đã khóa, có thẩm quyền điều chỉnh phù hợp hoặc giữ chờ xử lý thay vì tự mở lại công nợ.

## Điểm chốt

Tính lại học phí là xác lập **nghĩa vụ đích có căn cứ** sau một thay đổi học vụ, rồi ghi nhận đúng phần chênh lệch chưa được xử lý. Muốn đúng, cần giữ riêng học phần, lớp học phần, kỳ, lần đăng ký và lần thi; chọn chính sách theo cơ sở, đối tượng và phiên bản; tính đủ các khoản phụ thuộc; bảo toàn lịch sử và phân biệt giảm phí với hoàn tiền.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để tra cấu trúc quy định và đối chiếu chính sách theo từng cơ sở, không thay thế HP-CS-A-2027.1 hoặc chứng minh các tỷ lệ giả định trong bài. Khi áp dụng thực tế, lưu bản chính sách đúng kỳ/khóa và ngày hiệu lực; không suy rộng quy định của một trường cho trường khác.

1. **Bộ Giáo dục và Đào tạo — Thông tư 08/2021/TT-BGDĐT, Quy chế đào tạo trình độ đại học.** Tra các nội dung đăng ký học tập, đánh giá và công nhận kết quả để phân biệt thay đổi học vụ với quyết định thu phí; kiểm tra văn bản sửa đổi hoặc thay thế áp dụng tại thời điểm dùng. Cổng chính thức: https://moet.gov.vn/
2. **University of Washington, Office of the University Registrar — Tuition Forfeiture.** Tra cách nhà trường công bố tác động của giảm khối lượng đăng ký/rút học đến nghĩa vụ học phí và phân biệt các mốc xử lý; chọn phiên bản kỳ học liên quan, không mượn tỷ lệ cho CS-A. Cổng chính thức: https://registrar.washington.edu/
3. **The University of British Columbia — Vancouver Academic Calendar, Fees: Tuition Fees và Refund of Fees.** Tra cách tổ chức quy định tính phí, rút môn và hoàn phí theo đối tượng/chương trình; dùng để rà yêu cầu lưu căn cứ chính sách và điều kiện hoàn, không coi giảm nghĩa vụ là giao dịch hoàn đã hoàn tất. Cổng chính thức: https://vancouver.calendar.ubc.ca/
