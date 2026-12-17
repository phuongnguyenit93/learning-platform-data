# Xác định khi nào cần A/B test và khi nào chưa phù hợp

> **Trọng tâm bài học:** Chọn A/B test khi cần ước lượng tác động nhân quả của một thay đổi cụ thể và kết quả có thể làm đổi quyết định sản phẩm. **Nguyên tắc cốt lõi:** Chỉ thử khi các nhánh đều chấp nhận được, phân nhóm và đo lường đáng tin, đủ mẫu và đủ thời gian; lưu lượng lớn không bù được một cửa kiểm tra cốt lõi bị trượt.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt câu hỏi về **vấn đề của người dùng**, **khả năng sử dụng**, **tác động nhân quả** và **độ an toàn khi triển khai**.
- Kiểm tra xem một quyết định có cần A/B test hay chỉ cần nghiên cứu, kiểm thử hoặc sửa lỗi.
- Đánh giá tính khả thi dựa trên đơn vị phân nhóm, chất lượng đo lường, lưu lượng đủ điều kiện và thời gian chờ kết quả.
- Giải thích vì sao “chưa phù hợp với A/B test” không đồng nghĩa với “không cần kiểm chứng”.
- Đề xuất bước tiếp theo có thể thực hiện, thay vì chỉ kết luận làm hoặc không làm thử nghiệm.

A/B test là công cụ để so sánh tác động của các phương án sản phẩm, không phải nghi thức bắt buộc trước mọi quyết định. Một thử nghiệm có thể được triển khai đúng về kỹ thuật nhưng vẫn vô ích nếu trả lời sai câu hỏi, không đủ người tham gia hoặc không thể làm thay đổi quyết định của nhóm.

Trong quản lý sản phẩm, điểm khởi đầu không phải là “có thể thử hai giao diện không?” mà là:

> Chúng ta đang chưa chắc điều gì, bằng chứng nào sẽ giúp chọn hành động và A/B test có tạo ra bằng chứng đó kịp lúc với mức rủi ro chấp nhận được không?

Bài học này giúp người học nhận diện những quyết định phù hợp với A/B test, phát hiện các điều kiện còn thiếu và chọn cách học khác khi chưa nên thử nghiệm.

## 1. A/B test thực sự trả lời câu hỏi nào?

### 1.1. So sánh tác động, không chỉ so sánh hai con số

Trong một A/B test ngẫu nhiên cơ bản:

- **A**, nhóm đối chứng, nhận trải nghiệm đang dùng hoặc một phương án tham chiếu hợp lệ.
- **B**, nhóm can thiệp, nhận thay đổi cần đánh giá.
- Những đơn vị đủ điều kiện được phân nhóm ngẫu nhiên theo thiết kế đã định.
- Kết quả của các nhóm được đo trong cùng bối cảnh thời gian và theo cùng định nghĩa.

Phân nhóm ngẫu nhiên giúp làm cho các khác biệt sẵn có giữa các nhóm được cân bằng **về mặt kỳ vọng**. Nhờ đó, nếu thiết kế và thực thi đáng tin cậy, chênh lệch kết quả có thể được dùng để ước lượng tác động của thay đổi. Điều này không bảo đảm mọi nhóm nhỏ đều cân bằng tuyệt đối và cũng không sửa được lỗi ghi nhận dữ liệu, mất mẫu hay người dùng bị ảnh hưởng chéo giữa các nhóm.

Ví dụ, nhóm sản phẩm muốn biết:

> Với người dùng mới đủ điều kiện, hướng dẫn khởi đầu rút gọn có làm tăng tỷ lệ hoàn thành tác vụ đầu tiên trong bảy ngày so với hướng dẫn hiện tại không?

Đây là câu hỏi về tác động của một thay đổi cụ thể lên một kết quả xác định. Nó phù hợp với logic A/B test hơn câu hỏi rộng “người dùng có thích sản phẩm không?”.

### 1.2. A/B test không tự tìm ra vấn đề cần giải quyết

Nếu nhóm chưa hiểu vì sao người dùng bỏ cuộc, so sánh hai thiết kế đoán mò có thể chỉ tìm ra phương án ít tệ hơn. Ngay cả khi B thắng A, nhóm vẫn chưa biết đã giải quyết đúng nhu cầu quan trọng nhất hay chưa.

Một chuỗi học tập hợp lý có thể là:

```text
Tìm hiểu vấn đề → Hình thành giả thuyết → Kiểm tra khả năng sử dụng
              → Đo tác động bằng thử nghiệm → Theo dõi sau triển khai
```

Đây không phải quy trình tuyến tính cứng nhắc. Kết quả thử nghiệm có thể đưa nhóm quay lại nghiên cứu vấn đề. Điểm quan trọng là chọn phương pháp theo điều chưa biết, thay vì dùng A/B test để thay thế mọi loại nghiên cứu.

### 1.3. Phạm vi kết luận luôn có giới hạn

Một thử nghiệm chỉ cung cấp bằng chứng cho quần thể, cách triển khai, thước đo và khoảng thời gian thực sự được kiểm tra. Kết quả ở người dùng mới không tự áp dụng cho khách hàng lâu năm. Tăng tương tác trong một tuần không tự chứng minh giữ chân tốt hơn sau ba tháng.

Kết quả “không phát hiện khác biệt rõ” cũng không có nghĩa là hai phương án tương đương. Có thể tác động nhỏ, dữ liệu chưa đủ hoặc khoảng bất định vẫn bao gồm cả lợi ích lẫn tổn thất đáng kể. Muốn chứng minh không kém hơn hoặc tương đương cần mục tiêu, biên chấp nhận và thiết kế phù hợp ngay từ đầu.

## 2. Bắt đầu bằng quyết định cần đưa ra

Trước khi yêu cầu triển khai A/B test, người quản lý sản phẩm cần viết được một bản mô tả ngắn gồm sáu phần.

| Thành phần | Câu hỏi phải trả lời | Ví dụ |
|---|---|---|
| Quyết định | Sau khi có bằng chứng, nhóm sẽ làm gì khác đi? | Giữ hướng dẫn hiện tại hay thay bằng bản rút gọn? |
| Đối tượng | Kết quả cần áp dụng cho ai? | Người dùng mới, lần đầu tạo tài khoản, đủ điều kiện tham gia |
| Giả thuyết | Thay đổi tác động qua cơ chế nào? | Giảm bước nhập liệu để người dùng sớm hoàn thành việc có ích |
| Kết quả chính | Thành công đối với người dùng và sản phẩm là gì? | Hoàn thành ít nhất một tác vụ trong bảy ngày |
| Điều phải bảo vệ | Lợi ích nào không được đánh đổi một cách mù quáng? | Không tăng lỗi lưu dữ liệu hoặc yêu cầu hỗ trợ nghiêm trọng |
| Hạn ra quyết định | Khi nào bằng chứng còn hữu ích? | Trước lúc chốt phạm vi ra mắt tiếp theo |

Nếu mọi kết quả có thể xảy ra đều dẫn tới cùng một hành động, cần hỏi lại giá trị của thử nghiệm. Ví dụ, nếu một thay đổi bắt buộc phải triển khai để khắc phục lỗi mất dữ liệu đã được xác nhận, duy trì một nhóm tiếp tục gặp lỗi chỉ để đo mức cải thiện thường không phải lựa chọn hợp lý. Nhóm vẫn cần kiểm thử bản sửa, triển khai có kiểm soát và giám sát.

Ngược lại, một phần bắt buộc có thể đi cùng một phần còn được quyền lựa chọn. Nhóm có thể phải đáp ứng một yêu cầu mới nhưng vẫn cần so sánh hai cách hướng dẫn người dùng hoàn thành yêu cầu đó. Câu hỏi thử nghiệm phải tập trung vào phần thực sự còn có thể quyết định.

## 3. Những dấu hiệu cho thấy A/B test đáng làm

### 3.1. Có bất định nhân quả quan trọng

