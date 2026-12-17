# Định lượng thời gian, chi phí và cơ hội bị mất của người dùng

> **Trọng tâm bài học:** Chuyển hậu quả của một vấn đề thành số đo thời gian, chi phí và cơ hội trên đúng người dùng, mẫu số và kỳ đo. **Nguyên tắc cốt lõi:** Tách công sức khỏi chờ đợi, tiền thực trả khỏi giá trị quy đổi và bằng chứng khỏi giả định; chỉ cộng lợi ích khi không trùng lặp và có cơ sở tác động.

## Mục tiêu học tập

- Phân biệt thời gian thao tác, thời gian chờ và thời gian hoàn tất để chọn phép đo phù hợp.
- Tính tổng công sức và phần có khả năng giảm theo tần suất, tỷ lệ bị ảnh hưởng và cơ cấu tác vụ.
- Tách chi phí tránh được, giá trị nguồn lực và chi chuyển đổi khi lập một kịch bản lợi ích.
- Ước lượng cơ hội theo chênh lệch xác suất, kiểm tra tính nhân quả và loại bỏ phần giá trị bị tính hai lần.
- Thiết kế hồ sơ định lượng có nguồn bằng chứng, chỉ số bảo vệ và quy tắc quyết định kiểm chứng tiếp.

Một người dùng nói: “Mỗi lần làm báo giá rất mất công.” Nhận xét này chỉ ra một trở ngại, nhưng chưa đủ để quyết định vấn đề có đáng ưu tiên hay không. “Mất công” có thể là ba phút nhập lại dữ liệu, bốn giờ chờ phản hồi, một khoản phí phát sinh hoặc một khách hàng bỏ đi. Những hậu quả đó khác nhau về bản chất, cách đo và mức độ có thể cải thiện.

Trong quản lý sản phẩm, định lượng tác động là chuyển lời phàn nàn thành một mô tả có đơn vị, khoảng thời gian, đối tượng và bằng chứng. Mục tiêu không phải làm con số thiệt hại lớn nhất có thể. Mục tiêu là hiểu người dùng đang mất gì, phần nào thực sự gắn với vấn đề và điều gì cần kiểm chứng trước khi ưu tiên tính năng, lập lộ trình hay cam kết hiệu quả khi ra mắt.

## 1. Bắt đầu từ công việc người dùng cần hoàn thành

Không thể đo mức lãng phí nếu chưa xác định ranh giới của công việc. Trước khi tính toán, hãy trả lời:

- **Ai đang gặp vấn đề?** Người dùng cá nhân, nhân viên vận hành, chủ cửa hàng hay người phê duyệt có thể chịu những tổn thất khác nhau.
- **Họ muốn đạt kết quả gì?** Ví dụ: gửi một báo giá đúng, đủ và kịp hạn, không chỉ “điền xong biểu mẫu”.
- **Một lần thực hiện bắt đầu và kết thúc ở đâu?** Từ lúc nhận yêu cầu hợp lệ đến lúc gửi báo giá, hay đến lúc khách chấp nhận báo giá?
- **Hiện họ xử lý thế nào?** Bao gồm công cụ, bước thủ công, chờ đợi, nhờ người khác và cách khắc phục lỗi.
- **Trong hoàn cảnh nào vấn đề xuất hiện?** Mọi lần thực hiện, chỉ đơn hàng nhiều mặt hàng hay chỉ lúc cao điểm?
- **Đo trên khoảng thời gian nào?** Theo lần, tuần, tháng hoặc mùa vụ; không trộn các kỳ đo mà không chuyển đổi rõ ràng.

Một phát biểu có thể đo được:

> Với người làm dịch vụ độc lập nhận khoảng 48 yêu cầu báo giá hợp lệ mỗi tháng, việc tìm và nhập lại thông tin làm tăng thời gian xử lý chủ động và có thể góp phần khiến báo giá gửi trễ hạn khách yêu cầu.

Phát biểu này chưa khẳng định một công cụ mới sẽ giải quyết được vấn đề. Nó khoanh đối tượng, công việc, tần suất và hai hậu quả cần kiểm tra riêng: thời gian thao tác và sự chậm trễ.

### Ba loại tổn thất không nên gộp ngay

| Loại tác động | Câu hỏi cần trả lời | Đơn vị phù hợp |
|---|---|---|
| Thời gian | Người dùng phải bỏ thêm bao nhiêu công sức hoặc chờ bao lâu? | Phút/lần, giờ/người/tháng, tỷ lệ hoàn thành đúng hạn |
| Chi phí | Vì vấn đề này, ai phải trả thêm tiền hoặc dùng thêm nguồn lực? | Đồng/lần, đồng/người/tháng, giờ công theo vai trò |
| Cơ hội bị mất | Người dùng đã không thể đạt kết quả nào khác do vấn đề? | Lượt đủ điều kiện bị bỏ lỡ, hợp đồng kỳ vọng, lợi nhuận đóng góp kỳ vọng |

Nên giữ ba cột này độc lập ở bước đầu. Việc quy tất cả về tiền chỉ có ích khi cơ sở quy đổi rõ ràng và không tính hai lần cùng một lợi ích.

### Luồng định lượng và cổng kiểm tra bằng chứng

```mermaid
flowchart TD
    A["Xác định người dùng, công việc và kỳ đo"] --> B["Ghi nguồn, mẫu số và ranh giới tác vụ"]
    B --> C["Tách công sức, chờ đợi, chi tiền và cơ hội"]
    C --> D["Tính hiện trạng và phần có thể thay đổi"]
    D --> E{"Đủ bằng chứng về tác động và không trùng lợi ích?"}
    E -->|Chưa| F["Giữ nhãn giả định và chọn phép kiểm chứng"]
    F --> B
    E -->|Đủ trong phạm vi đã đo| G["Báo cáo riêng các loại lợi ích cùng giới hạn"]
    G --> H["Theo dõi chỉ số kết quả và chỉ số bảo vệ"]
    H --> I{"Chất lượng có xấu đi?"}
    I -->|Có| F
    I -->|Không| J["Cân nhắc ưu tiên trong phân khúc phù hợp"]
```

Cổng bằng chứng không buộc nhóm chờ đến khi biết chắc mọi điều mới được thử nghiệm. Nó ngăn nhóm biến một kịch bản chưa kiểm chứng thành kết quả đã đạt hoặc lời hứa cho toàn bộ người dùng.

## 2. Đo thời gian: phân biệt công sức, chờ đợi và thời gian hoàn tất

### 2.1. Ba đồng hồ khác nhau

**Thời gian thao tác chủ động** là thời gian người dùng thực sự làm việc: tìm dữ liệu, nhập thông tin, đối chiếu, sửa lỗi, chuyển công cụ. Đây thường là nguồn đo công sức rõ nhất.

**Thời gian chờ** là khoảng công việc chưa thể tiến triển vì phụ thuộc dữ liệu, người phê duyệt, xử lý hệ thống hoặc phản hồi bên ngoài. Trong lúc chờ, người dùng có thể làm việc khác; không được mặc định toàn bộ thời gian chờ là giờ công bị mất.

**Thời gian hoàn tất đầu-cuối** là khoảng từ mốc bắt đầu đến mốc kết thúc đã định nghĩa. Nó ảnh hưởng tới việc kịp hạn, trải nghiệm và cơ hội kinh doanh, ngay cả khi công sức thao tác nhỏ.

Ví dụ, một báo giá có thể cần 9 phút thao tác nhưng mất 4 giờ mới gửi được vì chờ xác nhận giá. Rút thao tác xuống 6 phút không đồng nghĩa thời gian hoàn tất giảm từ 4 giờ xuống 6 phút. Nếu chờ xác nhận vẫn là nút thắt, lợi ích về đúng hạn có thể rất nhỏ.

Đối với một quy trình tuyến tính không có bước chồng lấn, có thể phân rã thời gian hoàn tất thành các đoạn thao tác và chờ. Với quy trình chạy song song, phải tính theo dòng thời gian thực tế; cộng thời lượng tất cả các nhánh sẽ phóng đại thời gian đầu-cuối.

