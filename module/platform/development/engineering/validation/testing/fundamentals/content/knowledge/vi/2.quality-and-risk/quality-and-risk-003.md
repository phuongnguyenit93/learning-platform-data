# Phân biệt đảm bảo chất lượng, kiểm soát chất lượng và kiểm thử

Trong một dự án phần mềm, ba thuật ngữ **đảm bảo chất lượng (Quality Assurance – QA)**, **kiểm soát chất lượng (Quality Control – QC)** và **kiểm thử (Testing)** thường được dùng thay cho nhau. Điều này dễ dẫn đến một cách tổ chức thiếu hiệu quả: mọi vấn đề chất lượng được giao cho “nhóm QA” ở cuối dự án, trong khi yêu cầu chưa rõ, thiết kế chưa được xem xét và rủi ro quan trọng chưa được nhận diện.

Bài học này đặt ba khái niệm vào đúng vị trí trong nền tảng kiểm thử phần mềm. Người học sẽ hiểu hoạt động nào nhằm tạo sự tin cậy vào **quy trình tạo ra sản phẩm**, hoạt động nào nhằm **đánh giá sản phẩm và kết quả công việc**, hoạt động nào dùng **kỹ thuật kiểm thử** để tìm thông tin về chất lượng. Từ đó, người học biết phối hợp các hoạt động để phòng ngừa lỗi, phát hiện sai lệch sớm và ra quyết định dựa trên rủi ro.

## 1. Kết quả học tập

Sau bài học, bạn có thể:

1. Giải thích QA, QC và Testing bằng mục tiêu, đối tượng đánh giá, phương pháp và đầu ra cụ thể.
2. Phân loại được các việc thường gặp như chuẩn hóa quy trình, review yêu cầu, kiểm tra kết quả build, viết test case, chạy kiểm thử và phân tích lỗi.
3. Mô tả mối liên hệ giữa QA, QC, Testing với **verification** (xác minh) và **validation** (xác nhận giá trị sử dụng).
4. Xây dựng một ví dụ kết hợp QA, QC và kiểm thử cho một tính năng có rủi ro nghiệp vụ.
5. Chọn chỉ báo chất lượng và điều kiện phát hành phù hợp, thay vì xem số lượng test case hoặc số lỗi tìm thấy là thước đo duy nhất.

## 2. Trước hết: “chất lượng” là gì?

Một phần mềm có chất lượng khi đáp ứng các yêu cầu đã thống nhất **và** phù hợp với nhu cầu sử dụng thực tế trong bối cảnh của nó. Chất lượng không chỉ là “chạy không lỗi”: ứng dụng có thể tính tiền đúng nhưng chậm đến mức người dùng bỏ giỏ hàng, hoặc giao diện đẹp nhưng để lộ dữ liệu cá nhân.

Ví dụ, với tính năng thanh toán thương mại điện tử, có thể cần đồng thời:

| Khía cạnh | Câu hỏi chất lượng |
|---|---|
| Đúng chức năng | Tổng tiền, khuyến mãi, phí giao hàng và trạng thái đơn hàng có chính xác không? |
| Độ tin cậy | Khi mạng chập chờn hoặc người dùng bấm hai lần, hệ thống có tạo trùng giao dịch không? |
| Bảo mật | Dữ liệu và quyền truy cập có được kiểm soát theo yêu cầu không? |
| Hiệu năng | Hệ thống có đáp ứng được lượng truy cập dự kiến trong thời gian chấp nhận được không? |
| Khả dụng | Thông báo lỗi có giúp người dùng sửa thao tác và hoàn tất đơn hàng không? |
| Khả năng bảo trì | Thay đổi quy tắc giảm giá có dễ kiểm soát và ít gây hồi quy không? |

Chất lượng hình thành từ nhiều quyết định xuyên suốt vòng đời sản phẩm. Vì vậy cần cả **phòng ngừa vấn đề**, **đánh giá mức phù hợp của đầu ra** và **kiểm thử để cung cấp bằng chứng**.

## 3. Ba khái niệm cốt lõi

### 3.1. QA – Đảm bảo chất lượng

**Quality Assurance** là phần của hoạt động quản lý chất lượng tập trung vào việc tạo **sự tin cậy rằng các yêu cầu chất lượng sẽ được đáp ứng**. Trong phát triển phần mềm, QA thường chú trọng cách tổ chức, chuẩn hóa, giám sát và cải tiến quy trình để giảm khả năng tạo ra sản phẩm kém chất lượng.

Câu hỏi đặc trưng của QA là: **“Chúng ta đã thiết lập và tuân thủ cách làm đủ tin cậy để tạo ra sản phẩm đạt yêu cầu chưa?”**

Các ví dụ:

- Quy định tiêu chí đầu vào của yêu cầu: rõ ràng, nhất quán, có thể kiểm thử, có ví dụ về trường hợp biên.
- Thiết lập quy trình review yêu cầu, thiết kế, mã nguồn; xác định vai trò và người phê duyệt.
- Xác định **Definition of Done** cho một hạng mục, bao gồm bằng chứng về kiểm thử và xử lý lỗi.
- Xây dựng hướng dẫn quản lý môi trường kiểm thử, dữ liệu thử, thay đổi và truy vết yêu cầu.
- Đánh giá việc thực hiện quy trình; phân tích nguyên nhân gốc của lỗi lọt sản xuất và cải tiến cách làm.
- Hướng dẫn nhóm dùng phân tích rủi ro để quyết định cần kiểm tra sâu đến đâu.

**Đầu ra điển hình:** chính sách chất lượng, quy trình, tiêu chuẩn, checklist, tiêu chí hoàn thành, kế hoạch cải tiến và kết quả đánh giá tuân thủ.

QA thường mang tính **chủ động/phòng ngừa**, nhưng không có nghĩa chỉ diễn ra trước khi viết mã. Sau khi ghi nhận sự cố, QA vẫn có vai trò điều chỉnh quy trình để giảm khả năng tái diễn.

### 3.2. QC – Kiểm soát chất lượng

**Quality Control** là phần của quản lý chất lượng tập trung vào việc **đánh giá xem đầu ra cụ thể có đáp ứng yêu cầu chất lượng hay không** và phát hiện sự không phù hợp cần xử lý. Đối tượng của QC có thể là tài liệu yêu cầu, thiết kế, mã nguồn, bản build, một tính năng hoặc sản phẩm đã triển khai.

Câu hỏi đặc trưng của QC là: **“Kết quả công việc này có phù hợp với tiêu chí đã xác định không; bằng chứng nào cho thấy điều đó?”**

Các ví dụ:

- Review một tài liệu đặc tả để phát hiện hai quy tắc nghiệp vụ mâu thuẫn.
- Kiểm tra mã nguồn theo tiêu chí về tính đúng đắn và khả năng bảo trì.
- Kiểm tra báo cáo build, phân tích tĩnh, kết quả kiểm thử, lỗi còn mở và mức đạt tiêu chí chấp nhận.
- Đối chiếu một bản phát hành với checklist và các điều kiện chất lượng đã thống nhất.
- Đánh giá mẫu dữ liệu được di chuyển sau migration có đáp ứng quy tắc toàn vẹn không.

**Đầu ra điển hình:** kết quả kiểm tra/review, danh sách sai lệch, defect report, bằng chứng phù hợp, quyết định chấp nhận hoặc yêu cầu sửa.

QC có tính **phát hiện và đánh giá**, nhưng không nhất thiết chỉ thực hiện ở cuối dự án hay chỉ kiểm tra thủ công. Một cuộc review tài liệu ngay khi yêu cầu vừa được soạn cũng là một dạng kiểm soát chất lượng của đầu ra trung gian.

### 3.3. Testing – Kiểm thử phần mềm

**Software Testing** là tập hợp hoạt động dùng để đánh giá chất lượng của một đối tượng kiểm thử và tìm kiếm thông tin về các khuyết tật, sai lệch, rủi ro còn tồn tại. Kiểm thử có thể bao gồm lập kế hoạch, phân tích đối tượng, thiết kế test case, chuẩn bị dữ liệu/môi trường, thực thi, đánh giá kết quả và báo cáo.

Câu hỏi đặc trưng của Testing là: **“Trong các điều kiện đã chọn, phần mềm hoặc tài liệu thể hiện hành vi, thuộc tính nào; kết quả đó có phù hợp với điều mong đợi không?”**

Kiểm thử có hai nhóm hình thức đáng phân biệt:

- **Kiểm thử tĩnh (static testing):** xem xét sản phẩm công việc mà không cần chạy chương trình, chẳng hạn review yêu cầu, review thiết kế hoặc kiểm tra mã bằng công cụ phân tích tĩnh.
- **Kiểm thử động (dynamic testing):** thực thi phần mềm với đầu vào và điều kiện cụ thể, sau đó so sánh kết quả thực tế với kết quả mong đợi; có thể kiểm tra cả hành vi chức năng lẫn thuộc tính phi chức năng.

Kiểm thử có thể thực hiện **thủ công**, **tự động** hoặc kết hợp. Chạy một bộ test tự động chỉ là một phần của toàn bộ quá trình kiểm thử; viết được nhiều script chưa đồng nghĩa đã lựa chọn đúng các rủi ro cần kiểm tra.

**Đầu ra điển hình:** test condition, test case, dữ liệu thử, test script, log thực thi, kết quả pass/fail, báo cáo lỗi, mức bao phủ và đánh giá rủi ro còn lại.

Testing thường là **một phương tiện quan trọng của QC**. Tuy nhiên, các hoạt động kiểm thử sớm cũng giúp **phòng ngừa**: khi người kiểm thử phân tích yêu cầu và chỉ ra tình huống còn thiếu trước lúc lập trình, nhóm có thể tránh tạo khuyết tật ngay từ đầu.