Nhóm có lý do để tin rằng thay đổi sẽ có tác động, nhưng chưa biết tác động thực tế sẽ theo hướng nào hoặc lớn đến đâu. Dữ liệu quan sát trước đó không giải quyết được bất định này.

Ví dụ, người dùng sử dụng tính năng nhắc việc thường quay lại nhiều hơn. Không thể từ đó kết luận bật nhắc việc sẽ làm tăng giữ chân: những người có nhu cầu mạnh hơn có thể vừa tự bật nhắc việc vừa chủ động quay lại. Một thử nghiệm phù hợp có thể kiểm tra tác động của một cách giới thiệu tính năng, nhưng phải phân biệt tác động của **việc được giới thiệu** với tác động của **việc thực sự sử dụng** tính năng.

### 3.2. Có ít nhất hai phương án đều chấp nhận được

Các nhánh cần đủ an toàn và hợp lý để người dùng có thể nhận chúng trong thời gian thử nghiệm. Nhóm đối chứng không nhất thiết luôn là bản cũ: có thể so sánh hai phương án mới nếu cả hai đều đáp ứng các điều kiện tối thiểu.

Không dùng việc “đang thử nghiệm” để hợp thức hóa một phương án đã biết gây hại, gây hiểu nhầm hoặc không đáp ứng yêu cầu nền tảng của sản phẩm. Rà soát rủi ro, quyền riêng tư và những yêu cầu liên quan phải diễn ra trước khi đưa người dùng vào thử nghiệm.

### 3.3. Có thể phân nhóm và giữ trải nghiệm nhất quán

Ví dụ phù hợp là phân ngẫu nhiên theo tài khoản, lưu kết quả phân nhóm và áp dụng cùng một nhánh khi người đó quay lại. Nếu người dùng liên tục chuyển giữa A và B vì mở ứng dụng trên hai thiết bị, trải nghiệm bị trộn và kết quả khó diễn giải.

Cũng cần chọn đúng đơn vị:

- Sản phẩm cá nhân có thể phù hợp với phân nhóm theo tài khoản.
- Sản phẩm cộng tác có thể cần phân nhóm theo nhóm làm việc hoặc tổ chức.
- Sản phẩm hai phía có thể có tác động lan truyền qua người bán, người mua hoặc nguồn cung dùng chung.

Không mặc định rằng hàng triệu lượt xem tương đương hàng triệu quan sát độc lập. Một người tạo nhiều lượt xem, hoặc nhiều thành viên trong cùng tổ chức, có thể tạo ra các quan sát liên quan nhau.

### 3.4. Có kết quả đo được và có ý nghĩa

Thước đo chính phải liên quan đến giá trị mà nhóm muốn tạo ra. Số lần nhấn nút không luôn đồng nghĩa với người dùng hoàn thành công việc. Một màn hình gây nhầm lẫn có thể làm tăng số lần nhấn mà không tăng kết quả hữu ích.

Nhóm cần biết trước:

- Sự kiện nào được ghi nhận, khi nào được ghi nhận và với định danh nào.
- Ai được tính trong mẫu số.
- Bao lâu sau khi vào thử nghiệm thì một người có đủ thời gian tạo ra kết quả.
- Thước đo nào dùng để chọn phương án và thước đo nào dùng để phát hiện đánh đổi.

### 3.5. Kết quả có thể tới kịp lúc để thay đổi hành động

Nếu cần chốt kế hoạch sau hai tuần nhưng phải chờ ba tháng mới quan sát được kết quả quan trọng, A/B test không thể là bằng chứng duy nhất cho quyết định hai tuần đó. Nhóm có thể chọn phương án thận trọng, thử ở phạm vi nhỏ hơn hoặc trì hoãn quyết định; không nên giả vờ rằng một chỉ số sớm đã trả lời đầy đủ câu hỏi dài hạn.

## 4. Các “cửa kiểm tra” trước khi quyết định thử nghiệm

Không nên cộng điểm để bù trừ mọi tiêu chí. Lưu lượng lớn không bù được rủi ro không chấp nhận được; một giả thuyết hay không bù được dữ liệu sai. Hãy kiểm tra lần lượt các điều kiện cốt lõi.

| Cửa kiểm tra | Dấu hiệu đạt | Nếu chưa đạt |
|---|---|---|
| Có quyết định thật | Xác định được hành động có thể đổi theo kết quả | Làm rõ quyết định và người chịu trách nhiệm |
| Đúng loại câu hỏi | Cần biết thay đổi có gây ra khác biệt về kết quả hay không | Chọn nghiên cứu hoặc kiểm thử phù hợp hơn |
| Phương án chấp nhận được | Các nhánh đáp ứng điều kiện tối thiểu; rủi ro có thể kiểm soát | Sửa thiết kế, giảm phạm vi hoặc không thử |
| Phân nhóm hợp lệ | Đơn vị hợp lý, phân nhóm ổn định, hạn chế ảnh hưởng chéo | Sửa cơ chế phân nhóm hoặc xem xét thiết kế chuyên biệt |
| Đo lường đáng tin | Sự kiện, mẫu số và cửa sổ đo đã được kiểm tra | Hoàn thiện và xác minh đo lường trước |
| Đủ sức phát hiện tác động cần biết | Mức tác động đáng quan tâm phù hợp với cỡ mẫu khả thi | Thu hẹp câu hỏi, chọn tác động lớn hơn hoặc phương pháp khác |
| Kịp hạn và đủ chu kỳ | Có thời gian tuyển mẫu, chờ kết quả và phân tích | Điều chỉnh lịch hoặc không dựa vào thử nghiệm này để chốt |
| Có quy tắc hành động | Biết cách xử lý thắng, thua, đánh đổi và chưa kết luận | Thống nhất nguyên tắc trước khi chạy |

Sơ đồ sau minh họa các nhánh quyết định, không phải một bảng điểm cộng bù trừ:

```mermaid
flowchart TD
    A["Viết quyết định và hạn cần bằng chứng"] --> B{"Cần ước lượng tác động nhân quả?"}
    B -- "Không" --> C["Chọn nghiên cứu, kiểm thử hoặc giám sát phù hợp"]
    B -- "Có" --> D{"Các nhánh đều chấp nhận được?"}
    D -- "Không" --> E["Sửa rủi ro hoặc loại bỏ phương án"]
    D -- "Có" --> F{"Phân nhóm và đo lường đáng tin?"}
    F -- "Không" --> G["Sửa đơn vị phân nhóm và xác minh dữ liệu"]
    F -- "Có" --> H{"Đủ mẫu, cửa sổ đo và thời gian phân tích?"}
    H -- "Không" --> I["Đổi lịch hoặc chọn bằng chứng thay thế"]
    H -- "Có" --> J["Chốt quy tắc hành động và kế hoạch phân tích"]
    J --> K["Thiết kế A/B test có giám sát và điều kiện dừng"]
    E --> L["Ghi điều kiện cần đạt để xem xét lại"]
    G --> L
    I --> L
    L --> A
```

Một bản quyết định tốt ghi rõ **cửa nào chưa đạt**, **vì sao**, **ai khắc phục** và **khi nào xem xét lại**. “Chưa thử được” mà không có bước tiếp theo sẽ dễ trở thành trì hoãn vô hạn.

## 5. Kiểm tra lưu lượng và thời gian: tránh thử nghiệm không thể trả lời

### 5.1. Lưu lượng cần xét là lưu lượng đủ điều kiện

Không dùng tổng số người dùng của sản phẩm để đánh giá cỡ mẫu. Nếu thay đổi chỉ dành cho người mới ở một nền tảng, một thị trường hoặc một bước trong hành trình, chỉ những người thuộc phạm vi đó mới có thể tham gia.

Cần phân biệt:

- **Người dùng duy nhất** với số phiên hoặc số sự kiện.
- **Người đủ điều kiện** với người đã được tiếp cận thay đổi theo định nghĩa thiết kế.
- **Đơn vị phân nhóm** với đơn vị ghi nhận sự kiện.
- **Số mẫu đã tuyển** với số mẫu đã có đủ thời gian quan sát kết quả.