### 2.2. Công thức cơ bản và điều kiện sử dụng

Nếu các lần thực hiện có mức công sức tương đối giống nhau:

```text
Giờ thao tác/người/kỳ
  = Số lần thực hiện/người/kỳ × Phút thao tác trung bình/lần ÷ 60
```

Nếu có nhiều loại tác vụ, hãy tách nhóm rồi cộng:

```text
Tổng giờ thao tác
  = Σ [Số lần của nhóm i × Phút thao tác trung bình của nhóm i] ÷ 60
```

Chẳng hạn, 30 báo giá đơn giản cần 6 phút/lần và 10 báo giá phức tạp cần 18 phút/lần tạo ra tổng công sức:

```text
(30 × 6 + 10 × 18) ÷ 60 = 6 giờ
```

Không lấy thời gian trung bình của riêng báo giá đơn giản rồi nhân cho cả 40 lần. Nếu mẫu quan sát lấy quá nhiều ca phức tạp, cũng không dùng trung bình mẫu đó để đại diện cho toàn bộ công việc mà chưa điều chỉnh theo cơ cấu thực tế.

Khi chỉ một phần số lần gặp vấn đề:

```text
Giờ tăng thêm do vấn đề/người/kỳ
  = Tổng số lần thực hiện
    × Tỷ lệ lần thực hiện bị ảnh hưởng
    × Phút tăng thêm trung bình trên một lần bị ảnh hưởng
    ÷ 60
```

Phải thống nhất mẫu số. “Trung bình 4 phút trên tất cả lượt” khác với “trung bình 4 phút trên lượt có lỗi”. Nếu số 4 đã tính cả các lượt không có lỗi, không nhân thêm tỷ lệ gặp lỗi.

### 2.3. Tổng công sức không phải toàn bộ lãng phí

Một công việc cần thời gian ngay cả khi được hỗ trợ tốt. Việc xác nhận yêu cầu hoặc kiểm tra giá có thể tạo giá trị và không nên loại bỏ. Có ba con số cần phân biệt:

1. **Tổng thời gian hiện tại:** người dùng đang dành bao nhiêu thời gian cho công việc.
2. **Thời gian tăng thêm do trở ngại:** phần tìm lại, nhập lại, sửa sai hoặc xử lý vòng lặp không cần thiết, có bằng chứng liên quan tới vấn đề.
3. **Thời gian có khả năng tiết kiệm:** phần một thay đổi cụ thể có thể giảm được, được ước lượng hoặc đo bằng thử nghiệm.

Không dùng toàn bộ con số thứ nhất để quảng bá cho con số thứ ba. Một cải tiến giảm được ba phút trong quy trình chín phút không “tiết kiệm toàn bộ chín phút”.

### 2.4. Đừng chỉ báo cáo trung bình

Trung bình thuận tiện để ước tính tổng công sức, nhưng dễ che giấu nhóm bị ảnh hưởng nặng. Tối thiểu nên xem:

- Trung bình để tính tổng, kèm số quan sát và cách lấy mẫu.
- Trung vị, tức P50, để mô tả lần thực hiện điển hình.
- Phân vị cao như P90 khi có đủ dữ liệu, để thấy nhóm tác vụ chậm.
- Tỷ lệ vượt ngưỡng có ý nghĩa với người dùng, chẳng hạn gửi sau hạn khách yêu cầu.
- Phân tách theo mức phức tạp, kinh nghiệm, thiết bị, thời điểm cao điểm hoặc điều kiện khác có liên quan.

Một thay đổi làm trung bình giảm nhưng P90 tăng có thể giúp đa số tác vụ đơn giản và làm hỏng các ca khó. Đây là thông tin quan trọng khi chọn phân khúc ra mắt và đặt chỉ số bảo vệ.

## 3. Đo chi phí: ai trả, trả vì điều gì và có thực sự tránh được không?

### 3.1. Lập sổ chi phí theo người chịu tác động

Chi phí của người dùng không đồng nhất với doanh thu hay chi phí của doanh nghiệp làm sản phẩm. Một tổ chức mua phần mềm có thể trả phí, nhân viên chịu công sức và khách hàng cuối chịu chậm trễ. Hãy ghi riêng từng bên.

| Khoản mục | Ví dụ | Cách xử lý khi định lượng |
|---|---|---|
| Chi trực tiếp theo lần | Phí gửi lại hồ sơ, phí chuyển tiền bổ sung | Đếm số lần phát sinh và số tiền thực trả |
| Chi định kỳ | Công cụ phụ trợ, dịch vụ kiểm tra dữ liệu | Xác định phần chi gắn với vấn đề và có thể hủy hoặc giảm |
| Xử lý sai sót | Hoàn tiền, làm lại, gọi hỗ trợ | Đo tỷ lệ lỗi, chi phí mỗi lỗi và trách nhiệm chi trả |
| Công sức lao động | Tìm kiếm, nhập lại, sửa thông tin | Ghi giờ công; nếu quy đổi tiền phải nêu cơ sở |
| Chuyển đổi cách làm | Học công cụ, chuyển dữ liệu, chạy song song | Tách chi một lần khỏi chi duy trì |

Chi phí xử lý một lỗi có thể gồm tiền và thời gian. Nếu thời gian sửa lỗi đã nằm trong phép đo thao tác, không cộng thêm lần nữa dưới nhãn “chi phí lỗi”.

### 3.2. Chi thực trả khác giá trị quy đổi của thời gian

Giả sử một nhân viên tiết kiệm được 4 giờ mỗi tháng. Nếu lương, giờ làm và số người không đổi, doanh nghiệp chưa tự động giảm tiền lương đã chi. Lợi ích trực tiếp có thể là năng lực xử lý thêm, ít tồn đọng hơn hoặc bớt làm ngoài giờ.

Có thể dùng đơn giá giờ công để so sánh mức tiêu hao nguồn lực:

```text
Giá trị nguồn lực quy đổi
  = Giờ công có thể giảm × Đơn giá giờ công đã chọn
```

Nhưng cần ghi nhãn đúng:

- **Tiền thực sự tránh được:** chẳng hạn bớt giờ làm thêm được trả theo giờ hoặc bỏ một khoản phí không còn cần thiết.
- **Năng lực được giải phóng:** thời gian có thể dành cho việc khác, chưa chứng minh tạo thêm tiền.
- **Giá trị thời gian tự đánh giá:** phản ánh sự đánh đổi của người dùng, không nhất thiết là giá thị trường hay khoản họ sẽ trả cho sản phẩm.

Với người làm độc lập, giá bán theo giờ cũng không mặc nhiên là giá trị một giờ tiết kiệm. Họ có thể chưa có khách hàng bổ sung, chỉ có các khoảng trống rời rạc hoặc cần thời gian khác để bán hàng. Cần hỏi thời gian đó có thể được dùng vào việc gì và đo việc sử dụng thực tế.

### 3.3. Chi phí tránh được và tổng lợi ích ròng

Một khoản đang chi chỉ là cơ hội tiết kiệm nếu thay đổi thực sự làm khoản đó giảm. Phí thuê bao còn ràng buộc trong kỳ, chi phí thiết bị đã mua hoặc phần chi phục vụ nhiều công việc có thể không giảm ngay.

Để so sánh một hướng giải quyết, tính trên cùng kỳ và cùng người chịu chi:

```text
Lợi ích tiền ròng trong kỳ
  = Chi thực trả tránh được trong kỳ
    + Lợi ích tiền tăng thêm đã có cơ sở
    - Chi tiền mới phát sinh trong kỳ
    - Chi chuyển đổi được phân bổ cho kỳ theo giả định đã nêu
```

Nếu tính tổng cho sáu tháng, có thể trừ trực tiếp toàn bộ chi chuyển đổi một lần trong sáu tháng đó. Nếu trình bày theo tháng bằng cách phân bổ, phải ghi cách phân bổ và không trừ khoản chuyển đổi lần thứ hai. Không nhân chi phí một lần cho mọi tháng.