> **Lưu ý cách gọi trong doanh nghiệp:** Chức danh “QA Engineer”, “QC Engineer” hoặc “Tester” không có ranh giới cố định giữa các công ty. Có nơi “QA” là tên chung của nhóm kiểm thử; có nơi QA phụ trách quy trình, QC phụ trách đánh giá đầu ra và Tester thực thi kiểm thử. Hãy phân biệt **bản chất hoạt động** trước khi suy từ tên chức danh.

## 4. So sánh trực tiếp

| Tiêu chí | QA – Đảm bảo chất lượng | QC – Kiểm soát chất lượng | Testing – Kiểm thử |
|---|---|---|---|
| Mục tiêu chính | Tạo sự tin cậy vào cách tổ chức và thực hiện công việc để đáp ứng yêu cầu chất lượng | Xác định đầu ra có đạt tiêu chí chất lượng và tìm sai lệch | Đánh giá đối tượng kiểm thử, tìm khuyết tật và cung cấp thông tin về hành vi/rủi ro |
| Đối tượng chú ý | Hệ thống quy trình, tiêu chuẩn, trách nhiệm, năng lực, hoạt động cải tiến | Tài liệu, mã nguồn, sản phẩm, kết quả và bằng chứng chất lượng | Yêu cầu, thiết kế, thành phần, tích hợp, hệ thống và các thuộc tính cần kiểm tra |
| Câu hỏi điển hình | “Cách làm có đủ tin cậy và được áp dụng không?” | “Đầu ra có đạt tiêu chí không?” | “Điều gì xảy ra trong điều kiện kiểm tra này?” |
| Cách làm thường gặp | Chuẩn hóa, đào tạo, đánh giá quy trình, phòng ngừa, cải tiến | Review, kiểm tra, đối chiếu tiêu chí, đo lường, chấp nhận/từ chối | Phân tích rủi ro, thiết kế ca thử, kiểm thử tĩnh/động, báo lỗi |
| Thời điểm | Trước, trong và sau khi phát triển | Tại các điểm tạo ra và bàn giao đầu ra, kể cả rất sớm | Có thể bắt đầu từ khi có yêu cầu; tiếp tục qua các cấp độ và sau thay đổi |
| Bằng chứng | Tiêu chuẩn, checklist, hồ sơ thực hiện quy trình, hành động cải tiến | Kết quả review/kiểm tra, sai lệch, quyết định về chất lượng đầu ra | Test case, log, kết quả thực thi, defect report, mức bao phủ |
| Ví dụ | Yêu cầu mọi thay đổi giảm giá đều có ví dụ về ngưỡng và giới hạn | Review đặc tả thấy thiếu quy tắc làm tròn | Chạy ca thử giỏ hàng ngay tại ngưỡng giảm giá tối đa |

### Mối quan hệ giữa ba khái niệm

Một cách hình dung hữu ích:

~~~text
Quản lý chất lượng của dự án
├── QA: tạo niềm tin vào quy trình và cách làm
└── QC: đánh giá chất lượng các đầu ra
    └── Testing: một nhóm kỹ thuật/hoạt động đánh giá quan trọng
~~~

Sơ đồ này mô tả **cách nhóm hoạt động thường gặp**, không phải một quy tắc tổ chức bắt buộc. QA và QC đều thuộc quản lý chất lượng; nhiều hệ thống quản lý chất lượng xem QC là một phần của hệ thống QA rộng hơn. Hoạt động thực tế có thể giao thoa: **review yêu cầu** vừa là kiểm tra chất lượng tài liệu (QC), vừa có thể là kiểm thử tĩnh; quy định bắt buộc review yêu cầu và cải tiến quy trình review là một hoạt động QA.

Hãy phân loại theo **mục tiêu, đối tượng và bằng chứng của hành động**, thay vì ép mỗi công việc chỉ được mang một nhãn.

## 5. Tình huống xuyên suốt: mã giảm giá khi thanh toán

Một nhóm phát triển chức năng áp dụng mã **SAVE10** cho giỏ hàng. Đặc tả được làm rõ như sau:

- Mã còn hiệu lực giảm **10% trên tiền hàng trước phí giao hàng**.
- Khoản giảm tối đa **100.000 đồng**.
- Phí giao hàng được cộng sau khi giảm, không nhận chiết khấu.
- Tổng tiền và khoản giảm được tính bằng đồng nguyên; phần lẻ của khoản giảm được **làm tròn xuống**.
- Mã hết hạn không được áp dụng; trong một lần thanh toán, mã không được áp dụng trùng.

Quy tắc tính khi mã hợp lệ:

~~~text
giam_gia = min(floor(tien_hang * 0.10), 100000)
phai_tra = tien_hang - giam_gia + phi_giao_hang
~~~