Tránh chọn mẫu dựa vào một hành động có thể bị chính thay đổi tác động. Chẳng hạn, nếu B làm thay đổi khả năng mở màn hình hướng dẫn, chỉ so sánh những người đã mở màn hình ở hai nhóm có thể tạo ra hai tập người dùng khác nhau. Tiêu chí đưa vào phân tích phải được xác định cẩn thận; không tự lọc bỏ người “không tương tác” sau khi phân nhóm để làm kết quả đẹp hơn.

### 5.2. Tác động nhỏ thường cần nhiều dữ liệu hơn

**Mức tác động tối thiểu cần phát hiện**, thường gọi là MDE, là mức chênh lệch mà thiết kế muốn có khả năng phát hiện với xác suất phát hiện tác động thật (**power**) và ngưỡng sai lầm loại I đã chọn. Sai lầm loại I là kết luận có khác biệt khi thực tế không có. MDE không nhất thiết trùng với mức cải thiện nhỏ nhất có giá trị kinh doanh; cả hai cần được làm rõ để tránh lập kế hoạch cho một thử nghiệm không phục vụ quyết định.

Ví dụ:

- Tỷ lệ nền là 10%.
- Tăng lên 12% nghĩa là tăng **2 điểm phần trăm**.
- Cùng thay đổi đó tương đương tăng **20% tương đối** so với mức nền 10%.

Không viết “tăng 2%” nếu chưa nói rõ đang dùng cách nào. Nhầm hai cách diễn đạt có thể làm nhóm đánh giá sai đáng kể yêu cầu về mẫu.

Với nhiều thiết kế cơ bản, muốn phát hiện tác động chỉ bằng một nửa thường cần cỡ mẫu xấp xỉ gấp bốn, khi các giả định khác giữ nguyên. Đây là quan hệ định hướng để hiểu chi phí của độ nhạy, không thay thế việc tính cỡ mẫu theo thước đo và thiết kế thực tế.

### 5.3. Ví dụ tính khả thi bằng kế hoạch giả định

Các con số dưới đây là **giả định học tập**, không phải dữ liệu của một sản phẩm thật hay kết quả tính cỡ mẫu dùng chung.

Nhóm sản phẩm SổViệc đã có một kế hoạch thử nghiệm sơ bộ:

| Thông số | Giá trị giả định |
|---|---|
| Thay đổi | Hướng dẫn khởi đầu rút gọn |
| Đơn vị phân nhóm | Tài khoản mới |
| Phân bổ | 50% A, 50% B |
| Người đủ điều kiện mới mỗi ngày | 800 tài khoản duy nhất |
| Tỷ lệ kết quả chính ở A để lập kế hoạch | 10% |
| Mức cải thiện muốn phát hiện | 2 điểm phần trăm |
| Cỡ mẫu tạm dùng trong kế hoạch | 4.000 tài khoản mỗi nhánh |
| Cửa sổ đo kết quả chính | Bảy ngày kể từ lúc tài khoản vào thử nghiệm |
| Hạn cần ra quyết định | 14 ngày sau lúc bắt đầu |

Giả sử toàn bộ 800 tài khoản/ngày đều được đưa vào thử nghiệm, không có thất thoát và lưu lượng đều:

```text
Tổng mẫu cần tuyển = 4.000 × 2 = 8.000 tài khoản
Thời gian tuyển tối thiểu theo lưu lượng = 8.000 / 800 = 10 ngày
```

Mười ngày chưa phải thời điểm có đủ kết quả bảy ngày cho mọi tài khoản. Người vào cuối giai đoạn tuyển mẫu vẫn cần cửa sổ quan sát đầy đủ. Trong cách tính theo ngày đơn giản này, kế hoạch cần khoảng 10 ngày tuyển và thêm bảy ngày chờ nhóm cuối: khoảng 17 ngày, chưa kể xác minh và phân tích dữ liệu.

Nếu nhóm chủ động tuyển trong 14 ngày để bao phủ hai tuần đầy đủ, lịch tương ứng là khoảng **21 ngày**, vẫn chưa kể thời gian xử lý. Đó chỉ là một lựa chọn lịch cho ví dụ, không phải quy định rằng mọi thử nghiệm đều phải chạy hai tuần.

**Kết luận:** A/B test này không cung cấp đầy đủ kết quả bảy ngày đúng hạn ngày thứ 14 theo kế hoạch trên. Nhóm phải thay đổi lịch quyết định, phạm vi câu hỏi hoặc cách thu thập bằng chứng. Không nên giải quyết bằng cách bỏ kết quả của những người vào muộn hay rút cửa sổ đo sau khi thấy dữ liệu.

Trong thực tế còn phải kiểm tra cỡ mẫu 4.000 có đúng với thiết kế hay không, khả năng suy giảm lưu lượng, chu kỳ sử dụng, độ trễ dữ liệu và ảnh hưởng giữa các tài khoản. Nếu phân nhóm theo tổ chức thay vì tài khoản, không được lấy nguyên phép tính tài khoản này để kết luận tính khả thi.

### 5.4. Không có một thời lượng chuẩn cho mọi A/B test

Thời lượng cần phục vụ đồng thời:

1. Cỡ mẫu và độ nhạy cần thiết.
2. Chu kỳ hành vi liên quan, chẳng hạn ngày làm việc và cuối tuần.
3. Thời gian để kết quả chính xuất hiện.
4. Nguy cơ tác động mới lạ hoặc giai đoạn người dùng làm quen.
5. Hạn quyết định và rủi ro tiếp tục để người dùng tiếp xúc với thay đổi.

Chạm đủ một con số mẫu không có nghĩa đã giải quyết được mọi yếu tố thời gian. Ngược lại, chạy rất lâu cũng không tự sửa được thiết kế sai.

## 6. Khi nào chưa nên dùng A/B test?

### 6.1. Chưa hiểu vấn đề, khách hàng hoặc nhu cầu

**Dấu hiệu:** nhóm đang hỏi “nên phục vụ ai?”, “công việc nào chưa được giải quyết?” hoặc “vì sao người dùng bỏ đi?” nhưng chưa có giả thuyết đủ rõ.

**Làm trước:** phỏng vấn, quan sát công việc thực tế, phân tích phản hồi hỗ trợ và hành trình sử dụng. Dùng dữ liệu để hình thành các lời giải thích có thể kiểm chứng.

**Khi xem xét lại:** đã xác định một vấn đề đáng giải quyết và có các phương án cụ thể cần so sánh tác động.

### 6.2. Thiết kế còn lỗi sử dụng rõ ràng

**Dấu hiệu:** người dùng không tìm được nút tiếp tục, không hiểu nhãn hoặc không hoàn thành được tác vụ cơ bản trong kiểm thử.

**Làm trước:** kiểm thử khả năng sử dụng trên nguyên mẫu, kiểm tra khả năng tiếp cận và sửa các lỗi đã quan sát được. Đừng tốn nhiều tuần đo xem một giao diện có vấn đề rõ ràng có làm giảm chuyển đổi hay không.

**Khi xem xét lại:** cả hai phương án đều dùng được, nhưng chưa biết phương án nào cải thiện kết quả ở quy mô thực.

### 6.3. Dữ liệu chưa đáng tin

**Dấu hiệu:** sự kiện bị ghi trùng, định danh đổi qua phiên, thiếu dữ liệu ở một nền tảng hoặc mẫu số không thống nhất giữa hai nhánh.

**Làm trước:** xác minh luồng sự kiện, đối soát dữ liệu và kiểm tra phân nhóm. Một phép kiểm tra A/A, trong đó hai nhóm nhận cùng trải nghiệm, có thể giúp phát hiện một số vấn đề của hệ thống thử nghiệm. Nó không chứng minh toàn bộ đo lường và mọi thiết kế A/B sau đó đều đúng.

**Khi xem xét lại:** có thể giải thích được người nào được tính, dữ liệu đến từ đâu và vì sao số liệu phản ánh đúng hành vi cần đo.

### 6.4. Lưu lượng thấp so với tác động cần biết