Không nên ép năng lực được giải phóng vào công thức tiền ròng khi chưa có cơ chế chuyển thành tiền. Có thể báo cáo song song: “giảm 2 giờ thao tác và giảm 30.000 đồng chi trực tiếp mỗi tháng, đổi lại cần 45 phút thiết lập ban đầu”.

## 4. Định lượng cơ hội bị mất bằng một kịch bản đối chứng hợp lý

### 4.1. Cơ hội bị mất là gì?

Cơ hội bị mất là một kết quả có giá trị mà người dùng có thể đã đạt được nếu không bị trở ngại này, nhưng đã không đạt được hoặc chỉ đạt với xác suất thấp hơn.

Ví dụ:

- Bỏ lỡ hạn nộp một hồ sơ đủ điều kiện.
- Không nhận thêm được đơn việc vì phải làm lại công việc cũ.
- Giảm khả năng chốt một yêu cầu do phản hồi chậm.
- Không thể dành thời gian nghỉ ngơi hoặc chăm sóc gia đình như mong muốn.

Không phải cơ hội nào cũng nên quy ra tiền. Với các kết quả như nghỉ ngơi, giảm căng thẳng hoặc có mặt đúng giờ, có thể giữ thước đo tự nhiên: số buổi, số lần lỡ hẹn, giờ được trả lại hoặc tỷ lệ hoàn thành đúng hạn. Đừng gán một mức giá tùy ý chỉ để có tổng tiền lớn.

### 4.2. Không coi mọi trường hợp không thành công là tổn thất do vấn đề

Một báo giá gửi trễ và không chốt được chưa chứng minh sự trễ hạn gây ra thất bại. Khách hàng có thể không đủ ngân sách, đổi nhu cầu hoặc đã chọn đối tác từ trước. Ngược lại, việc sửa lỗi nhanh hơn có thể giúp người dùng nhưng không làm xác suất thắng tăng lên.

Cần đặt câu hỏi đối chứng:

> Với cùng loại yêu cầu và điều kiện tương đương, khả năng đạt kết quả sẽ thay đổi bao nhiêu nếu trở ngại này không còn?

Đối với cơ hội kinh doanh, một công thức kịch bản là:

```text
Giá trị cơ hội tăng thêm kỳ vọng
  = Số cơ hội đủ điều kiện có thể khôi phục
    × Mức tăng xác suất đạt kết quả do thay đổi
    × Giá trị kinh tế ròng trên một kết quả
```

Mức tăng xác suất được tính bằng chênh lệch tuyệt đối. Tăng từ 20% lên 30% là tăng 10 điểm phần trăm, nên hệ số trong công thức là 0,10, không phải 0,50 hay 10.

Với giao dịch, thường nên dùng **lợi nhuận đóng góp**, tức phần còn lại sau chi phí biến đổi để thực hiện giao dịch đó, thay vì dùng toàn bộ doanh thu. Nếu một hợp đồng thu 1 triệu đồng nhưng cần thêm 600.000 đồng chi phí để phục vụ, giá trị kinh tế tăng thêm không phải toàn bộ 1 triệu đồng. Cơ sở chi phí phải phù hợp với tình huống, không mặc định một tỷ lệ chung.

### 4.3. Ba điều phải xác minh trước khi tin phép tính

1. **Cơ hội đủ điều kiện:** người dùng thực sự có khả năng theo đuổi, có nhu cầu và đáp ứng điều kiện; không tính mọi lượt xem hay mọi khách hỏi.
2. **Khả năng khôi phục:** phần bỏ lỡ nào nằm trong phạm vi có thể tác động? Chờ người dùng thiếu dữ liệu không nhất thiết được khắc phục bằng việc nhập nhanh hơn.
3. **Mức tăng xác suất có quan hệ nhân quả:** chênh lệch giữa nhóm nhanh và chậm có thể do nhóm nhanh nhận yêu cầu dễ hơn. Dữ liệu quan sát chỉ tạo giả thuyết nếu chưa kiểm soát những khác biệt này.

Một thử nghiệm phân nhóm ngẫu nhiên phù hợp có thể giúp kiểm tra tác động. Nếu chưa thể thử nghiệm, có thể dùng nhóm so sánh gần tương đương, theo dõi trước-sau và ghi rõ các yếu tố gây nhiễu. Không gọi một phép so sánh trước-sau đơn thuần là bằng chứng chắc chắn về nguyên nhân.

Ngoài ra, phải kiểm tra năng lực phục vụ kết quả tăng thêm. Nếu người dùng không thể nhận thêm việc, “nhiều cơ hội chốt hơn” có thể chỉ chuyển nút thắt sang khâu giao hàng.

## 5. Từ lời kể đến một ước lượng có thể kiểm tra

### 5.1. Thu thập bằng chứng từ nhiều góc nhìn

| Nguồn | Giúp biết điều gì? | Điểm cần thận trọng |
|---|---|---|
| Phỏng vấn về lần gần nhất | Bối cảnh, hậu quả, cách xử lý hiện tại | Người dùng dễ nhớ nhầm tổng thời gian hoặc nhớ ca tệ nhất |
| Quan sát hoặc ghi thời gian tác vụ | Các bước, công sức chủ động, vòng lặp sửa lỗi | Hành vi có thể khác khi bị quan sát; mẫu nhỏ chưa đại diện |
| Nhật ký theo ngày hoặc tuần | Tần suất, gián đoạn, công việc ngoài công cụ | Có thể bỏ sót lần ghi hoặc tự chọn chỉ ghi ca khó |
| Dấu thời gian và sự kiện hệ thống | Thời gian đầu-cuối, tỷ lệ hoàn thành, phân bố | Một tab mở lâu không chứng minh người dùng thao tác suốt thời gian đó |
| Hóa đơn và bản ghi giao dịch | Khoản thực trả và chi phí phát sinh | Cần tách khoản chung cho nhiều mục đích và dữ liệu ngoài kỳ |
| Thử nghiệm một thay đổi nhỏ | Mức giảm công sức và tác động tới kết quả | Cần theo dõi lỗi, chất lượng, chi chuyển đổi và kết quả bất lợi |

Chỉ thu thập dữ liệu cần thiết, có sự đồng ý phù hợp. Với báo giá hoặc giao dịch có thông tin khách hàng, ưu tiên thời lượng, mã sự kiện và số tổng hợp; không cần sao chép tên, số điện thoại hay nội dung thương mại nếu không phục vụ phép đo.

### 5.2. Hỏi bằng câu chuyện cụ thể

Thay vì hỏi “Bạn mất bao nhiêu thời gian vì hệ thống quá chậm?”, hãy hỏi:

- “Lần gần nhất bạn gửi một báo giá là khi nào? Bạn có thể đi qua từng bước không?”
- “Bước nào bạn trực tiếp làm, bước nào bạn chờ người khác?”
- “Bạn bắt đầu lúc nào và gửi lúc nào? Trong khoảng đó bạn có làm công việc khác không?”
- “Tháng vừa rồi có khoảng bao nhiêu yêu cầu tương tự? Có bản ghi nào giúp kiểm tra không?”
- “Có khoản nào bạn phải trả thêm vì lần này? Khoản đó có phát sinh nếu mọi thứ diễn ra thuận lợi không?”
- “Bạn đã không làm được việc gì khác? Cơ hội đó còn mở khi bạn xử lý xong không?”

Không cung cấp sẵn con số lớn rồi yêu cầu người dùng đồng ý. Khi họ ước lượng, ghi đó là **tự báo cáo**, không chuyển thành số đo quan sát.

### 5.3. Lưu dấu vết của mỗi con số

Một bảng bằng chứng gọn nên có:

```text
Biến đo | Định nghĩa | Đơn vị và kỳ | Nguồn | Mẫu/phân khúc
        | Ngày đo | Giá trị hoặc khoảng | Giả định | Mức chắc chắn
```