Khi mã không hợp lệ, mức giảm bằng 0. Quy tắc này là **test oracle**: nguồn để xác định kết quả mong đợi cho các phép kiểm tra. Trong dự án thật, oracle có thể là hợp đồng nghiệp vụ, quy định pháp lý, mô hình tính toán được duyệt hoặc hệ thống tham chiếu đáng tin cậy.

### 5.1. QA làm gì ở tình huống này?

Trước khi lập trình, nhóm đặt ra cách làm áp dụng cho mọi tính năng ảnh hưởng đến tiền:

1. Yêu cầu phải có quy tắc tính, điều kiện áp dụng, trường hợp biên và ví dụ có kết quả mong đợi.
2. BA/PO và người phụ trách kỹ thuật phải cùng review các quy tắc; bất đồng được giải quyết trước khi triển khai.
3. Thay đổi phép tính tiền bắt buộc có unit test, kiểm tra tích hợp với hệ thống đơn hàng và review mã.
4. Dữ liệu thử có mã hợp lệ, hết hạn và giỏ hàng ở ngưỡng tối đa; các thao tác hoàn tiền hoặc sửa đơn phải được phân tích tác động.
5. Chỉ được đưa thay đổi lên sản xuất khi có bằng chứng kiểm tra và người có thẩm quyền chấp nhận rủi ro còn lại.

Đây là **QA**, vì nhóm thiết lập và thực thi hệ thống biện pháp phòng ngừa/sự tin cậy cho những thay đổi có rủi ro. QA không thể tự bảo đảm rằng mọi trường hợp tính tiền đều đúng.

### 5.2. QC làm gì?

Khi có tài liệu yêu cầu, bản thiết kế và bản build, nhóm đánh giá **chính những đầu ra đó**:

- Review đặc tả: đã nói rõ giảm trên tiền hàng hay cả phí giao? Có quy tắc làm tròn không? Có ví dụ tại ngưỡng 1.000.000 đồng chưa?
- Review mã nguồn: phép giảm tối đa có được áp dụng đúng thứ tự? Có thể áp dụng mã hai lần khi nhận yêu cầu lặp không?
- Kiểm tra bản build: các báo cáo kiểm thử và các sai lệch đã được ghi nhận, mức độ nghiêm trọng của lỗi còn mở, tiêu chí chấp nhận đã đạt chưa?
- Đối chiếu kết quả mẫu: tổng tiền ghi vào đơn hàng có khớp số tiền hiển thị và số tiền gửi cho cổng thanh toán không?

Kết quả QC có thể là yêu cầu sửa, chặn phát hành hoặc chấp nhận có điều kiện dựa trên rủi ro đã được phê duyệt.

### 5.3. Testing làm gì?

Người kiểm thử chọn các tình huống đại diện cho hành vi bình thường, trường hợp biên, đầu vào không hợp lệ và các rủi ro có hậu quả lớn.

| Mã ca thử | Điều kiện và dữ liệu | Kết quả mong đợi | Mục đích |
|---|---|---|---|
| T01 | Tiền hàng 800.000đ, giao hàng 30.000đ, SAVE10 hợp lệ | Giảm 80.000đ; phải trả **750.000đ** | Quy tắc 10% và loại trừ phí giao |
| T02 | Tiền hàng 1.000.000đ, giao hàng 30.000đ, SAVE10 hợp lệ | Giảm 100.000đ; phải trả **930.000đ** | Đúng tại ranh giới mức giảm tối đa |
| T03 | Tiền hàng 1.500.000đ, giao hàng 30.000đ, SAVE10 hợp lệ | Chỉ giảm 100.000đ; phải trả **1.430.000đ** | Không vượt mức trần |
| T04 | Tiền hàng 800.000đ, giao hàng 30.000đ, SAVE10 hết hạn | Không giảm; phải trả **830.000đ** và hiển thị thông báo phù hợp | Điều kiện không hợp lệ |
| T05 | Tiền hàng 999.999đ, giao hàng 0đ, SAVE10 hợp lệ | Giảm 99.999đ do làm tròn xuống; phải trả **900.000đ** | Làm tròn và sát ranh giới |
| T06 | Cùng một mã được gửi hai lần gần như đồng thời trong một phiên thanh toán | Không giảm trùng; số tiền cuối khớp một lần áp mã | Rủi ro thao tác lặp/cạnh tranh |

Một ca thử còn cần **tiền điều kiện**, thao tác cụ thể, dữ liệu, kết quả thực tế và bằng chứng. Chẳng hạn, mô tả T03 ở định dạng Gherkin:

~~~gherkin
Feature: Áp dụng giảm giá khi thanh toán

  Scenario: Khoản giảm không vượt quá 100.000 đồng
    Given giỏ hàng có tiền hàng là 1500000 đồng
    And phí giao hàng là 30000 đồng
    And mã SAVE10 còn hiệu lực
    When khách hàng áp dụng mã SAVE10
    Then khoản giảm giá là 100000 đồng
    And tổng số tiền phải trả là 1430000 đồng
~~~