**Dấu hiệu:** chỉ có ít khách hàng đủ điều kiện hoặc kết quả quan trọng rất hiếm; để đạt cỡ mẫu phải chờ lâu hơn vòng đời quyết định.

**Làm trước:** nghiên cứu sâu khách hàng, thử nguyên mẫu, chạy chương trình thí điểm hoặc thử thay đổi có cơ chế tác động rõ và đủ lớn. Dùng bằng chứng này với giới hạn phù hợp, không gọi một vài phản hồi tích cực là chứng minh hiệu quả nhân quả.

**Khi xem xét lại:** có lưu lượng phù hợp, câu hỏi đo được hơn hoặc thiết kế thử nghiệm khác được người có chuyên môn thẩm định.

### 6.5. Các nhóm ảnh hưởng mạnh đến nhau

**Dấu hiệu:** thành viên A và B cùng sửa một tài liệu, người bán thay đổi giá cho mọi người mua, hoặc thay đổi nguồn cung ở một nhóm làm đổi trải nghiệm của nhóm khác.

**Làm trước:** xác định đường ảnh hưởng chéo và xem xét phân nhóm theo cụm như nhóm làm việc, tổ chức hoặc khu vực. Khi cần thiết có thể xem xét thiết kế theo thời gian, nhưng phải xử lý chu kỳ thời gian và tác động còn lưu lại từ giai đoạn trước.

**Khi xem xét lại:** có thiết kế phù hợp với cơ chế tương tác và phương pháp phân tích tương ứng. Phân theo cụm thường làm thay đổi yêu cầu cỡ mẫu; không thể giả định mỗi người trong cụm là một quan sát độc lập.

### 6.6. Có rủi ro không thể chấp nhận hoặc khó đảo ngược

**Dấu hiệu:** một nhánh có thể làm mất dữ liệu, gây hiểu lầm nghiêm trọng, làm lộ thông tin hoặc tạo hậu quả không thể khôi phục chỉ bằng cách tắt tính năng.

**Làm trước:** loại bỏ rủi ro, kiểm thử trong môi trường phù hợp và hoàn thiện cơ chế bảo vệ. Nếu không thể đưa rủi ro về mức chấp nhận được thì không thử trên người dùng.

**Khi xem xét lại:** các phương án đủ điều kiện để triển khai, đã có giới hạn phạm vi, giám sát và phương án dừng hoặc khôi phục phù hợp.

### 6.7. Quyết định không cần bằng chứng so sánh đó

**Dấu hiệu:** nhóm đã có bằng chứng chắc chắn về lỗi cần sửa; chỉ có một phương án khả thi; hoặc quyết định không thay đổi bất kể kết quả ra sao.

**Làm trước:** làm rõ ràng buộc, kiểm thử phương án được chọn và theo dõi sau triển khai. Nếu thử nghiệm chỉ để làm đẹp báo cáo hoặc xác nhận điều lãnh đạo đã quyết định, hãy nói rõ rằng nó không có vai trò thực sự trong quyết định.

**Khi xem xét lại:** còn một lựa chọn có ý nghĩa mà kết quả thử nghiệm có thể tác động.

### 6.8. Cần hiểu tác động dài hạn nhưng chỉ có thời gian đo ngắn hạn

**Dấu hiệu:** mục tiêu là giữ chân, tin cậy hoặc giá trị dài hạn, nhưng nhóm chỉ đo lượt nhấn trong vài ngày.

**Làm trước:** tìm bằng chứng về mối liên hệ giữa chỉ số sớm và kết quả dài hạn, thiết kế theo dõi lâu hơn hoặc giới hạn kết luận. Một chỉ số đại diện có thể hỗ trợ quyết định, nhưng không tự trở thành bằng chứng đầy đủ cho mục tiêu dài hạn.

**Khi xem xét lại:** lịch đo và phạm vi kết luận phù hợp với tác động cần biết. Có thể cân nhắc giữ một nhóm đối chứng dài hạn nếu điều đó phù hợp với rủi ro và vận hành.

## 7. Chọn phương pháp khác theo điều cần học

| Điều đang chưa biết | Cách tiếp cận thường phù hợp hơn trước tiên | Bằng chứng này chưa tự cho biết điều gì? |
|---|---|---|
| Người dùng gặp vấn đề gì và trong hoàn cảnh nào? | Phỏng vấn, quan sát, phân tích yêu cầu hỗ trợ | Mức tăng của một chỉ số nếu triển khai giải pháp |
| Người dùng có hiểu và hoàn thành tác vụ với thiết kế không? | Kiểm thử khả năng sử dụng trên nguyên mẫu hoặc sản phẩm | Tác động trung bình ở toàn bộ khách hàng |
| Có tín hiệu quan tâm tới ý tưởng mới không? | Trang giới thiệu, danh sách chờ, thử nghiệm thông điệp minh bạch | Hành vi sử dụng lặp lại hoặc sẵn sàng chi trả thực tế |
| Quy trình mới có vận hành được không? | Thí điểm có giới hạn, dịch vụ thủ công hỗ trợ | Tác động nhân quả có thể khái quát cho toàn bộ sản phẩm |
| Bản thay đổi có gây lỗi kỹ thuật khi tăng tải không? | Kiểm thử kỹ thuật, triển khai theo giai đoạn, giám sát | Lợi ích sản phẩm so với một nhóm đối chứng hợp lệ |
| Các nhóm khách hàng có hành vi khác nhau không? | Phân tích mô tả và dữ liệu theo nhóm khách hàng | Nguyên nhân của chênh lệch quan sát được |
| Một thay đổi cụ thể có cải thiện kết quả không? | A/B test ngẫu nhiên khi các điều kiện đáp ứng | Vì sao từng người hành xử như vậy, nếu thiếu nghiên cứu bổ sung |

Một thử nghiệm “cửa giả” chỉ ghi nhận sự quan tâm, chẳng hạn người dùng nhấn xem một tính năng chưa có, không nên đánh lừa họ rằng sản phẩm đã cung cấp được điều đó. Cần thiết kế thông báo rõ ràng và tránh thu thập thông tin không cần thiết. Tín hiệu nhấn xem cũng không bằng bằng chứng sử dụng hoặc trả tiền.

Khi không thể phân nhóm ngẫu nhiên, có thể xem xét các phương pháp phân tích nhân quả khác với hỗ trợ chuyên môn. Chúng có những giả định riêng. Không đổi tên một biểu đồ trước–sau thành A/B test để tạo cảm giác chắc chắn hơn.

## 8. Phân biệt A/B test, thí điểm và triển khai dần

Ba cách làm này có thể kết hợp nhưng không thay thế lẫn nhau.

### A/B test

Mục đích chính là **ước lượng chênh lệch tác động** giữa các phương án bằng một thiết kế so sánh hợp lệ. Có phân nhóm, thước đo và quy tắc phân tích tương ứng.

### Thí điểm

Mục đích thường là **học cách vận hành và phát hiện vấn đề** trong một phạm vi giới hạn. Nhóm có thể chọn vài khách hàng sẵn sàng hợp tác, hỗ trợ họ sát hơn bình thường và điều chỉnh liên tục. Điều này hữu ích, nhưng kết quả có thể chịu ảnh hưởng của cách chọn khách hàng và mức hỗ trợ đặc biệt.

### Triển khai dần

Mục đích chính thường là **giảm rủi ro triển khai**: bắt đầu ở phạm vi nhỏ, theo dõi lỗi rồi tăng dần. Nếu người vào giai đoạn đầu khác người vào giai đoạn sau, hoặc không có đối chứng đồng thời phù hợp, so sánh giữa các giai đoạn không tự chứng minh tác động của tính năng.

Ví dụ, nhóm có thể vừa thử nghiệm ngẫu nhiên vừa tăng dần tỷ lệ người đủ điều kiện được đưa vào thử nghiệm. Khi đó cần giữ cơ chế phân nhóm đúng, ghi lại các giai đoạn và xác định trước cách phân tích. Tăng phạm vi tiếp cận không có nghĩa được thay đổi tùy ý thiết kế mà không đánh giá hậu quả.