Ví dụ: “9 phút/lượt” chỉ có ý nghĩa khi biết đó là thời gian thao tác trung bình, trên các yêu cầu đã đủ dữ liệu, có tính sửa lỗi, không tính chờ, được ghi ở nhóm người dùng nào và trong kỳ nào.

Tách ba nhãn ngay trong tài liệu:

- **Đã đo:** thu được bằng phương pháp đã mô tả trong phạm vi mẫu.
- **Ước lượng:** suy ra từ dữ liệu, chẳng hạn nhân tần suất tháng với thời gian trung bình quan sát.
- **Giả định cần kiểm chứng:** chưa có bằng chứng đủ mạnh, chẳng hạn phần cơ hội có thể khôi phục hoặc mức tăng xác suất chốt.

Một số đã đo trong mẫu không tự động là sự thật của toàn thị trường. Khi ngoại suy, cần biết số người dùng phù hợp và tỷ lệ thực sự gặp vấn đề. Không nhân tổn thất của nhóm nặng nhất cho toàn bộ người đăng ký.

## 6. Sản phẩm mẫu: hồ sơ định lượng việc chuẩn bị báo giá

Tình huống sau hoàn toàn giả định để minh họa phép tính, không phải dữ liệu thị trường hay kết quả thử nghiệm thật. Các con số được chuẩn hóa về **một người dùng trong một tháng bốn tuần**.

### 6.1. Dữ kiện và ranh giới

Công việc được đo từ khi nhận đủ dữ liệu đầu vào đến khi gửi báo giá. Thời gian thao tác bao gồm kiểm tra và sửa trước khi gửi; không bao gồm thời gian chờ khách bổ sung dữ liệu. Tần suất và thời lượng dưới đây dùng cho cùng một loại báo giá, trong cùng phân khúc.

| Dữ kiện | Giá trị minh họa | Vai trò trong phép tính |
|---|---:|---|
| Yêu cầu báo giá hợp lệ mỗi tháng | 48 lượt | Mẫu số tần suất |
| Thời gian thao tác hiện tại | Trung bình 9 phút/lượt | Ước lượng tổng công sức |
| Kịch bản sau thay đổi | Trung bình 6 phút/lượt | Mục tiêu cần thử nghiệm, chưa phải kết quả |
| Chi trực tiếp hiện tại liên quan quy trình | 60.000 đồng/tháng | Khoản tiền đang chi |
| Phần chi dự kiến tránh được | 20.000 đồng/tháng | Giả định cần kiểm tra khả năng cắt giảm |
| Giá trị tham chiếu cho giờ được giải phóng | 100.000 đồng/giờ | Chỉ để quy đổi nguồn lực, không phải tiền chắc chắn thu được |
| Báo giá gửi sau hạn khách yêu cầu | 12/48 lượt | Dấu hiệu về hậu quả chậm trễ |
| Lượt trễ giả định có thể khôi phục | 8 lượt/tháng | Chưa được chứng minh nằm trong phạm vi giải quyết |
| Xác suất chốt giả định khi trễ và khi kịp hạn | 20% và 30% | Giả định về tác động cần kiểm chứng |
| Lợi nhuận đóng góp mỗi hợp đồng tăng thêm | 500.000 đồng | Đã trừ chi phí biến đổi trong ví dụ |

### 6.2. Tính thời gian và chi phí trực tiếp

Tổng công sức hiện tại:

```text
48 × 9 ÷ 60 = 7,2 giờ/người/tháng
```

Nếu kịch bản 6 phút/lượt đạt được với chất lượng không giảm:

```text
Công sức sau thay đổi = 48 × 6 ÷ 60 = 4,8 giờ/người/tháng
Thời gian giải phóng = 7,2 - 4,8 = 2,4 giờ/người/tháng
Giá trị nguồn lực tham chiếu = 2,4 × 100.000 = 240.000 đồng/tháng
```

Phép tính không chứng minh toàn bộ 7,2 giờ là lãng phí. Nó cũng không chứng minh người dùng thu thêm 240.000 đồng. Đây là giá trị quy đổi của một mục tiêu giải phóng 2,4 giờ.

Chi trực tiếp sau khi cắt được phần đã giả định:

```text
60.000 - 20.000 = 40.000 đồng/tháng
```

Lợi ích chi trực tiếp là **20.000 đồng/tháng**, không phải 60.000 đồng. Chưa có dữ liệu về phí công cụ mới và chi chuyển đổi, nên chưa tính được lợi ích tiền ròng của một phương án cụ thể.

### 6.3. Tính cơ hội theo giả định, không ghi thành doanh thu chắc chắn

Tỷ lệ trễ hiện tại là:

```text
12 ÷ 48 = 25%
```

Không lấy 12 lượt trễ nhân 500.000 đồng và gọi đó là thiệt hại chắc chắn. Trong kịch bản này, chỉ 8 lượt được giả định có thể khôi phục, và việc kịp hạn chỉ tăng xác suất chốt thêm 10 điểm phần trăm:

```text
Hợp đồng tăng thêm kỳ vọng = 8 × (0,30 - 0,20) = 0,8 hợp đồng/tháng
Lợi nhuận đóng góp tăng thêm kỳ vọng = 0,8 × 500.000 = 400.000 đồng/tháng
```

“0,8 hợp đồng/tháng” là trung bình kỳ vọng khi lặp lại nhiều tháng hoặc trên nhiều người tương tự, không phải một hợp đồng có thể chia nhỏ trong tháng thực tế.

Con số 400.000 đồng phụ thuộc vào nhiều giả định. Đặc biệt, giảm ba phút thao tác chưa chứng minh sẽ giúp tám lượt báo giá kịp hạn. Cần theo dõi nguyên nhân trễ và kiểm tra xem thay đổi có tác động tới nút thắt đó không. Nếu phần lớn độ trễ đến từ chờ xác nhận bên ngoài, cơ hội khôi phục có thể thấp hơn nhiều, thậm chí bằng không.

### 6.4. Không cộng các kịch bản chồng lấn

Không tự động công bố tổng lợi ích là:

```text
240.000 + 20.000 + 400.000 = 660.000 đồng/tháng
```

Nếu 400.000 đồng đã phản ánh việc dùng chính 2,4 giờ được giải phóng để nhận thêm việc, cộng 240.000 đồng sẽ tính hai lần giá trị của cùng thời gian. Ngay cả khi cơ hội đến từ việc phản hồi đúng hạn, vẫn phải kiểm tra hai nguồn lợi ích có độc lập không và năng lực phục vụ thêm có đủ không.

Cách báo cáo tốt hơn ở giai đoạn này:

> Mỗi người dùng trong phân khúc minh họa dành khoảng 7,2 giờ/tháng cho việc chuẩn bị 48 báo giá. Mục tiêu giảm từ 9 xuống 6 phút/lượt tương đương 2,4 giờ được giải phóng mỗi tháng. Có thể tránh thêm 20.000 đồng chi trực tiếp nếu khoản chi này thực sự cắt được. Tác động tới cơ hội chốt chưa được xác nhận; một kịch bản giả định cho giá trị tăng thêm kỳ vọng 400.000 đồng/tháng, không cộng vào lợi ích đã kiểm chứng.

### 6.5. Dùng khoảng để thấy giả định nào đáng kiểm tra

Giữ số cơ hội khôi phục là 8 và lợi nhuận đóng góp là 500.000 đồng; chỉ thay mức tăng xác suất chốt:

| Mức tăng xác suất giả định | Hợp đồng tăng thêm kỳ vọng/tháng | Giá trị tăng thêm kỳ vọng/tháng |
|---:|---:|---:|
| 0 điểm phần trăm | 0 | 0 đồng |
| 5 điểm phần trăm | 0,4 | 200.000 đồng |
| 10 điểm phần trăm | 0,8 | 400.000 đồng |