Nếu kiểm thử tự động ở cấp đơn vị, một phép kiểm tra tương đương có thể có dạng:

~~~python
def tinh_tien_phai_tra(tien_hang, phi_giao_hang, ma_hop_le):
    giam_gia = min(tien_hang * 10 // 100, 100_000) if ma_hop_le else 0
    return tien_hang - giam_gia + phi_giao_hang


def test_giam_gia_khong_vuot_tran():
    assert tinh_tien_phai_tra(1_500_000, 30_000, True) == 1_430_000


def test_ma_het_han_khong_duoc_giam():
    assert tinh_tien_phai_tra(800_000, 30_000, False) == 830_000
~~~

Đây là **mã minh họa logic và unit test**, chưa mô phỏng toàn bộ ứng dụng. Đặc biệt, biến **ma_hop_le** chỉ biểu diễn kết quả xác thực mã; cần kiểm thử tích hợp riêng cho thời điểm hết hạn, quyền sử dụng, đồng bộ giữa dịch vụ và khả năng xử lý yêu cầu đồng thời. Một unit test tính toán đạt không chứng minh toàn bộ luồng thanh toán đạt.

### 5.4. Nếu phát hiện tính tiền sai, khái niệm nào liên quan?

Giả sử một lập trình viên hiểu nhầm rằng giảm 10% phải áp dụng **trên cả phí giao hàng**:

1. **Error (sai sót của con người):** người thực hiện hiểu sai quy tắc tính.
2. **Defect (khuyết tật):** mã nguồn dùng tổng tiền gồm phí giao hàng làm cơ sở tính giảm.
3. **Failure (biểu hiện sai khi vận hành):** với một đầu vào thích hợp, phần mềm trả tổng tiền thấp hơn kết quả mong đợi.

Kiểm thử T01 có thể bộc lộ failure; QC ghi nhận và kiểm tra defect; QA xem xét **vì sao** quy tắc quan trọng bị hiểu sai và có cần cải thiện review yêu cầu, test oracle hoặc checklist hay không.

Chuỗi này chỉ là một ví dụ: không phải error nào cũng tạo defect và không phải defect nào cũng bộc lộ failure trong mọi lần chạy. **Không tìm thấy failure trong các ca đã chạy không chứng minh sản phẩm không có defect.**

## 6. QA, QC, Testing và verification/validation

Hai khái niệm thường đi kèm là:

- **Verification – xác minh:** đánh giá một sản phẩm công việc có đáp ứng các yêu cầu/quy định được chỉ định cho giai đoạn đó hay không. Câu hỏi dễ nhớ: **“Chúng ta có xây dựng sản phẩm đúng theo đặc tả không?”**
- **Validation – xác nhận giá trị sử dụng:** đánh giá sản phẩm có đáp ứng nhu cầu sử dụng dự kiến trong bối cảnh thực tế hay không. Câu hỏi: **“Chúng ta có xây dựng đúng sản phẩm mà người dùng cần không?”**

| Hoạt động | Mục đích cụ thể | Có thể được nhìn dưới góc nào? |
|---|---|---|
| Review công thức chiết khấu so với đặc tả đã duyệt | Xác minh thiết kế/mã theo yêu cầu | QC; có thể là kiểm thử tĩnh |
| Chạy T01–T05 và đối chiếu với kết quả mong đợi | Xác minh hành vi phần mềm theo quy tắc | Testing (kiểm thử động), đồng thời cung cấp bằng chứng QC |
| Cho nhóm người bán dùng thử luồng thanh toán với tình huống nghiệp vụ thực tế | Xác nhận sản phẩm phù hợp nhu cầu sử dụng | Validation qua kiểm thử chấp nhận và phản hồi người dùng |
| Yêu cầu mọi quy tắc tiền tệ phải được review trước khi lập trình | Nâng độ tin cậy của quy trình | QA |

**Verification/validation mô tả mục đích đánh giá; QA/QC/Testing mô tả cách quản lý và thực hiện hoạt động chất lượng.** Chúng là những góc nhìn khác nhau, có thể giao nhau. Một bộ kiểm thử chấp nhận vừa xác minh tiêu chí chấp nhận vừa góp phần xác nhận nhu cầu người dùng; không cần gán cứng mỗi kỹ thuật vào đúng một loại.

## 7. Phối hợp ba hoạt động theo vòng đời

Để tránh dồn trách nhiệm chất lượng vào cuối dự án, hãy xác định câu hỏi và bằng chứng ở từng thời điểm:

| Thời điểm | Việc QA hỗ trợ | Việc QC đánh giá | Việc Testing thực hiện |
|---|---|---|---|
| Khởi tạo và làm rõ yêu cầu | Tiêu chuẩn yêu cầu có thể kiểm thử, quy trình review và phân tích rủi ro | Kiểm tra yêu cầu rõ ràng, nhất quán, có thể đối chiếu | Phân tích test condition, trường hợp biên, tham gia review |
| Thiết kế và lập trình | Chuẩn review, quy tắc quản lý thay đổi, chất lượng môi trường CI | Review thiết kế/mã, kiểm tra tiêu chuẩn và kết quả phân tích tĩnh | Unit test, component test, kiểm thử tĩnh |
| Tích hợp và chuẩn bị phát hành | Quy trình quản lý defect, tiêu chí vào/ra, truy vết và phân quyền quyết định | Đối chiếu bằng chứng với điều kiện phát hành, xác định sai lệch | Integration, system, regression, security/performance test theo rủi ro |
| Sau phát hành | Phân tích nguyên nhân, cập nhật quy trình và biện pháp ngăn tái diễn | Đánh giá sự cố, xu hướng lỗi lọt và chỉ số chất lượng thực tế | Tái hiện lỗi, viết test hồi quy, kiểm tra bản vá |

### 7.1. Dùng rủi ro để quyết định độ sâu kiểm tra

Không phải mọi đường đi đều cần cùng số lượng test case. Một cách thực hành đơn giản là ưu tiên theo **khả năng xảy ra** và **tác động nếu sai**, sau đó kết hợp yếu tố mức độ dễ phát hiện và mức độ quan trọng với người dùng.

| Rủi ro | Hậu quả có thể xảy ra | Hướng xử lý QA/QC/Testing |
|---|---|---|
| Tính sai tổng tiền hoặc giảm trùng | Mất tiền, sai đối soát, ảnh hưởng niềm tin | QA yêu cầu review quy tắc tài chính; QC kiểm tra đầu ra và bằng chứng; Testing tập trung ranh giới, tích hợp, tính đồng thời |
| Mã hết hạn nhưng vẫn được nhận | Thất thoát ngân sách khuyến mãi | Làm rõ múi giờ và mốc hết hạn; kiểm tra thiết kế; test tại trước/đúng/sau mốc |
| Thông báo lỗi chưa dễ hiểu | Người dùng bỏ giao dịch | Đặt tiêu chí nội dung và khả dụng; review giao diện; kiểm thử trải nghiệm với người dùng |
| Một nhãn phụ bị lệch vài pixel | Bất tiện nhỏ, ít ảnh hưởng nghiệp vụ | Kiểm tra hình ảnh ở mức phù hợp; ưu tiên sau rủi ro chức năng nghiêm trọng |

Đây là **xếp hạng ưu tiên tương đối**, không phải phép tính xác suất chắc chắn. Nếu quy định hoặc hợp đồng bắt buộc kiểm tra một yêu cầu, không được bỏ qua chỉ vì nhóm đánh giá rủi ro thấp.

### 7.2. Điều kiện đầu vào, đầu ra và cổng chất lượng

Một nhóm có thể thống nhất:

**Trước khi bắt đầu triển khai:** các quy tắc giảm giá đã được duyệt, có ví dụ tính tay, mốc hết hạn rõ ràng và các phụ thuộc tích hợp đã được nhận diện. Việc đặt/duy trì tiêu chí là một phần của QA; đánh giá đặc tả có đạt tiêu chí là QC.

**Trước khi chạy kiểm thử hệ thống:** môi trường và dữ liệu sẵn sàng, build đúng phiên bản, dịch vụ phụ thuộc có hành vi xác định và test oracle đã được chốt. Người kiểm thử ghi rõ giả định/môi trường để kết quả có thể tái hiện.

**Trước khi phát hành:** các ca thử ưu tiên cao đã thực hiện với kết quả đạt; lỗi nghiêm trọng liên quan tiền không còn mở trừ khi được người có thẩm quyền chấp nhận rủi ro theo chính sách; bằng chứng đối soát đầy đủ và phạm vi chưa kiểm thử được nêu rõ. QC đánh giá mức đạt của đầu ra, QA đánh giá quy trình ra quyết định có được tuân thủ, còn Testing cung cấp dữ liệu thực tế.

Tránh chỉ ghi tiêu chí mơ hồ như “kiểm thử xong” hoặc “không còn bug”. Nên ghi **phạm vi nào đã kiểm tra, điều kiện nào, kết quả nào và rủi ro nào còn lại**.

## 8. Ai chịu trách nhiệm về chất lượng?

Chất lượng là trách nhiệm chung, dù doanh nghiệp có nhóm QA/QC/Tester riêng:

| Vai trò | Đóng góp thường gặp |
|---|---|
| Product Owner / Business Analyst | Xác định nhu cầu, quy tắc nghiệp vụ, tiêu chí chấp nhận; giải quyết điểm mơ hồ |
| Developer | Thiết kế có thể kiểm thử, review mã, unit/integration test, sửa và phòng ngừa defect |
| Tester / Test Engineer | Phân tích rủi ro, thiết kế và thực hiện kiểm thử, chuẩn bị dữ liệu/môi trường, báo cáo kết quả và rủi ro |
| QA / Quality Lead | Hỗ trợ hệ thống quản lý chất lượng, cách kiểm tra, truy vết, đánh giá quy trình và cải tiến |
| DevOps / Operations / Security | Đảm bảo kiểm soát trong build/deploy, tính ổn định môi trường, giám sát vận hành và rủi ro bảo mật |
| Người phê duyệt phát hành | Cân nhắc bằng chứng chất lượng, tác động kinh doanh và chấp nhận rủi ro theo thẩm quyền |

Trong nhóm nhỏ, một người có thể kiêm nhiều vai trò. Điều quan trọng là trách nhiệm được xác định rõ và các quyết định có bằng chứng.

### 8.1. Đo đúng điều cần cải thiện

Có thể sử dụng một số chỉ báo, nhưng phải hiểu giới hạn của chúng:

| Góc nhìn | Chỉ báo tham khảo | Cần diễn giải cẩn trọng |
|---|---|---|
| QA | Tỷ lệ yêu cầu được review trước khi triển khai; thời gian khắc phục nguyên nhân gốc; mức tuân thủ quy trình trọng yếu | “Đúng quy trình” không tự chứng minh sản phẩm phù hợp với nhu cầu |
| QC | Tỷ lệ đầu ra bị yêu cầu làm lại; số sai lệch trọng yếu được phát hiện ở review; lỗi lọt sau phát hành | Lượng defect phụ thuộc kích thước/thay đổi của sản phẩm và khả năng phát hiện |
| Testing | Bao phủ yêu cầu và rủi ro; tình trạng test ưu tiên cao; tỷ lệ kết quả không ổn định (flaky); lỗi được phát hiện theo mức ảnh hưởng | Số test pass cao hay code coverage cao không tự bảo đảm đúng nghiệp vụ |

Ví dụ: **95% code coverage** chỉ nói rằng phần mã tương ứng đã được chạy theo cách công cụ đo; nó **không** nói rằng test có assertion tốt, kiểm tra đúng kết quả hay bao phủ đủ các tình huống rủi ro. Tương tự, “đã chạy 200 test case” thiếu ý nghĩa nếu các ca thử bỏ qua tính tiền sai ở ngưỡng tối đa.

Nên kết hợp chỉ báo **dẫn dắt** (như yêu cầu được làm rõ sớm, chất lượng test oracle) với chỉ báo **kết quả** (như sự cố thực tế, lỗi lọt và tác động tới người dùng).

## 9. Những nhầm lẫn thường gặp

| Nhận định | Vì sao chưa chính xác | Cách hiểu phù hợp |
|---|---|---|
| “QA chính là người chạy test” | Dùng tên chức danh để thay cho phạm vi công việc | QA tạo sự tin cậy vào quy trình; một QA Engineer có thể cũng trực tiếp kiểm thử |
| “Chỉ đến cuối dự án mới làm QC” | Bỏ lỡ cơ hội phát hiện sai từ tài liệu/thiết kế | QC đánh giá bất cứ đầu ra nào đã có tiêu chí chất lượng |
| “QC và Testing hoàn toàn giống nhau” | QC còn gồm kiểm tra/review/đánh giá nhiều đầu ra khác | Testing là nhóm hoạt động quan trọng thường nằm trong phạm vi QC |
| “Testing chỉ là chạy ứng dụng” | Bỏ qua phân tích, thiết kế, review tĩnh và báo cáo | Kiểm thử gồm nhiều hoạt động tĩnh và động |
| “Tự động hóa hết thì có chất lượng” | Tự động hóa lặp lại điều đã viết, kể cả test thiếu hoặc sai oracle | Cần chọn đúng rủi ro, thiết kế đúng phép kiểm tra và duy trì test đáng tin cậy |
| “Không tìm thấy lỗi nghĩa là không có lỗi” | Một tập dữ liệu và điều kiện hữu hạn không thể chứng minh không có defect | Kết quả kiểm thử cung cấp bằng chứng có giới hạn, hỗ trợ đánh giá rủi ro còn lại |
| “QA chịu trách nhiệm chất lượng thay cả nhóm” | Bỏ qua quyết định sản phẩm, thiết kế, vận hành và phát hành | Toàn nhóm sở hữu chất lượng; mỗi vai trò cung cấp một loại kiểm soát |

## 10. Cách nhận diện một hoạt động trong thực tế

Khi được giao một nhiệm vụ liên quan chất lượng, thử đặt ba câu hỏi theo thứ tự:

1. **Có đang thiết lập, giám sát hoặc cải tiến cách làm để tăng độ tin cậy không?** Nếu có, trọng tâm là QA.
2. **Có đang đối chiếu một đầu ra cụ thể với tiêu chí chất lượng để chấp nhận hay yêu cầu sửa không?** Nếu có, đó là QC.
3. **Có đang phân tích, thiết kế hoặc tiến hành phép kiểm tra một đối tượng để tìm thông tin về hành vi, sai lệch và rủi ro không?** Nếu có, đó là Testing; hoạt động này có thể đồng thời phục vụ QC.

Ví dụ phân loại:

- “Bắt buộc mỗi yêu cầu thanh toán có ví dụ số học trước khi code” → **QA** (tiêu chuẩn/quy trình).
- “Đọc đặc tả và thấy ví dụ 10% tính sai” → **QC**, đồng thời có thể là **kiểm thử tĩnh** nếu tiến hành như hoạt động review có mục tiêu kiểm thử.
- “Chạy thử giỏ hàng 1.500.000đ để xác nhận trần 100.000đ” → **Testing động**, cung cấp bằng chứng cho **QC**.
- “Thống kê các lỗi sai số tiền lọt sản xuất, sửa checklist review và đào tạo lại” → **QA cải tiến**, dựa trên dữ liệu QC/Testing.

### Checklist áp dụng cho một tính năng mới

- [ ] Yêu cầu chức năng và phi chức năng đã rõ, có người chịu trách nhiệm phê duyệt.
- [ ] Đã nhận diện rủi ro ảnh hưởng tiền, dữ liệu, bảo mật, tính sẵn sàng và người dùng.
- [ ] Có tiêu chí chất lượng cho yêu cầu, thiết kế, mã nguồn và bản phát hành.
- [ ] Có cơ chế review/cải tiến cách làm (QA) và kiểm tra đầu ra (QC).
- [ ] Có test condition, dữ liệu, môi trường và kết quả mong đợi có thể xác định (Testing).
- [ ] Bao phủ các luồng chính, đầu vào sai, ranh giới và tương tác phụ thuộc theo rủi ro.
- [ ] Defect được ghi đủ bước tái hiện, expected/actual, môi trường, mức ảnh hưởng và bằng chứng.
- [ ] Quyết định phát hành dựa trên tình trạng thực tế và rủi ro tồn đọng, không chỉ số test đã chạy.

## 11. Luyện tập

**Bài 1 – Phân loại hoạt động.** Xem xét các hành động sau:

1. Nhóm ban hành quy tắc yêu cầu có tiêu chí chấp nhận trước khi bắt đầu sprint.
2. Reviewer phát hiện đặc tả ghi hai thời điểm hết hạn khác nhau.
3. Tester dùng dữ liệu tại mốc hết hạn để kiểm tra hệ thống có từ chối mã.
4. Sau một sự cố, nhóm bổ sung bước review timezone vào quy trình làm rõ yêu cầu.
5. Release manager đối chiếu báo cáo chất lượng với điều kiện phát hành.

**Gợi ý đáp án:** (1) QA; (2) QC, có thể là kiểm thử tĩnh; (3) Testing động, đồng thời cung cấp bằng chứng QC; (4) QA cải tiến; (5) QC. Cùng một hành động có thể đồng thời phục vụ nhiều góc nhìn nếu mục tiêu và kỹ thuật của nó trùng nhau.

**Bài 2 – Thiết kế biện pháp chất lượng.** Một sản phẩm bắt đầu cho phép cộng điểm thưởng khi hoàn tất đơn hàng. Có rủi ro người dùng được cộng điểm hai lần khi hệ thống nhận lại thông báo thanh toán. Hãy đề xuất:

- Một biện pháp **QA** để giảm khả năng yêu cầu và thiết kế bỏ sót trường hợp trùng thông báo.
- Một hoạt động **QC** áp dụng cho thiết kế hoặc bản build.
- Hai **test case** bao gồm đầu vào/điều kiện và kết quả mong đợi.

**Một lời giải tham khảo:** QA bổ sung quy định bắt buộc review tính idempotent cho mọi thao tác ghi nhận giao dịch; QC review thiết kế khóa định danh giao dịch và đối chiếu bằng chứng trên bản build; Testing chạy (a) thông báo hợp lệ gửi một lần → cộng điểm đúng một lần và (b) cùng định danh thông báo được gửi lặp/đồng thời → tổng điểm chỉ tăng một lần. Cần xác định hành vi xử lý trùng, nơi lưu khóa và điều kiện mạng trong đặc tả để oracle đủ rõ.

## 12. Ghi nhớ

**QA** chú trọng cách tổ chức công việc để tạo niềm tin vào khả năng đáp ứng chất lượng. **QC** đánh giá các đầu ra cụ thể so với tiêu chí chất lượng. **Testing** dùng các hoạt động và kỹ thuật kiểm thử, từ review tĩnh đến thực thi động, để tìm thông tin về khuyết tật, hành vi và rủi ro; thường là một thành phần quan trọng của QC.

Ba hoạt động bổ sung cho nhau. Với mỗi tính năng, hãy hỏi **làm sao phòng ngừa sai sót**, **làm sao đánh giá đầu ra**, và **cần thử những điều kiện nào để có bằng chứng đáng tin cậy**. Câu trả lời nên dựa trên hậu quả nếu hệ thống sai, không dựa riêng vào số lượng test hay tên của bộ phận chịu trách nhiệm.