## 9. Giá trị thông tin và chi phí của việc chờ

Một thử nghiệm chỉ đáng làm khi bằng chứng có khả năng cải thiện quyết định đủ để xứng với chi phí và thời gian bỏ ra.

Có thể lập luận bằng bốn câu hỏi:

1. **Khả năng đổi quyết định:** nếu B tốt, kém hoặc chưa rõ, nhóm sẽ làm gì?
2. **Quy mô hậu quả:** quyết định sai ảnh hưởng bao nhiêu người, nguồn lực và kết quả quan trọng?
3. **Chi phí thu thập bằng chứng:** cần bao nhiêu công xây dựng, đo lường, phân tích và vận hành?
4. **Chi phí trì hoãn:** trong khi chờ, người dùng bỏ lỡ lợi ích gì và nhóm bỏ lỡ cơ hội nào?

Không cần gán những con số chính xác giả tạo cho mọi yếu tố. Một bản so sánh định tính rõ ràng cũng có giá trị.

| Tình huống | Hướng xử lý hợp lý |
|---|---|
| Thay đổi nhỏ, dễ đảo ngược, tác động dự kiến rất thấp, chi phí thử lớn | Có thể triển khai có kiểm soát và giám sát thay vì A/B test dài ngày |
| Thay đổi ảnh hưởng nhiều người, hai phương án đều khả thi, bất định lớn | Đầu tư thiết kế thử nghiệm đáng tin cậy |
| Quyết định khó đảo ngược nhưng không đủ điều kiện thử nghiệm | Tăng bằng chứng bằng nhiều phương pháp; không coi thiếu A/B test là lý do quyết định vội |
| Chưa biết vấn đề có đáng giải quyết không | Giảm bất định về vấn đề trước khi xây hai phiên bản hoàn chỉnh |

**Không thử nghiệm** không có nghĩa là **không chịu trách nhiệm về bằng chứng**. Khi chọn triển khai dựa trên phán đoán, cần ghi lại giả định, giới hạn phạm vi và cách theo dõi để có thể điều chỉnh.

## 10. Mẫu bản đề nghị có hoặc chưa A/B test

Người quản lý sản phẩm có thể dùng mẫu sau trong trao đổi với thiết kế, kỹ thuật, phân tích dữ liệu và người chịu trách nhiệm quyết định.

```text
QUYẾT ĐỊNH CẦN ĐƯA RA
- Hành động cần chọn:
- Người chịu trách nhiệm quyết định:
- Hạn cần có bằng chứng:

ĐIỀU CHƯA BIẾT
- Vấn đề người dùng đã có bằng chứng:
- Giả thuyết về thay đổi:
- Vì sao cần hoặc không cần ước lượng tác động nhân quả:

ĐIỀU KIỆN THỬ NGHIỆM
- Đối tượng và điều kiện tham gia:
- A và B:
- Đơn vị phân nhóm; cách giữ nhánh ổn định:
- Nguy cơ ảnh hưởng chéo:
- Thước đo chính; mẫu số; cửa sổ đo:
- Chỉ số bảo vệ và ngưỡng cần hành động:
- Chất lượng đo lường đã xác minh:
- Mức tác động có ý nghĩa cho quyết định:
- Cỡ mẫu và các giả định lập kế hoạch:
- Lưu lượng đủ điều kiện:
- Lịch tuyển mẫu, chờ kết quả và phân tích:

KHUYẾN NGHỊ
- Làm A/B test / chưa làm / không cần A/B test cho quyết định này:
- Lý do chính:
- Bằng chứng hoặc công việc cần thực hiện thay thế:
- Điều kiện để xem xét lại:
- Cách xử lý khi B tốt, kém, có đánh đổi hoặc chưa thể kết luận:
```

Mẫu này là công cụ thảo luận, không phải thủ tục giấy tờ. Nếu không thể điền một mục quan trọng, đó là dấu hiệu cần giảm bất định trước khi triển khai thử nghiệm.

## Sản phẩm mẫu: bản quyết định thử nghiệm SổViệc

### Kịch bản và dữ kiện đầu vào

Đây là ca giả định đầu-cuối về **quyết định có nên chạy A/B test**, không phải báo cáo một thử nghiệm đã chạy. Giữ nguyên dữ kiện lập kế hoạch ở mục 5.3: 800 tài khoản mới đủ điều kiện/ngày, chia 50/50, tạm cần 4.000 tài khoản mỗi nhánh, kết quả bảy ngày và hạn quyết định sau 14 ngày. Mức nền 10% và MDE 2 điểm phần trăm là giả định lập kế hoạch; cỡ mẫu 4.000 mỗi nhánh vẫn phải được chuyên viên phân tích thẩm định.

Giả định bổ sung riêng cho bài mẫu: nghiên cứu trước đó đã chỉ ra phần nhập liệu không cần thiết làm chậm người mới; A và B đều qua kiểm thử sử dụng cơ bản, không có lỗi mất dữ liệu đã biết. Tuy nhiên, nhóm chưa xác nhận xong tính đúng đắn của sự kiện và cỡ mẫu. Người quản lý sản phẩm cần quyết định có dùng kết quả A/B làm căn cứ chốt đợt ra mắt ở ngày 14 hay không.

### Sản phẩm đầu ra: bản ghi quyết định đã điền

| Trường | Nội dung quyết định |
|---|---|
| Chủ quyết định | Người quản lý sản phẩm; chuyên viên phân tích xác nhận mẫu và đo lường, kỹ thuật xác nhận phân nhóm và khôi phục |
| Hành động còn mở | Giữ A là hướng dẫn hiện tại hoặc đưa B là hướng dẫn rút gọn vào kế hoạch triển khai rộng |
| Giả thuyết | Giảm nhập liệu không cần thiết giúp nhiều tài khoản mới hoàn thành một tác vụ có ích hơn trong bảy ngày |
| Quần thể và đơn vị | Tài khoản mới đủ điều kiện xác định trước phân nhóm; phân ngẫu nhiên ổn định theo tài khoản, không theo phiên hoặc thiết bị |
| Kết quả chính dự kiến | Số tài khoản hoàn thành ít nhất một tác vụ trong bảy ngày từ lúc vào thử nghiệm / số tài khoản đủ điều kiện đã được phân nhóm và có đầy đủ cửa sổ quan sát; mỗi tài khoản tính một lần |
| Điều phải bảo vệ | Không chấp nhận sự cố mất dữ liệu; cần thống nhất quy tắc giám sát lỗi lưu và yêu cầu hỗ trợ trước khi cho phép chạy |
| Kiểm tra lịch | 8.000 / 800 = 10 ngày tuyển; cộng bảy ngày cho nhóm cuối thành khoảng 17 ngày, chưa kể xác minh và phân tích; không kịp hạn ngày 14 |
| Kết luận hiện tại | **Chưa chạy theo kế hoạch này để chốt ở ngày 14.** Thời gian không đạt; đo lường và cỡ mẫu chưa được xác nhận |
| Việc thay thế ngay | Kỹ thuật đối soát phân nhóm và sự kiện; chuyên viên phân tích thẩm định mẫu; người quản lý sản phẩm thương lượng lại hạn. Nếu hạn 14 ngày cố định, giữ A làm mặc định, chỉ dùng kiểm thử nguyên mẫu B để học thêm và không tuyên bố tác động nhân quả |
| Điều kiện xem xét lại | Các cửa an toàn, phân nhóm, đo lường và mẫu đều đạt; lịch mới bao gồm tuyển mẫu, cửa sổ kết quả, chu kỳ hành vi cần quan sát và thời gian xử lý dữ liệu |
| Giới hạn kết luận | Chưa có kết quả A/B nên chưa thể nói B tốt hơn, kém hơn hoặc tương đương A |

Quy tắc xử lý dưới đây đi kèm bản ghi để nhóm không ngầm coi “lùi lịch” là đã được phép chạy:

| Điều kiện kiểm chứng | Quyết định / hành động | Người chịu trách nhiệm |
|---|---|---|
| Hạn vẫn là ngày 14 | Không lấy A/B với kết quả bảy ngày này làm điều kiện chốt; dùng phương án giữ A và học thêm đã nêu | Người quản lý sản phẩm |
| Hạn được dời nhưng mẫu hoặc dữ liệu chưa đạt | Chưa mở thử nghiệm; sửa đúng cửa đang trượt rồi thẩm định lại | Chuyên viên phân tích và kỹ thuật |
| Hạn được dời đủ lâu, mọi cửa đều đạt | Có thể lập và duyệt kế hoạch A/B chi tiết; chốt ngưỡng bảo vệ và quy tắc hành động trước phân nhóm | Người quản lý sản phẩm phối hợp phân tích và kỹ thuật |
| Có bằng chứng mất dữ liệu hoặc rủi ro không thể chấp nhận | Không đưa phương án có hại vào thử; sửa lỗi và kiểm thử hồi quy trước | Kỹ thuật và chủ quyết định |

### Vì sao chọn thiết kế và xử lý ngoại lệ

1. **Đếm theo tài khoản, giữ nhánh ổn định:** một người dùng quay lại trên hai thiết bị không tạo hai quan sát độc lập và không được thấy hai hướng dẫn khác nhau.
2. **Giữ cửa sổ bảy ngày:** nhóm vào cuối kỳ vẫn cần đủ thời gian tạo kết quả. Việc tính thời điểm ra quyết định theo cả tuyển mẫu lẫn chờ kết quả tránh kết luận vội từ những tài khoản vào sớm.
3. **Tách chưa khả thi khỏi kết quả sản phẩm:** trượt lịch không chứng minh B không hiệu quả. Bản ghi chỉ kết luận kế hoạch bằng chứng hiện tại không phục vụ hạn ra quyết định.
4. **Không cộng điểm bù rủi ro:** dù mẫu lớn và có thể dời hạn, đo lường chưa đúng hoặc một nhánh gây mất dữ liệu vẫn chặn thử nghiệm.

**Nhánh biên về lưu lượng:** nếu dự báo giảm còn 400 tài khoản đủ điều kiện/ngày trước khi chạy, kế hoạch tạm cần 8.000 / 400 = 20 ngày tuyển và khoảng 27 ngày gồm chờ kết quả, chưa kể phân tích. Chuyên viên phân tích cập nhật tính khả thi, người quản lý sản phẩm xét lại hạn; không tự tăng cửa sổ tuyển sau khi nhìn kết quả thuận lợi hoặc bỏ người vào muộn. Nếu dữ liệu đối soát sai, quay về sửa đo lường thay vì chọn “nhánh thắng”.

## Lỗi thường gặp và cách sửa

### Lỗi 1. “Cứ có dữ liệu là cần A/B test”

**Biểu hiện:** có bảng theo dõi hoặc nhiều lượt truy cập là yêu cầu xây hai phiên bản, dù chưa viết được câu hỏi cần trả lời.

**Nguyên nhân / hệ quả:** nhầm có dữ liệu với có câu hỏi nhân quả; nhóm có thể tốn công thử nghiệm nhưng vẫn không biết vấn đề của người dùng là gì.

**Cách sửa:** viết điều chưa biết và hành động phụ thuộc vào câu trả lời. Sai: “Có nhiều người rời trang nên hãy A/B ngay”. Đúng: “Chưa biết họ rời vì thiếu thông tin hay khó thao tác; quan sát tác vụ trước rồi mới so sánh giải pháp”.

### Lỗi 2. “A/B test sẽ cho biết phương án tốt nhất”

**Biểu hiện:** B thắng A trong một phân khúc ngắn hạn được báo cáo thành “B là thiết kế tốt nhất cho mọi khách hàng”.

**Nguyên nhân / hệ quả:** thử nghiệm chỉ so sánh các phương án đã đưa vào trong phạm vi đã đo; kết luận vượt quần thể, thời gian hoặc thước đo dễ dẫn đến triển khai sai.

**Cách sửa:** ghi rõ B tốt hơn A về kết quả nào, ở ai, trong thời gian nào và với mức bất định nào. Không suy ra B tốt hơn mọi phương án chưa kiểm tra hoặc tốt cho khách hàng lâu năm chỉ từ mẫu người mới.

### Lỗi 3. “Đạt ý nghĩa thống kê thì phải triển khai”

**Biểu hiện:** quyết định triển khai chỉ dựa vào một ngưỡng thống kê, không xét mức tăng và tổn thất đi kèm.

**Nguyên nhân / hệ quả:** một khác biệt có thể được ước lượng rõ nhưng quá nhỏ để bù chi phí, hoặc làm xấu lỗi, giữ chân, khả năng tiếp cận và trải nghiệm.

**Cách sửa:** thống nhất trước mức tác động đáng quan tâm và điều phải bảo vệ; khi đọc kết quả, xét độ lớn tác động, độ bất định và đánh đổi. Sai: “Khác biệt rõ là triển khai”. Đúng: “Chỉ triển khai khi lợi ích đủ đáng và các điều kiện bảo vệ đã thỏa”.

### Lỗi 4. “Chưa có ý nghĩa thì cứ chạy đến lúc có”

**Biểu hiện:** liên tục nhìn kết quả rồi dừng ở lần thuận lợi, tùy ý kéo dài hoặc đổi thước đo khi kết quả chưa đẹp.

**Nguyên nhân / hệ quả:** với thiết kế cố định thông thường, cách theo dõi và dừng theo kết quả như vậy có thể làm sai lệch kết luận. Nếu cần theo dõi tuần tự, thiết kế và cách diễn giải phải xử lý việc đó.

**Cách sửa:** chốt kế hoạch phân tích và dừng trước khi chạy; dùng phương pháp tuần tự phù hợp khi có chủ đích thay vì áp dụng cách đọc của thiết kế cố định. Theo dõi an toàn vẫn phải diễn ra: dừng vì sự cố theo quy tắc bảo vệ không phải tuyên bố B thắng từ một lần nhìn thuận lợi.

### Lỗi 5. “Hai nhóm tự chọn tính năng là A/B”

**Biểu hiện:** so sánh người tự dùng tính năng với người không dùng rồi gán chênh lệch giữ chân cho tính năng.

**Nguyên nhân / hệ quả:** người tự dùng có thể có nhu cầu mạnh hơn từ trước; phép so sánh chịu sai lệch lựa chọn và không có lợi thế nhân quả của phân nhóm ngẫu nhiên.

**Cách sửa:** dùng dữ liệu quan sát để hình thành giả thuyết. Nếu cần kết luận nhân quả và đủ điều kiện, thiết kế phân ngẫu nhiên cách giới thiệu tính năng; phân biệt tác động của việc được giới thiệu với tác động của việc thực sự sử dụng.

### Lỗi 6. “Làm trước–sau nhanh hơn nên cũng tương đương”

**Biểu hiện:** so tỷ lệ tháng trước với tháng sau triển khai rồi gọi chênh lệch là kết quả A/B.

**Nguyên nhân / hệ quả:** chiến dịch quảng bá, mùa vụ hoặc tập người dùng thay đổi có thể giải thích chênh lệch; thiếu đối chứng đồng thời phù hợp khiến không tách được tác động của tính năng.

**Cách sửa:** ghi đây là bằng chứng quan sát với giới hạn tương ứng. Nếu cần ước lượng nhân quả, cân nhắc đối chứng ngẫu nhiên hợp lệ hoặc phương pháp nhân quả khác được thẩm định, không chỉ đổi tên biểu đồ trước–sau.

### Lỗi 7. “Chia nhỏ đến khi tìm được nhóm thắng”

**Biểu hiện:** xem nhiều phân khúc và thước đo sau khi có dữ liệu, rồi chỉ báo cáo một nhóm có tín hiệu tích cực.

**Nguyên nhân / hệ quả:** thử nhiều phép so sánh dễ tìm ra tín hiệu ngẫu nhiên; kể lại như giả thuyết có từ đầu sẽ làm người ra quyết định quá tự tin.