Đây là phân tích độ nhạy của một kịch bản, không phải khoảng tin cậy thống kê. Nó cho thấy cần kiểm tra mối liên hệ giữa đúng hạn và chốt trước khi dùng cơ hội kinh doanh để biện minh cho một khoản đầu tư lớn. Không loại bỏ kịch bản không có tác động chỉ vì nó làm đề xuất kém hấp dẫn.

### 6.6. Hồ sơ đầu ra và quy tắc ra quyết định

Sau khi tính, nhóm bàn giao **một hồ sơ vấn đề**, không chỉ một tổng tiền. Bảng dưới đây là sản phẩm đầu ra đầy đủ cho tình huống giả định này; các dữ kiện đầu vào vẫn là dữ liệu minh họa, chưa phải kết quả nghiên cứu thật.

| Thành phần hồ sơ | Nội dung bàn giao |
|---|---|
| Người chịu tác động và phạm vi | Một người làm dịch vụ độc lập; 48 yêu cầu báo giá hợp lệ trong tháng bốn tuần; từ đủ dữ liệu đến gửi báo giá |
| Hiện trạng mô hình | 7,2 giờ thao tác/tháng; 60.000 đồng chi trực tiếp/tháng; 12/48 báo giá trễ; chưa quy toàn bộ thời gian thành lãng phí |
| Giả thuyết can thiệp | Giảm thao tác từ 9 xuống 6 phút/lượt, không tăng lỗi; nếu đạt sẽ giải phóng 2,4 giờ/tháng |
| Sổ lợi ích riêng | 2,4 giờ năng lực; 20.000 đồng chi trực tiếp có thể tránh; 400.000 đồng cơ hội kỳ vọng chỉ thuộc kịch bản giả định; không công bố tổng 660.000 đồng |
| Khoảng chưa biết | Phí mới, chi chuyển đổi; khoản nào thực cắt được; nguyên nhân trễ; phần cơ hội khôi phục và tác động nhân quả tới chốt |
| Kế hoạch lấy bằng chứng | Ghi mã báo giá, loại tác vụ, phút thao tác, mốc đủ dữ liệu/gửi, hạn cần gửi, nguyên nhân trễ và sửa lỗi; đối chiếu hóa đơn khoản chi, chỉ thu dữ liệu cần thiết với sự đồng ý phù hợp |
| Thiết kế so sánh | So sánh nhóm dùng thay đổi với nhóm cách làm hiện tại có cơ cấu tác vụ tương đương; ưu tiên phân nhóm ngẫu nhiên khi phù hợp, chốt trước cỡ mẫu và thời gian theo độ chính xác cần có |
| Chỉ số kết quả | Phút thao tác trung bình/lượt hợp lệ; theo dõi thêm P90, tỷ lệ kịp hạn và tỷ lệ hoàn thành, không loại ca bỏ dở khỏi báo cáo |
| Chỉ số bảo vệ | Tỷ lệ báo giá phải đính chính; chất lượng phục vụ các hợp đồng nhận thêm; báo cáo riêng chi phí mới |
| Kết luận hiện tại | Có căn cứ tính toán trong mô hình để kiểm chứng hướng giảm thao tác; chưa đủ bằng chứng tuyên bố tăng tiền ròng, tăng chốt hoặc đặt giá bán từ tổn thất quy đổi |

Quy tắc nghiệm thu được chốt trước khi xem kết quả thử nghiệm. Mốc 6 phút dưới đây là mục tiêu giả định của ca học, không phải chuẩn chung cho mọi sản phẩm. Ca này không chấp nhận tăng tỷ lệ đính chính hoặc bỏ dở so với nhóm so sánh; nếu độ bất định còn lớn tới mức chưa loại trừ được tăng lỗi, kết luận vẫn là chưa đủ bằng chứng an toàn để mở rộng.

| Điều kiện quan sát sau thử nghiệm | Quyết định trong hồ sơ |
|---|---|
| Dữ liệu đủ độ chính xác theo kế hoạch; thao tác đạt mục tiêu ≤ 6 phút/lượt; tỷ lệ đính chính và bỏ dở không tăng theo quy tắc trên | Ghi mức giảm quan sát trong đúng mẫu và điều kiện; xem xét mở rộng kiểm chứng, chưa suy ra tác động tới chốt |
| Thao tác giảm nhưng lỗi hoặc tỷ lệ bỏ dở tăng | Không nghiệm thu chỉ dựa trên tốc độ; phân tích bước gây lỗi và sửa cách làm trước khi mở rộng |
| Mẫu nhỏ, thiếu mốc thời gian hoặc cơ cấu hai nhóm lệch đáng kể | Giữ kết luận chưa đủ bằng chứng; sửa phép đo hoặc bổ sung mẫu, không ghi bằng không và không ghi đã thành công |
| Thời gian chờ bên ngoài không đổi, không thấy tỷ lệ kịp hạn cải thiện | Chỉ báo cáo lợi ích công sức nếu đã kiểm chứng; bỏ tuyên bố khôi phục tám cơ hội và điều tra nút thắt chờ |
| Khoản chi 20.000 đồng không thể hủy trong kỳ | Ghi tiền tránh được trong kỳ là 0 đồng; giữ phần tiết kiệm có thể có trong kỳ sau như một giả định riêng |

### 6.7. Vì sao thiết kế hồ sơ như vậy?

1. **Một đơn vị và một kỳ xuyên suốt:** dùng người/tháng bốn tuần tránh nhân lẫn số lần của nhóm với thời gian của một người; khi mở rộng phải xác minh số người thực bị ảnh hưởng.
2. **Sổ lợi ích tách cột:** giữ giờ, tiền và cơ hội riêng giúp người quyết định thấy lợi ích nào có thể sử dụng ngay và phần nào có nguy cơ tính hai lần.
3. **Chốt chỉ số bảo vệ trước:** tốc độ giảm do bỏ bước kiểm tra không phải thành công; quan sát đính chính và bỏ dở ngăn tối ưu sai mục tiêu.
4. **Ngoại lệ có quyết định cụ thể:** khi chờ xác nhận mới là nút thắt, nhóm vẫn có thể kiểm chứng lợi ích công sức nhưng dừng lập luận tăng chốt. Nếu không còn lượt đủ điều kiện trong kỳ thử, tỷ lệ chốt là “không tính được”, không phải 0%; kéo dài hoặc đổi cách lấy mẫu trước khi kết luận.

## 7. Dùng kết quả để định hình vấn đề và chọn việc kiểm chứng tiếp theo

### 7.1. Viết phát biểu vấn đề có quy mô và độ chắc chắn

Một mẫu ngắn:

```text
[Phân khúc] cần [kết quả công việc] trong [bối cảnh].
Hiện [trở ngại] xuất hiện ở [tần suất/phạm vi].
Hậu quả đã đo hoặc ước lượng là [thời gian/chi phí], trên [kỳ và mẫu số].
Hậu quả về [cơ hội] còn phụ thuộc [giả định cần kiểm chứng].
```

Không đưa giải pháp vào như một nguyên nhân đã biết. “Người dùng chưa có tính năng tự động” không mô tả tổn thất. “Người dùng phải tìm thông tin trong ba nguồn và nhập lại trước mỗi báo giá” gần với hành vi cần quan sát hơn.

### 7.2. Chuyển tổn thất thành chỉ số có thể theo dõi

| Tác động muốn cải thiện | Chỉ số chính | Chỉ số bảo vệ |
|---|---|---|
| Công sức chuẩn bị | Phút thao tác trung bình/lượt hợp lệ | Tỷ lệ sai thông tin, số lần phải làm lại |
| Độ chậm của quy trình | Thời gian đầu-cuối; tỷ lệ gửi kịp hạn | Tỷ lệ gửi thiếu nội dung hoặc phải đính chính |
| Chi trực tiếp | Đồng thực trả/người/tháng cho khoản xác định | Chi mới phát sinh; phí bị chuyển sang bên khác |
| Cơ hội kinh doanh | Tỷ lệ chốt trên yêu cầu đủ điều kiện, lợi nhuận đóng góp | Chất lượng phục vụ, năng lực giao hàng, hủy hoặc hoàn tiền |