**Cách sửa:** ghi trước phân tích chính và cách xử lý nhiều phép so sánh khi cần; gắn nhãn kết quả phát hiện thêm là khám phá. Dùng chúng để tạo giả thuyết kiểm chứng tiếp, không coi là bằng chứng xác nhận đã được hoạch định.

## Bài thực hành

Năm tình huống dưới đây độc lập và dùng dữ kiện giả định, theo mức cơ bản → lựa chọn thử nghiệm → ngoại lệ an toàn → thiết kế và tính khả thi. Không cộng dồn lưu lượng hoặc kết quả giữa các tình huống.

### Bài 1. Làm rõ phản hồi “sản phẩm quá phức tạp”

Nhóm nhận được vài phản hồi chung rằng sản phẩm khó dùng nhưng chưa biết khó ở công việc nào. Một thành viên đề nghị xây hai trang chủ mới rồi chọn trang có nhiều lượt nhấn hơn.

**Đầu ra:** viết một đoạn khuyến nghị nêu loại bất định chính, phương pháp học trước khi xây hai phương án và hai câu hỏi nghiên cứu cụ thể. Giải thích vì sao lượt nhấn chưa đủ phản ánh thành công.

### Bài 2. Biểu mẫu tạo dự án

Một sản phẩm quản lý công việc đã xác nhận qua quan sát rằng người dùng mới bị chậm ở bước nhập thông tin không cần thiết. Cả hai phương án biểu mẫu đều đã qua kiểm thử sử dụng cơ bản. Nhóm có thể phân ngẫu nhiên ổn định theo tài khoản, đã kiểm tra sự kiện và mẫu số. Kế hoạch mẫu đã được người phân tích xác nhận là khả thi trong lịch cho phép; nhóm còn đủ thời gian chờ kết quả. Hai phương án đều đáp ứng điều kiện an toàn và yêu cầu nền tảng.

Quyết định đang mở là giữ biểu mẫu hiện tại hay dùng bản rút gọn. Kết quả chính là tỷ lệ hoàn thành một tác vụ có ích trong bảy ngày, không chỉ là gửi biểu mẫu. Nhóm theo dõi thêm lỗi tạo dự án và yêu cầu hỗ trợ.

**Đầu ra:** kết luận có nên dùng A/B test không, giải thích bằng các cửa đã đạt và nêu hai điều cần chốt trước khi bắt đầu.

### Bài 3. Lỗi xóa bản nháp

Một lỗi đã được tái hiện làm mất bản nháp trong một thao tác xác định. Kỹ thuật đã chuẩn bị bản sửa. Có đề nghị giữ lại 10% người dùng ở bản lỗi để chứng minh mức giảm khiếu nại.

**Đầu ra:** quyết định có duy trì đối chứng như vậy không, nêu lý do và lập danh sách ít nhất ba việc kiểm chứng bản sửa hoặc giám sát triển khai vẫn phải làm.

### Bài 4. Mười tám khách hàng doanh nghiệp

Nhóm muốn đổi luồng cộng tác cho 18 tổ chức khách hàng. Các thành viên trong mỗi tổ chức thường làm việc cùng nhau. Đề xuất hiện tại là chia ngẫu nhiên từng thành viên rồi lấy hàng nghìn lượt thao tác làm hàng nghìn quan sát độc lập. Nhóm muốn kết luận sau một tuần nhưng chưa ước lượng cỡ mẫu ở cấp tổ chức và chưa biết thước đo nào phản ánh thành công của luồng mới.

**Đầu ra:** chỉ ra các cửa chưa đạt; chọn một bước học tiếp theo, nêu giới hạn của bằng chứng đó và điều kiện cần đánh giá lại trước khi cân nhắc A/B.

### Bài 5. Chốt quyết định trong 14 ngày

Một kế hoạch có 800 tài khoản duy nhất đủ điều kiện/ngày, cần tổng cộng 8.000 tài khoản chia hai nhánh và cần kết quả bảy ngày của mọi tài khoản trong kế hoạch phân tích. Giả sử lưu lượng đều, toàn bộ người đủ điều kiện được tuyển và không thất thoát. Hạn chốt là ngày thứ 14.

**Đầu ra:** tính thời gian tuyển mẫu và thời điểm sớm nhất có đủ cửa sổ kết quả theo cách tính ngày đơn giản; kết luận 10 ngày tuyển có đủ để chốt ở ngày 14 không. Đề xuất hai cách xử lý trước khi chạy, không thay đổi thước đo sau khi xem kết quả; nêu thêm phần thời gian chưa được phép bỏ qua.

<details>
<summary>Đáp án gợi ý bài thực hành 1–5</summary>

### Bài 1

Bất định chính là vấn đề và công việc của người dùng, chưa phải mức tác động của hai giải pháp. “Phức tạp” chưa đủ để xác định thay đổi cần làm. Hãy làm rõ đối tượng, tác vụ, bối cảnh và điểm vướng qua phỏng vấn, quan sát tác vụ kết hợp dữ liệu hành trình, rồi kiểm thử nguyên mẫu sớm.

Hai câu hỏi phù hợp: “Ở bước nào trong tác vụ gần nhất bạn không biết phải làm tiếp thế nào?” và “Bạn đã phải dùng cách nào khác để hoàn thành công việc đó?”. Chúng tìm hành vi và bối cảnh thay vì xin bỏ phiếu cho thiết kế. Nhiều lượt nhấn có thể do loay hoay, không chứng minh công việc được hoàn thành tốt hơn.

### Bài 2

Phù hợp để dùng A/B test: câu hỏi là tác động nhân quả của một thay đổi cụ thể; các điều kiện an toàn, phân nhóm, đo lường, mẫu và thời gian đã có cơ sở đáp ứng.

Hai việc cần chốt là **quy tắc quyết định** và **kế hoạch phân tích / lịch dừng**. Quy tắc phải xử lý cả trường hợp chưa rõ khác biệt hoặc kết quả chính cải thiện nhưng chỉ số bảo vệ xấu đi. Kế hoạch xác nhận tiêu chí tham gia, thời điểm kết thúc tuyển và chờ kết quả để tránh sửa tùy ý khi có số liệu.

### Bài 3

Không duy trì nhóm chịu lỗi chỉ để đo: bất định chính không phải lỗi đã xác nhận có hại hay không. Nhóm vẫn phải xác minh bản sửa và kiểm soát rủi ro triển khai.

Ít nhất cần: (1) xác minh bản sửa vượt qua đúng ca từng tái hiện lỗi; (2) kiểm thử hồi quy các thao tác lưu, mở và xóa liên quan, bảo vệ dữ liệu; (3) chuẩn bị triển khai theo phạm vi có kiểm soát và phương án khôi phục phù hợp; (4) giám sát lỗi cùng phản hồi sau triển khai. Nếu còn hai cách thiết kế đều an toàn, đó là một quyết định thử nghiệm khác, không phải lý do giữ lỗi đã biết.

### Bài 4

Chưa phù hợp với thiết kế hiện tại: thành viên ảnh hưởng nhau gây trộn trải nghiệm; lượt thao tác không phải đơn vị độc lập; mẫu ở cấp tổ chức và thước đo thành công chưa được xác định; hạn một tuần chưa có cơ sở khả thi.

Bước tiếp theo có thể là quan sát công việc và thí điểm có giới hạn với một số tổ chức để làm rõ cơ chế, vấn đề sử dụng và kết quả cần đo. Thí điểm giúp hiểu vận hành, chưa đủ để suy ra mức tăng trung bình có tính nhân quả cho toàn bộ khách hàng. Sau đó đánh giá thiết kế phân theo tổ chức, cỡ mẫu, thời gian và cách phân tích với người có chuyên môn. Chỉ có 18 tổ chức chưa tự chứng minh mọi A/B đều bất khả thi, nhưng không cho phép bỏ qua các yêu cầu này.

### Bài 5