Thống nhất cách đo trước và sau. Nếu chỉ đo người hoàn thành thành công mà bỏ các ca bỏ cuộc, thời gian trung bình có thể đẹp hơn trong khi trải nghiệm tệ hơn. Cần theo dõi thêm tỷ lệ hoàn thành và lý do bỏ dở.

### 7.3. Ưu tiên theo tác động có thể thay đổi, không theo con số gây ấn tượng

Một vấn đề có tổng tổn thất lớn nhưng nằm ngoài phạm vi tác động của sản phẩm chưa chắc đáng ưu tiên hơn vấn đề nhỏ hơn nhưng có thể khắc phục rõ ràng. Khi thảo luận lộ trình, đặt cạnh nhau:

- Mức tổn thất trên một người hoặc một lần.
- Số người và số lần thực sự bị ảnh hưởng.
- Phần tổn thất có thể giảm bằng hướng can thiệp đang cân nhắc.
- Độ chắc chắn của bằng chứng và chi phí kiểm chứng tiếp.
- Chi phí xây dựng, vận hành, chuyển đổi và rủi ro làm chất lượng giảm.

Tổn thất hiện tại cũng không bằng mức sẵn sàng trả. Người dùng có thể chịu công việc khó chịu nhưng không có ngân sách, không tin giải pháp hoặc không muốn đổi quy trình. Cần kiểm chứng nhu cầu và hành vi lựa chọn riêng, không lấy tiền quy đổi thời gian làm giá bán mặc định.

Khi ra mắt, tránh hứa “tiết kiệm X giờ cho mọi người” từ mẫu nhỏ. Nêu đúng phân khúc, điều kiện và kết quả đã quan sát. Nếu mới có mục tiêu hoặc mô phỏng, phải giữ nhãn đó trong cả tài liệu nội bộ lẫn thông điệp dự kiến.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Cộng mọi phút chờ vào giờ công mất | Nhầm thời gian đầu-cuối với công sức; các lượt chờ song song có thể làm tổng bị phóng đại | Ghi riêng phút thao tác và khoảng chờ theo dòng thời gian. Sai: “chờ 4 giờ = mất 4 giờ công” → Đúng: báo cáo 9 phút thao tác và 4 giờ hoàn tất nếu đó là số đo tương ứng |
| Lấy trung bình trên lượt lỗi rồi nhân mọi lượt; hoặc nhân tỷ lệ lỗi lần thứ hai | Mẫu số không nhất quán khiến tổng tác động quá cao hoặc quá thấp | Ghi rõ “phút/lượt lỗi” hay “phút/mọi lượt”. Chỉ nhân tỷ lệ bị ảnh hưởng khi thời lượng là trung bình trên các lượt bị ảnh hưởng |
| Tuyên bố tiết kiệm toàn bộ thời gian quy trình | Đánh đồng công việc cần thiết với phần tăng thêm do trở ngại, khiến cam kết không thể đạt | Đo bước thừa và kịch bản can thiệp. Sai: “bỏ 7,2 giờ” → Đúng: “mục tiêu giải phóng 2,4 trong 7,2 giờ” với điều kiện chất lượng không giảm |
| Dùng giờ giải phóng nhân lương rồi ghi tiền tiết kiệm | Lương cố định không giảm khi năng lực tăng; báo cáo lợi ích tiền ròng bị thổi phồng | Giữ giờ và giá trị nguồn lực ở cột riêng; chỉ ghi tiền tránh được nếu có khoản trả thực sự giảm, như giờ làm thêm trả theo giờ |
| Nhân mọi đơn không chốt với doanh thu một đơn | Bỏ qua điều kiện cơ hội, khả năng khôi phục, xác suất đối chứng và chi phục vụ | Dùng lượt đủ điều kiện có thể khôi phục × chênh lệch xác suất do thay đổi × lợi nhuận đóng góp; chưa có bằng chứng thì ghi kịch bản, không ghi thiệt hại đã đo |
| Cộng giá trị giờ giải phóng với lợi nhuận từ chính giờ đó | Hai phép tính định giá cùng một nguồn lực nên tổng lợi ích bị tính hai lần | Vẽ quan hệ giữa các lợi ích và chọn một cách định giá cho phần chồng lấn; công bố các kịch bản riêng thay vì tổng cộng |
| Gộp dữ liệu thiếu hoặc ca bỏ cuộc thành 0 phút rồi chỉ so sánh trung bình | Ca khó biến mất khỏi phép đo, làm tốc độ trông tốt hơn dù trải nghiệm xấu đi | Phân loại thiếu dữ liệu, chưa hoàn tất và hoàn tất; báo cáo tỷ lệ hoàn thành, lý do bỏ dở cùng trung bình/P90 trên nhóm được định nghĩa rõ |

## Bài thực hành

Bốn bài dưới đây độc lập; không cộng số liệu giữa các bài. Mọi dữ kiện đều là giả định phục vụ học tập. Hãy giải trước khi mở phần đáp án.

### Bài 1. Chuẩn hóa công sức theo cơ cấu tác vụ

Một người xử lý trong một tuần 40 hồ sơ đơn giản, mỗi hồ sơ cần trung bình 4 phút thao tác, và 10 hồ sơ phức tạp, mỗi hồ sơ cần 16 phút. Trong 16 phút của hồ sơ phức tạp có 6 phút nhập lại đã được xác định là bước thừa. Một hướng cải tiến chỉ kỳ vọng giảm một nửa phần nhập lại này, không thay đổi hồ sơ đơn giản.

**Đầu ra:** tính tổng giờ thao tác hiện tại, giờ tăng thêm do nhập lại và giờ có thể giải phóng mỗi người mỗi tuần. Viết một câu kết luận tách tổng công sức khỏi mục tiêu tiết kiệm và nêu vì sao không lấy trung bình riêng của nhóm đơn giản nhân cho mọi hồ sơ.

### Bài 2. Tách tiền ròng khỏi năng lực giải phóng

Một cửa hàng cân nhắc thay đổi trong kỳ ba tháng. Mỗi tháng có thể hủy 50.000 đồng phí đang trả; công cụ mới tốn 30.000 đồng/tháng và 60.000 đồng thiết lập trả một lần đầu kỳ. Giả định các khoản này chắc chắn phát sinh đúng như mô tả, không có thuế hay khoản khác. Thay đổi còn giải phóng 1,5 giờ thao tác/tháng; lương không đổi, chưa có kế hoạch dùng giờ đó để tạo doanh thu. Đơn giá quy đổi nguồn lực là 80.000 đồng/giờ.

**Đầu ra:** lập phép tính tiền ròng cho cả ba tháng; báo cáo giờ và giá trị nguồn lực riêng; giải thích có được cộng giá trị nguồn lực vào tiền tiết kiệm hay không. Phân biệt tổng cả kỳ với dòng tiền từng tháng, không nhân khoản thiết lập cho ba tháng.

### Bài 3. Kiểm tra cơ hội và nhánh không có tác động

Một người làm dịch vụ có 15 yêu cầu đủ điều kiện bị phản hồi trễ mỗi tháng. Nhóm giả định có thể khôi phục 6 yêu cầu; xác suất chốt giả định tăng từ 15% lên 25%. Mỗi hợp đồng mang về 900.000 đồng và cần thêm 600.000 đồng chi phí biến đổi. Để phục vụ số hợp đồng tăng thêm, người dùng dự kiến dùng đúng một giờ đã giải phóng, đang được quy đổi 100.000 đồng. Chưa có kết quả thử nghiệm; cũng có khả năng mọi lượt trễ đều do chờ xác nhận ngoài phạm vi sản phẩm.

**Đầu ra:** tính hợp đồng và lợi nhuận đóng góp tăng thêm kỳ vọng; đánh giá phép cộng lợi nhuận đó với 100.000 đồng; tính nhánh không khôi phục được lượt nào. Nêu ít nhất hai bằng chứng cần có trước khi dùng kịch bản để ưu tiên tính năng.

### Bài 4. Tổng hợp hồ sơ đối chiếu phiếu giao hàng

Một nhóm đang tìm hiểu việc đối chiếu phiếu giao hàng tại cửa hàng nhỏ. Các dữ kiện dưới đây là tình huống giả định độc lập với ví dụ báo giá:

- Mỗi nhân viên xử lý 80 phiếu trong một tháng.
- 25% số phiếu có thông tin thiếu; mỗi phiếu thiếu cần thêm trung bình 6 phút thao tác so với phiếu đủ thông tin.
- Mỗi phiếu thiếu có trung bình 30 phút chờ người khác phản hồi. Trong lúc chờ, nhân viên vẫn có thể xử lý phiếu khác.
- Phí liên lạc bổ sung hiện tại là 40.000 đồng/người/tháng. Nhóm ước lượng chỉ có thể cắt một nửa khoản này.
- Một thay đổi thử nghiệm được kỳ vọng loại bỏ công sức tăng thêm ở 60% số phiếu thiếu, chưa có kết quả thực đo.
- Đơn giá giờ công dùng để quy đổi nguồn lực là 90.000 đồng/giờ. Lương tháng không thay đổi.
- Nhóm nghe kể có hai đơn bán hàng bị lỡ nhưng chưa xác minh nguyên nhân hoặc lợi nhuận của hai đơn đó.

**Yêu cầu**

1. Tính số phiếu bị ảnh hưởng và tổng giờ thao tác tăng thêm mỗi tháng.
2. Tính thời gian có khả năng được giải phóng theo kịch bản thử nghiệm.
3. Tách tiền trực tiếp có thể tránh được khỏi giá trị nguồn lực quy đổi.
4. Giải thích vì sao không được cộng toàn bộ thời gian chờ vào giờ công bị mất.
5. Nêu dữ liệu còn thiếu để định lượng cơ hội từ hai đơn bán hàng.
6. Chọn một chỉ số kết quả và một chỉ số bảo vệ cho thử nghiệm.

**Đầu ra:** một bảng tách hiện trạng, mục tiêu, tiền trực tiếp, nguồn lực và cơ hội chưa xác minh; kèm giải thích thời gian chờ và một cặp chỉ số thử nghiệm. Bảng phải gắn nhãn phần nào chỉ là kịch bản, không đưa hai đơn bị lỡ vào tổng thiệt hại.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

### Đáp án bài 1

- Tổng thao tác: (40 × 4 + 10 × 16) ÷ 60 = **5 giờ 20 phút/người/tuần**.
- Phần nhập lại tăng thêm: 10 × 6 ÷ 60 = **1 giờ/người/tuần**; phần này đã nằm trong tổng trên, không cộng lần nữa.
- Mục tiêu giải phóng: 1 × 50% = **0,5 giờ/người/tuần**. Nếu đạt và các bước khác không đổi, công sức còn 4 giờ 50 phút.
- Kết luận: “Trong mô hình một tuần, người dùng dành 5 giờ 20 phút; hướng cải tiến kỳ vọng giảm 30 phút nhập lại, chưa phải kết quả thực đo.” Lấy 4 phút nhân cả 50 hồ sơ bỏ qua cơ cấu nhóm phức tạp nên không đại diện tổng công sức.

### Đáp án bài 2

- Tiền ròng cả kỳ = 3 × 50.000 - 3 × 30.000 - 60.000 = **0 đồng/ba tháng**. Khoản thiết lập chỉ trừ một lần.
- Dòng tiền ròng: tháng đầu 50.000 - 30.000 - 60.000 = **-40.000 đồng**; tháng hai và tháng ba mỗi tháng **+20.000 đồng**. Tổng bằng 0 không có nghĩa tháng đầu không cần chi thêm tiền.
- Năng lực giải phóng: 3 × 1,5 = **4,5 giờ/ba tháng**; giá trị nguồn lực tham chiếu là 4,5 × 80.000 = **360.000 đồng/ba tháng**. Đây là cách định giá năng lực, không phải khoản tiền đã tránh được khi lương và doanh thu chưa thay đổi.
- Không ghi tiền tiết kiệm là 360.000 đồng. Báo cáo song song “tiền ròng 0 đồng trong ba tháng và 4,5 giờ năng lực theo kịch bản” để người quyết định cân nhắc lợi ích phi tiền.

### Đáp án bài 3

- Chênh lệch xác suất là 0,25 - 0,15 = **0,10**, tức 10 điểm phần trăm. Hợp đồng tăng thêm kỳ vọng = 6 × 0,10 = **0,6 hợp đồng/tháng**.
- Lợi nhuận đóng góp/hợp đồng = 900.000 - 600.000 = **300.000 đồng**; tăng thêm kỳ vọng = 0,6 × 300.000 = **180.000 đồng/tháng**, chưa được xác minh. Dùng doanh thu 900.000 đồng làm giá trị tăng thêm sẽ bỏ sót chi phục vụ.
- Không cộng thêm 100.000 đồng để thành 280.000 đồng: trong đề, đúng giờ giải phóng đó được dùng để tạo phần hợp đồng tăng thêm. Hai số là hai cách mô tả giá trị có chồng lấn, không phải hai lợi ích độc lập.
- Nếu không khôi phục được lượt nào: 0 × 0,10 × 300.000 = **0 đồng cơ hội tăng thêm**. Điều này không phủ nhận khả năng có lợi ích công sức, nhưng loại lập luận tăng chốt trong nhánh ấy.
- Cần kiểm tra nguyên nhân trễ để xác định sáu lượt thực sự khôi phục được; so sánh phù hợp để ước lượng tác động tới chốt thay vì chỉ tương quan; đối chiếu chi phí biến đổi và năng lực phục vụ. Chưa có các bằng chứng đó thì chỉ dùng kịch bản để chọn giả thuyết cần thử, không gọi là kết quả kinh doanh đã đạt.

### Đáp án bài 4

Số phiếu thiếu thông tin:

```text
80 × 25% = 20 phiếu/người/tháng
```

Tổng thời gian thao tác tăng thêm:

```text
20 × 6 ÷ 60 = 2 giờ/người/tháng
```

Thời gian có khả năng được giải phóng nếu kịch bản đạt được:

```text
2 × 60% = 1,2 giờ/người/tháng
```

Giá trị nguồn lực quy đổi là 1,2 × 90.000 = **108.000 đồng/người/tháng**. Đây không phải khoản giảm lương đã chi. Tiền trực tiếp có thể tránh được là 40.000 × 50% = **20.000 đồng/người/tháng**, nếu giả định cắt giảm được xác nhận. Chưa biết chi phí của thay đổi nên chưa có lợi ích tiền ròng.

Tổng thời gian chờ cộng theo từng phiếu là 20 × 30 ÷ 60 = **10 giờ-phiếu chờ/tháng**. Các khoảng này có thể chồng lấn và nhân viên vẫn làm việc khác, nên không được gọi là 10 giờ lao động mất đi hoặc 10 giờ kéo dài của toàn bộ quy trình trong tháng. Muốn đánh giá hậu quả, cần đo thời gian hoàn tất mỗi phiếu, hạn cần xử lý và mức gián đoạn thực tế.

Hai đơn bán hàng chưa đủ để tính cơ hội bằng tiền. Cần biết chúng có đủ điều kiện, có thực sự mất vì việc đối chiếu chậm, thay đổi có ngăn được sự chậm trễ đó không, khả năng chốt đối chứng và giá trị kinh tế tăng thêm sau chi phí phục vụ. Trước mắt nên ghi đây là tín hiệu cần điều tra, không ghi tổn thất bằng toàn bộ giá trị hai đơn.

Một cặp chỉ số hợp lý là **phút thao tác tăng thêm trên mỗi phiếu thiếu thông tin** và **tỷ lệ đối chiếu sai hoặc phải làm lại**. Cũng cần theo dõi tỷ lệ phiếu thiếu để xem thay đổi giải quyết nguyên nhân hay chỉ làm nhanh bước xử lý hậu quả.