Tuyển mẫu cần 8.000 / 800 = **10 ngày**. Nhóm cuối cần thêm **bảy ngày**, nên khoảng **17 ngày** mới đủ cửa sổ kết quả theo cách tính của đề, chưa kể độ trễ dữ liệu, xác minh và phân tích. Vì vậy không đủ để chốt ở ngày 14. Nếu chủ động tuyển 14 ngày để bao phủ hai tuần, lịch tương ứng khoảng 21 ngày cộng phần xử lý; đây là lựa chọn lịch, không phải quy định chung.

Hai hướng xử lý hợp lệ trước khi chạy:

1. Dời hạn ra quyết định để chờ đúng kết quả và giữ thiết kế phù hợp.
2. Không dùng A/B này làm điều kiện chốt ở ngày 14; chọn hành động giới hạn, dễ đảo ngược dựa trên bằng chứng hiện có và giám sát, đồng thời tiếp tục thu thập bằng chứng dài hơn nếu có ích.

Có thể thiết kế lại câu hỏi và thước đo **từ trước** nếu vẫn phục vụ quyết định. Không được đổi từ kết quả bảy ngày sang lượt nhấn ngày đầu chỉ vì kết quả sớm thuận lợi, rồi tuyên bố đã chứng minh giả thuyết ban đầu.

</details>

## Câu hỏi tự kiểm tra

1. Phân nhóm ngẫu nhiên cân bằng các khác biệt sẵn có theo nghĩa nào? Nó có bảo đảm mọi nhóm nhỏ cân bằng tuyệt đối không?
2. Mục đích chính của A/B test khác mục đích của thí điểm và triển khai dần ở điểm nào?
3. Tỷ lệ từ 10% lên 12% là thay đổi bao nhiêu điểm phần trăm và bao nhiêu phần trăm tương đối? Vì sao cần ghi rõ hai cách?
4. Vì sao lưu lượng rất lớn không bù được mẫu số đo sai hoặc một phương án gây hại đã biết?
5. “Không phát hiện khác biệt rõ” có đủ để tuyên bố hai phương án tương đương không? Cần phân biệt điều gì?
6. Một phép A/A không phát hiện vấn đề có chứng minh mọi A/B sau đó đều đúng không? Khi nào vẫn phải kiểm tra lại?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Cân bằng **về mặt kỳ vọng**, không bảo đảm cân bằng tuyệt đối ở từng mẫu hoặc phân khúc nhỏ. Dao động ngẫu nhiên vẫn tồn tại; ngẫu nhiên hóa cũng không sửa lỗi dữ liệu hay ảnh hưởng chéo.
2. A/B ước lượng chênh lệch tác động bằng so sánh hợp lệ; thí điểm học về vận hành trong phạm vi giới hạn; triển khai dần chủ yếu giảm rủi ro khi tăng phạm vi. Có thể kết hợp chúng, nhưng giới hạn kết luận phụ thuộc thiết kế thực tế.
3. Tăng **2 điểm phần trăm** và **20% tương đối**, vì (12% − 10%) / 10% = 20%. Ghi rõ giúp tránh nhầm độ lớn tác động và lập sai kế hoạch cỡ mẫu.
4. Mẫu lớn không khắc phục sai lệch đo lường có hệ thống và không làm một nhánh có hại trở thành chấp nhận được. Cần sửa định nghĩa, dữ liệu hoặc rủi ro trước, không dùng số lượng để cộng bù.
5. Không. Chưa phát hiện có thể do tác động nhỏ hoặc độ bất định còn lớn; khác với bằng chứng tương đương hay không kém hơn. Kết luận sau cần biên chấp nhận và thiết kế phù hợp đặt trước.
6. Không. A/A có thể phát hiện một số lỗi ở cấu hình đã kiểm tra, không bảo đảm mọi thay đổi sau này đều đúng. Khi đổi sự kiện, nền tảng, định danh, đơn vị hoặc logic phân nhóm, phải xác minh lại phần bị ảnh hưởng.

</details>

## Checklist nghiệm thu

- [ ] Viết được hành động còn mở, người chịu trách nhiệm và hạn bằng chứng còn hữu ích.
- [ ] Xác định đây có phải câu hỏi nhân quả hay nên nghiên cứu vấn đề, kiểm thử sử dụng hoặc giám sát trước.
- [ ] Xác nhận từng nhánh đáp ứng điều kiện an toàn, quyền riêng tư và không cố giữ lỗi gây hại đã biết.
- [ ] Chọn đơn vị phân nhóm, cơ chế giữ nhánh ổn định và cách xử lý ảnh hưởng chéo; không lấy lượt thao tác làm số đơn vị độc lập.
- [ ] Định nghĩa sự kiện, quần thể, mẫu số và cửa sổ kết quả; tránh lọc mẫu theo hành động bị thay đổi tác động.
- [ ] Có bằng chứng đối soát sự kiện và phân nhóm trước khi tin các con số; A/A không được coi là bảo đảm tuyệt đối.
- [ ] Xác nhận MDE, mức tác động đáng quan tâm, cỡ mẫu và lưu lượng **đủ điều kiện** với các giả định tương ứng.
- [ ] Lịch bao gồm tuyển mẫu, chờ kết quả, chu kỳ hành vi liên quan, độ trễ dữ liệu và thời gian phân tích; có kiểm tra khi lưu lượng giảm.
- [ ] Ghi trước quy tắc xử lý thắng, thua, đánh đổi, chưa kết luận và dừng vì an toàn; không dừng tùy ý theo một lần nhìn thuận lợi.
- [ ] Nếu chưa phù hợp, ghi rõ cửa đang trượt, việc thay thế, chủ việc và điều kiện xem xét lại; không báo phương án thắng khi chưa có bằng chứng.

## Ghi nhớ để áp dụng

A/B test đáng dùng khi cần biết **một thay đổi cụ thể có gây ra khác biệt đáng quan tâm hay không**, các nhánh đều chấp nhận được, có thể phân nhóm và đo lường đáng tin, có đủ mẫu và thời gian, đồng thời kết quả thực sự có thể đổi hành động.

Khi một điều kiện cốt lõi chưa đáp ứng, hãy nêu chính xác điều còn thiếu và chọn bước học tiếp theo. Đó có thể là nghiên cứu vấn đề, kiểm thử khả năng sử dụng, sửa đo lường, thí điểm hoặc thiết kế một thử nghiệm khác. Trách nhiệm của người quản lý sản phẩm không phải tăng số lượng A/B test, mà là giảm bất định quan trọng để ra quyết định tốt hơn cho người dùng và sản phẩm.

## Tài liệu tham khảo

1. [NIST/SEMATECH e-Handbook — Completely randomized designs](https://www.itl.nist.gov/div898/handbook/pri/section3/pri331.htm)
   - Tra cứu nguyên tắc bố trí ngẫu nhiên và đơn vị thử nghiệm; giúp phân biệt thiết kế ngẫu nhiên với chia nhóm theo hành vi tự chọn.
2. [Microsoft Research — Online Experimentation at Microsoft](https://www.microsoft.com/en-us/research/publication/online-experimentation-at-microsoft/)
   - Tra cứu vai trò của thử nghiệm có đối chứng và nền tảng thử nghiệm đáng tin trong quyết định thay đổi sản phẩm.
3. [Microsoft Research — Data Quality: Fundamental Building Blocks for Trustworthy A/B testing Analysis](https://www.microsoft.com/en-us/research/articles/data-quality-fundamental-building-blocks-for-trustworthy-a-b-testing-analysis/?lang=fr-ca)
   - Tra cứu vì sao thiếu dữ liệu và lỗi chất lượng đo lường làm suy yếu kết luận A/B, thay vì được khắc phục chỉ bằng tăng mẫu.
4. [GOV.UK Service Manual — Using moderated usability testing](https://www.gov.uk/service-manual/user-research/using-moderated-usability-testing)
   - Tra cứu cách kiểm tra người dùng hoàn thành tác vụ trên nguyên mẫu hoặc sản phẩm, phù hợp khi điều chưa biết là khả năng sử dụng chứ chưa phải tác động nhân quả.