Tóm tắt bảng bàn giao cho bài 4:

| Nhóm | Giá trị / cách ghi | Trạng thái trong tình huống |
|---|---|---|
| Hiện trạng thao tác tăng thêm | 20 phiếu thiếu; 2 giờ/người/tháng | Tính từ dữ kiện giả định, không phải số đo thực địa |
| Mục tiêu giải phóng | 1,2 giờ/người/tháng | Kịch bản loại bỏ 60% công sức tăng thêm |
| Tiền trực tiếp tránh được | 20.000 đồng/người/tháng | Giả định có thể cắt một nửa phí liên lạc |
| Giá trị nguồn lực | 108.000 đồng/người/tháng | Không phải tiền lương giảm |
| Chờ đợi | 10 giờ-phiếu chờ/tháng | Có thể chồng lấn; không cộng thành giờ công mất |
| Cơ hội | Hai đơn được kể lại, chưa định lượng tiền | Cần kiểm tra điều kiện, nguyên nhân, khả năng khôi phục và giá trị tăng thêm |
| Thử nghiệm | Phút tăng thêm/phiếu thiếu; bảo vệ tỷ lệ sai hoặc làm lại | Giữ định nghĩa và mẫu số nhất quán trước-sau |

</details>

## Câu hỏi tự kiểm tra

1. Một số đo “phút trung bình/lượt” cần ghi thêm những gì để người khác không nhân sai tỷ lệ gặp vấn đề?
2. Tại sao trung bình giảm nhưng P90 tăng vẫn có thể là tín hiệu cần dừng mở rộng?
3. Tỷ lệ chốt “không tính được vì không có lượt đủ điều kiện” khác tỷ lệ chốt bằng 0 như thế nào?
4. Người dùng nhớ rằng họ mất rất nhiều thời gian có phải là số đo thời lượng không? Nên ghi nhận và kiểm tra lời kể ra sao?
5. Khi nào một mục tiêu tiết kiệm mới có thể được báo cáo thành kết quả đã quan sát, và kết quả đó được khái quát đến đâu?
6. Vì sao tổn thất thời gian quy đổi của người dùng không tự động là mức giá họ sẵn sàng trả?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Ghi phạm vi mẫu số và cách lấy mẫu:** phút trên mọi lượt hay chỉ lượt gặp vấn đề, có tính sửa lỗi không, phân khúc nào, kỳ nào và số quan sát. Nếu số đo đã trải trên mọi lượt, nhân tiếp tỷ lệ bị ảnh hưởng sẽ làm giảm sai tổng tác động.
2. **Nhóm ca khó có thể tệ đi dù đa số nhanh hơn.** Kiểm tra phân khúc tạo đuôi chậm, tỷ lệ quá hạn, lỗi và bỏ dở trước khi mở rộng; trung bình không thay thế chỉ số bảo vệ cho nhóm bị ảnh hưởng nặng.
3. **Không có mẫu số là thiếu thông tin về tỷ lệ, không phải không có thành công.** Với mẫu số dương và không chốt lượt nào mới có tỷ lệ 0%; khi không có lượt đủ điều kiện phải ghi không tính được và xem lại kỳ/mẫu đo, tránh kết luận sai về hiệu quả.
4. **Đó là bằng chứng tự báo cáo về trải nghiệm, chưa phải quan sát thời lượng.** Hỏi lần gần nhất và các bước cụ thể, đối chiếu nhật ký hoặc dấu thời gian với sự đồng ý phù hợp; giữ riêng nhãn lời kể và số đo để không nâng độ chắc chắn của bằng chứng.
5. **Khi đã đo sau can thiệp với định nghĩa nhất quán và đánh giá chất lượng, mẫu cùng giới hạn rõ ràng.** Muốn quy tác động cho can thiệp còn cần thiết kế so sánh phù hợp. Chỉ báo cáo trên phân khúc, điều kiện và kỳ đã quan sát; mở rộng toàn thị trường cần bằng chứng đại diện bổ sung.
6. **Định giá nguồn lực và quyết định mua là hai câu hỏi khác nhau.** Ngân sách, giá trị của phương án thay thế, niềm tin và chi phí đổi cách làm ảnh hưởng đến lựa chọn. Cần kiểm chứng hành vi trả tiền hoặc lựa chọn thực tế, không lấy phép quy đổi giờ làm giá bán mặc định.

</details>

## Checklist nghiệm thu / rà soát

- [ ] Ghi rõ người chịu tác động, phân khúc, công việc, mốc bắt đầu/kết thúc và kỳ đo.
- [ ] Mỗi thời lượng có đơn vị, số quan sát và mẫu số; chỉ áp dụng tỷ lệ bị ảnh hưởng đúng một lần.
- [ ] Tách thời gian thao tác, chờ đợi và hoàn tất; xử lý các khoảng chồng lấn bằng dòng thời gian thực tế.
- [ ] Phân biệt tổng công sức, phần tăng thêm do trở ngại và phần có thể giảm bằng can thiệp cụ thể.
- [ ] Tách tiền thực trả tránh được khỏi năng lực giải phóng; ghi người trả và khả năng hủy/giảm khoản chi.
- [ ] Chi phí một lần, chi duy trì và phí mới được tính cùng kỳ; không phân bổ rồi trừ lại lần hai.
- [ ] Cơ hội kinh doanh có điều kiện, phần khôi phục, chênh lệch xác suất và giá trị sau chi phục vụ; thiếu dữ kiện được gắn nhãn chưa xác minh.
- [ ] Kiểm tra quan hệ nhân quả, trùng lặp lợi ích và năng lực thực hiện phần công việc tăng thêm trước khi cộng tổng.
- [ ] Nguồn bằng chứng, ngày đo, giả định và giới hạn ngoại suy được ghi; chỉ thu dữ liệu cá nhân cần thiết với sự đồng ý phù hợp.
- [ ] Có chỉ số kết quả, chỉ số bảo vệ, cách ghi ca bỏ dở/thiếu dữ liệu/mẫu số bằng 0 và quy tắc quyết định trước thử nghiệm.

## Kết luận

Một ước lượng hữu ích luôn cho biết người dùng nào chịu tác động, trong kỳ nào, trên mẫu số nào và phần nào còn là giả định. Hãy giữ riêng thời gian thao tác, thời gian chờ, tiền thực trả và cơ hội kỳ vọng; chỉ quy đổi hoặc cộng chúng khi có cơ sở và không trùng lặp.

Định lượng tốt không kết thúc ở một tổng thiệt hại. Nó chỉ ra tổn thất nào có thể tác động, giả định nào đáng kiểm chứng tiếp và chỉ số nào sẽ cho biết sản phẩm có thực sự giúp người dùng đạt kết quả tốt hơn.

## Tài liệu tham khảo

1. [GOV.UK Service Manual — Measuring success](https://www.gov.uk/service-manual/measuring-success). Tra cứu cách xác định thành công của dịch vụ, chọn chỉ số hiệu suất và kết hợp bằng chứng về hành vi người dùng; hữu ích khi chuyển hậu quả thành chỉ số kiểm chứng.
2. [HM Treasury — The Green Book: Appraisal and Evaluation in Central Government](https://www.gov.uk/government/publications/the-green-book-appraisal-and-evaluation-in-central-government). Tra cứu khung thẩm định chi phí, lợi ích, chi phí cơ hội, rủi ro và độ nhạy; áp dụng tư duy phân tích, không lấy đơn giá của bối cảnh công làm đơn giá mặc định cho người dùng sản phẩm.
3. [HM Treasury — The Magenta Book](https://www.gov.uk/government/publications/the-magenta-book). Tra cứu thiết kế đánh giá tác động, lý thuyết thay đổi và đối chứng để phân biệt kết quả đi kèm can thiệp với tác động thực sự do can thiệp tạo ra.
