# Liên kết mục tiêu doanh nghiệp, sản phẩm và nhóm thực thi

> **Trọng tâm bài học:** Thiết kế chuỗi liên kết từ kết quả doanh nghiệp đến thay đổi có giá trị cho người dùng, rồi đến kết quả mà nhóm có thể tác động và đo lường. **Nguyên tắc cốt lõi:** Mỗi liên kết là một giả thuyết đóng góp cần bằng chứng, chủ sở hữu và giới hạn rõ ràng; hoàn thành tính năng hoặc đạt chỉ số cục bộ chưa đủ để kết luận mục tiêu cấp trên đã đạt.

## Mục tiêu học tập

- Phân biệt Objective, Key Result và initiative ở cấp doanh nghiệp, sản phẩm và nhóm thực thi.
- Xây dựng bản đồ đóng góp có giả định, bằng chứng và phụ thuộc thay vì sao chép hoặc chia đều chỉ tiêu.
- Tính mức thay đổi ròng và khoảng cách tới đích bằng cùng đơn vị, tập khách hàng và cửa sổ đo.
- Thiết kế quy tắc đo lường, chỉ số bảo vệ và nhánh xử lý dữ liệu thiếu hoặc phân khúc không phù hợp.
- Đưa ra quyết định tiếp tục, đổi giải pháp hoặc thương lượng lại mục tiêu dựa trên kết quả và quyền quyết định đã thống nhất.

Một doanh nghiệp có thể đạt đủ các cột mốc phát hành mà vẫn không cải thiện kết quả kinh doanh. Một nhóm có thể hoàn thành toàn bộ OKR của mình trong khi trải nghiệm người dùng xấu đi. Vấn đề thường không nằm ở nỗ lực, mà ở chỗ các nhóm đang tối ưu những kết quả không nối với nhau.

Liên kết mục tiêu là làm rõ **kết quả doanh nghiệp cần đạt, thay đổi nào ở người dùng hoặc sản phẩm có khả năng tạo ra kết quả đó, và nhóm nào có thể tác động đến thay đổi ấy**. Với người quản lý sản phẩm, công việc này nối việc xác định vấn đề, kiểm chứng giả thuyết, ưu tiên tính năng, lập lộ trình, ra mắt và điều chỉnh bằng số liệu thành một chuỗi quyết định có lý do.

## 1. Ba cấp mục tiêu trả lời ba câu hỏi khác nhau

| Cấp | Câu hỏi chính | Kết quả nên thể hiện | Điều không nên nhầm lẫn |
|---|---|---|---|
| Doanh nghiệp | Vì sao tổ chức cần thay đổi? | Khả năng duy trì khách hàng, tăng trưởng có chất lượng, hiệu quả kinh tế hoặc vị thế chiến lược | Chỉ tiêu kinh doanh không tự nói sản phẩm phải làm gì |
| Sản phẩm | Người dùng hoặc sản phẩm phải thay đổi thế nào để đóng góp? | Khách hàng giải quyết công việc tốt hơn, đạt giá trị sớm hơn, quay lại hoặc sử dụng sâu hơn | Không đồng nhất kết quả sản phẩm với số tính năng đã phát hành |
| Nhóm thực thi | Nhóm sẽ làm thay đổi phần nào trong phạm vi tác động của mình? | Một hành vi, chất lượng dịch vụ hoặc nút thắt cụ thể được cải thiện | Không biến mục tiêu thành danh sách công việc cá nhân |

**Objective** diễn đạt hướng thay đổi có ý nghĩa. **Key Result**, gọi tắt là KR, là kết quả đo được dùng để đánh giá tiến triển của Objective. **Initiative** là giải pháp hoặc hoạt động đang được chọn để tác động lên KR.

Ví dụ, “khách hàng tự hoàn tất thiết lập lịch hẹn” là hướng kết quả; “tỷ lệ tài khoản đủ điều kiện hoàn tất lịch hẹn đầu tiên tăng từ 42% lên 60%” là một KR; “xây trình hướng dẫn nhập dữ liệu” là một initiative. Trình hướng dẫn có thể ra mắt đúng hạn nhưng tỷ lệ hoàn tất không tăng. Khi đó nhóm hoàn thành đầu ra, chưa đạt kết quả.

Ba cấp không nhất thiết tương ứng với ba tầng quản lý. Một nhóm đa chức năng nhỏ có thể trực tiếp sở hữu một kết quả sản phẩm. Doanh nghiệp lớn có thể có nhiều sản phẩm cùng đóng góp vào một kết quả kinh doanh. Không cần tạo thêm tầng OKR chỉ để khớp sơ đồ tổ chức.

## 2. Liên kết bằng giả thuyết đóng góp, không bằng phép chia chỉ tiêu

Một chuỗi liên kết hữu ích có dạng:

```mermaid
flowchart TD
    B["Kết quả doanh nghiệp: giữ khách hàng nhờ giá trị thực"]
    P["Kết quả sản phẩm: sử dụng cốt lõi bền vững"]
    A["Nhóm Kích hoạt: đưa cửa hàng chưa đạt tới giá trị"]
    R["Nhóm Độ tin cậy: giảm thao tác thất bại"]
    I["Initiative và thử nghiệm được ưu tiên"]
    E["Bằng chứng: dữ liệu, nghiên cứu và nhóm so sánh"]
    G["Giới hạn: chất lượng, quyền riêng tư và sức tải hỗ trợ"]
    B -->|Định hướng lựa chọn| P
    P -->|Chọn nút thắt| A
    P -->|Chọn nút thắt| R
    A -->|Đề xuất giải pháp| I
    R -->|Đề xuất giải pháp| I
    I -->|Đo thay đổi| E
    E -->|Kiểm tra giả thuyết đóng góp| P
    E -->|Đối chiếu kết quả trễ| B
    G -->|Ràng buộc triển khai| I
```

Đọc từ trên xuống để chọn vấn đề cần giải quyết; đọc bằng chứng từ dưới lên để kiểm tra công việc hiện tại có thực sự đóng góp hay không. Các mũi tên thể hiện quan hệ lựa chọn, kiểm chứng và ràng buộc, không phải phép cộng KR hay bằng chứng nhân quả tự động. Cách kết hợp định hướng từ trên xuống, đề xuất từ dưới lên và đối chiếu ngang phù hợp với [hướng dẫn liên kết OKR của Microsoft Learn](https://learn.microsoft.com/en-us/viva/goals/viva-goals-healthy-okr-program/align-okrs-overview).

### 2.1. Mỗi mũi tên cần một lời giải thích

Với từng liên kết, hãy viết thành một câu:

> Nếu nhóm làm thay đổi **X** ở **nhóm người dùng Y**, chúng ta kỳ vọng **Z** cải thiện, vì **cơ chế C**. Điều này chỉ đúng khi **giả định A** còn đúng.

Ví dụ: nếu chủ cửa hàng thiết lập được một lịch làm việc hợp lệ ngay trong buổi đầu, họ có nhiều cơ hội đưa lịch hẹn thật lên sản phẩm trong tuần đầu. Giả định cần kiểm tra là khách hàng có nhu cầu đặt lịch thực và có thể mời nhân viên tham gia. Một màn hình thiết lập nhanh hơn không bù được việc sản phẩm thiếu chức năng thiết yếu cho ngành của khách hàng.

Câu giải thích buộc nhóm phân biệt ba thứ:

- **Bằng chứng đã có:** dữ liệu hành vi, nghiên cứu người dùng hoặc kết quả thử nghiệm liên quan.
- **Giả thuyết còn yếu:** mối liên hệ hợp lý nhưng chưa được kiểm chứng.
- **Điều kiện phụ thuộc:** giá bán, chất lượng triển khai, chính sách gia hạn hoặc năng lực của nhóm khác.

Không cần chứng minh hoàn hảo trước khi đặt mục tiêu. Tuy nhiên, không được trình bày một giả thuyết như quan hệ nhân quả đã chắc chắn.

### 2.2. Vì sao chia đều mục tiêu thường sai?

Giả sử công ty cần tăng tỷ lệ gia hạn thêm 6 điểm phần trăm. Không thể chia cho ba nhóm và yêu cầu mỗi nhóm “đóng góp 2 điểm phần trăm”. Các nhóm có thể tác động lên cùng khách hàng, vào các thời điểm khác nhau; hiệu quả có thể chồng lặp hoặc phụ thuộc lẫn nhau.

Cũng không nên sao chép nguyên KR gia hạn xuống tất cả nhóm. Khi một nhóm chỉ kiểm soát luồng thiết lập, chỉ tiêu gia hạn là kết quả xa, chịu tác động của nhiều yếu tố. Cần giữ gia hạn làm kết quả chung, đồng thời xác định một kết quả gần hơn mà nhóm có thể đo và thay đổi.

Liên kết tốt là **đóng góp có lý do và trách nhiệm rõ ràng**, không phải mọi ô trong bảng đều chứa cùng một con số.

## 3. Bắt đầu từ vấn đề người dùng, không từ tính năng có sẵn

Từ mục tiêu kinh doanh, PM nên lập một vài hướng đóng góp khả dĩ rồi lựa chọn dựa trên vấn đề và bằng chứng.

Ví dụ, tỷ lệ gia hạn thấp có thể xuất phát từ:

1. Khách hàng chưa đạt được giá trị cốt lõi sau khi mua.
2. Người dùng đã đạt giá trị nhưng gặp lỗi thường xuyên.
3. Sản phẩm phù hợp nhưng người quyết định mua không nhìn thấy lợi ích.
4. Giá hoặc điều kiện hợp đồng không phù hợp với một phân khúc.

Bốn nguyên nhân dẫn đến bốn hướng hành động khác nhau. Phát hành thêm báo cáo sẽ không tự giải quyết lỗi vận hành; tối ưu onboarding cũng không đủ nếu vấn đề chính là định vị sai phân khúc.

Trước khi chốt kết quả sản phẩm, hãy hỏi:

- Nhóm khách hàng nào đang gặp vấn đề, ở bước nào trong hành trình?
- Có bao nhiêu khách hàng bị ảnh hưởng và mức ảnh hưởng ra sao?
- Tín hiệu nào cho thấy vấn đề này liên quan đến mục tiêu doanh nghiệp?
- Giải quyết vấn đề có tạo giá trị cho người dùng, hay chỉ làm số liệu đẹp hơn?
- Sản phẩm là đòn bẩy chính, một đòn bẩy phụ hay không phải giải pháp thích hợp?

Không cần mọi công việc đều liên kết trực tiếp với tăng doanh thu trong quý. Công việc bảo mật, khả năng tiếp cận, độ tin cậy và nền tảng có thể bảo vệ giá trị hoặc mở khóa năng lực tương lai. Khi ấy phải mô tả đúng vai trò đó, thay vì bịa ra một tác động doanh thu chính xác.

## 4. Một quy trình tạo liên kết từ trên xuống và từ dưới lên

### Bước 1: Làm rõ lựa chọn chiến lược và giới hạn

Lãnh đạo cần nêu kết quả ưu tiên, đối tượng khách hàng, thời hạn và điều không được đánh đổi. “Tăng trưởng, giảm chi phí, tăng chất lượng, mở thị trường và làm mọi khách hàng hài lòng” không giúp nhóm lựa chọn khi nguồn lực có hạn.

Ví dụ: ưu tiên giữ khách hàng cửa hàng nhỏ đã sử dụng sản phẩm, chưa mở rộng sang chuỗi lớn trong chu kỳ này. Đây là lựa chọn giúp PM từ chối các yêu cầu không phục vụ mục tiêu hiện tại.

### Bước 2: Xác định các đòn bẩy sản phẩm có cơ sở

PM cùng thiết kế, kỹ thuật, dữ liệu và các bộ phận tiếp xúc khách hàng xem xét hành trình, phân khúc và nút thắt. Lập bản đồ vài hướng đóng góp, không vội đưa mọi ý tưởng thành OKR.

Đánh giá mỗi hướng theo mức liên quan đến mục tiêu, độ lớn vấn đề, bằng chứng, khả năng tác động trong thời hạn và chi phí cơ hội. Một hướng có tiềm năng lớn nhưng chưa có cách đo có thể cần một giai đoạn khám phá trước khi cam kết kết quả.

### Bước 3: Nhóm đề xuất kết quả và phản hồi tính khả thi

Nhóm không chỉ nhận chỉ tiêu từ trên xuống. Nhóm cần phản hồi rằng giả định nào sai, có phụ thuộc nào, dữ liệu nào chưa đủ và tác động có thể xuất hiện sau bao lâu. Nếu không có quyền đổi giải pháp hoặc ưu tiên, khó có thể yêu cầu nhóm chịu trách nhiệm đầy đủ về kết quả.

### Bước 4: Đối chiếu ngang giữa các nhóm

So sánh mục tiêu của các nhóm có cùng người dùng hoặc dùng chung hệ thống. Kiểm tra xem một nhóm đang giảm bước nhập liệu trong khi nhóm khác thêm trường bắt buộc, hoặc một nhóm tăng tần suất thông báo trong khi nhóm khác cố giảm phiền nhiễu hay không.

Đồng thời tìm công việc không có chủ sở hữu: theo dõi sự kiện, tích hợp, tài liệu hỗ trợ, chuyển đổi dữ liệu hoặc đo sau phát hành. Đây thường là nơi một liên kết đẹp trên giấy bị đứt trong thực tế.

### Bước 5: Chốt cách đo, chủ sở hữu và quyền điều chỉnh

Với mỗi kết quả, ghi rõ định nghĩa chỉ số, mốc ban đầu, đích, thời hạn, nguồn dữ liệu, người chịu trách nhiệm và những giới hạn phải giữ. Cùng thống nhất khi nào nhóm được đổi initiative, khi nào cần thương lượng lại mục tiêu.

### Bước 6: Theo dõi và cập nhật giả thuyết

Trong chu kỳ, xem tiến triển cùng độ tin cậy của giả thuyết đóng góp. Khi bằng chứng thay đổi, điều chỉnh lộ trình hoặc cách tiếp cận. Không giữ một tính năng trong kế hoạch chỉ vì nó từng xuất hiện trong bản OKR đầu quý.

## 5. Sản phẩm mẫu: liên kết mục tiêu cho sản phẩm quản lý lịch hẹn

Tất cả dữ kiện dưới đây là **giả định phục vụ học tập**, không phải chuẩn ngành hay cam kết tác động.

Một doanh nghiệp cung cấp phần mềm quản lý lịch hẹn theo hợp đồng năm cho cửa hàng nhỏ. Trong quý IV của năm N, có 1.000 tài khoản thuộc tập khách hàng đến hạn gia hạn. Quý IV năm trước, tập khách hàng tương đương có tỷ lệ gia hạn theo số tài khoản là 80%. Doanh nghiệp muốn đạt 86% trong quý IV năm N. Việc so sánh hai tập khách hàng chỉ là mốc tham chiếu; cần xem thêm khác biệt về quy mô, giá và thời gian sử dụng. Để áp dụng nhất quán định nghĩa minh họa bên dưới, giả định tập 1.000 tài khoản này đều là cửa hàng có ít nhất hai thành viên; cửa hàng chỉ có một người được theo dõi riêng từ đầu.

Phỏng vấn và dữ liệu sử dụng gợi ý rằng một số cửa hàng nhập lịch vào sản phẩm nhưng vẫn phải đối chiếu thủ công vì nhân viên chưa cùng sử dụng. Nhóm đặt giả thuyết: giúp cửa hàng duy trì lịch hẹn thật trên một lịch chung sẽ làm giá trị sản phẩm rõ ràng hơn trước kỳ gia hạn.

### 5.1. Bản đồ ba cấp

| Cấp | Objective | KR minh họa | Đóng góp và giới hạn |
|---|---|---|---|
| Doanh nghiệp, nửa cuối năm N | Giữ được nhiều khách hàng cửa hàng nhỏ nhờ giá trị sử dụng thực | Tỷ lệ gia hạn của 1.000 tài khoản đến hạn trong quý IV đạt 86%, so với mốc tham chiếu 80% | Kết quả còn chịu tác động của giá, bán hàng, hỗ trợ và thay đổi nhu cầu |
| Sản phẩm, quý III năm N | Đưa lịch chung trở thành công cụ vận hành thường xuyên trước kỳ gia hạn | Tăng tỷ lệ tài khoản có sử dụng cốt lõi bền vững trong tập 1.000 tài khoản từ 45% lên 65% vào cuối tháng 9 | Giả thuyết là giá trị sử dụng bền vững giúp gia hạn; chưa khẳng định quan hệ nhân quả |
| Nhóm Kích hoạt, quý III | Giúp cửa hàng chưa đạt giá trị đưa nhân viên vào lịch làm việc thật | Trong 550 tài khoản chưa đạt sử dụng cốt lõi tại mốc đầu kỳ, ít nhất 160 tài khoản đạt định nghĩa sử dụng cốt lõi bền vững vào cuối quý | Tác động vào phần chưa đạt; cần phối hợp hướng dẫn khách hàng và xử lý lỗi |
| Nhóm Độ tin cậy, quý III | Giảm gián đoạn khi cửa hàng xử lý lịch hẹn | Tăng tỷ lệ thao tác tạo hoặc đổi lịch hẹn thành công từ 96% lên 99% trong cùng tập khách hàng, đo trên cửa sổ 28 ngày cuối quý | Giảm một trở ngại sử dụng; không quy đổi trực tiếp thành số tài khoản gia hạn |

**Định nghĩa sử dụng cốt lõi bền vững:** tài khoản có ít nhất 10 lịch hẹn hợp lệ được tạo hoặc cập nhật bởi tối thiểu hai thành viên cửa hàng trong từng tuần của bốn tuần trọn vẹn liên tiếp. Không tính tài khoản thử nghiệm nội bộ, sự kiện trùng hoặc lịch hẹn tạo tự động để kiểm thử. Tuần và múi giờ được chốt trước khi bắt đầu đo.

Đây là định nghĩa giả định để minh họa. Trong thực tế cần kiểm tra xem ngưỡng 10 lịch hẹn và hai thành viên có phù hợp phân khúc hay không. Một cửa hàng chỉ có một người có thể nhận đủ giá trị nhưng không bao giờ đạt ngưỡng này; không được gộp họ vào mẫu rồi kết luận sản phẩm thất bại.

### 5.2. Kiểm tra số học và khoảng trống đóng góp

Ở đầu quý III, 45% của 1.000 tài khoản là 450 tài khoản. Đích 65% tương ứng 650 tài khoản. Sản phẩm cần tăng ròng 200 tài khoản đạt sử dụng cốt lõi bền vững, tức tăng **20 điểm phần trăm**, không phải tăng 20% tương đối. Mức tăng tương đối là khoảng 44,4% so với 450 tài khoản ban đầu.

Nếu nhóm Kích hoạt giúp 160 tài khoản chuyển từ chưa đạt sang đạt, không thể nói mục tiêu sản phẩm chắc chắn hoàn thành. Ngay cả khi toàn bộ 450 tài khoản ban đầu vẫn duy trì sử dụng, tổng mới là 610, còn thiếu 40 tài khoản. Nếu 30 tài khoản ban đầu không còn đạt, cần thêm 70 tài khoản ngoài 160 tài khoản đó để đạt 650.

Cách cân đối đúng là:

```text
Số tài khoản đạt cuối kỳ
= Số tài khoản đạt đầu kỳ
+ Số chuyển từ chưa đạt sang đạt
- Số chuyển từ đạt sang chưa đạt
```

Do đó, trước khi chốt kế hoạch, nhóm sản phẩm phải xác định thêm hướng đóng góp, nâng tính khả thi của các hướng hiện có hoặc thương lượng lại đích. Chỉ số thao tác thành công của nhóm Độ tin cậy có thể hỗ trợ cả chuyển đổi lẫn duy trì, nhưng không được cộng “3 điểm phần trăm thành công” vào “160 tài khoản” vì khác đơn vị.

Tương tự, gia hạn 86% trong tập 1.000 tài khoản tương ứng 860 tài khoản gia hạn. Chênh lệch 60 tài khoản so với mốc 80% là quy mô cải thiện mong muốn, **không phải** 60 tài khoản đã được chứng minh là do sản phẩm tạo ra. Cũng không tự suy ra tăng doanh thu 6%, vì giá trị hợp đồng của các khách hàng có thể khác nhau.

### 5.3. Từ kết quả sang lộ trình và ra mắt

Nhóm Kích hoạt có thể cân nhắc hướng dẫn mời nhân viên, mẫu lịch theo ca hoặc hỗ trợ nhập dữ liệu. Đây là các phương án cạnh tranh, không phải ba việc bắt buộc phải phát hành.

Một lộ trình bám mục tiêu có thể bắt đầu bằng nghiên cứu điểm bỏ dở và kiểm tra dữ liệu; tiếp theo thử giải pháp trên một tập nhỏ; rồi mở rộng giải pháp có tín hiệu tốt. Mốc ra mắt vẫn hữu ích để phối hợp, nhưng báo cáo cần tách “đã triển khai cho ai” khỏi “người dùng đã thay đổi thế nào”.

Ví dụ, nếu mẫu lịch được phát hành nhưng nhân viên không tham gia, nhóm phải kiểm tra lý do thay vì chỉ tăng số thông báo nhắc. Có thể vấn đề nằm ở quyền truy cập, cách cửa hàng phân công hoặc việc chủ cửa hàng không muốn chia sẻ thông tin. Khi đó đổi giải pháp là hành động đúng với mục tiêu, không phải thất bại vì lệch kế hoạch ban đầu.

### 5.4. Đầu ra hoàn chỉnh: phiếu quyết định và quy tắc nghiệm thu

Phiếu dưới đây hoàn thiện chuỗi từ vấn đề đến triển khai, đọc kết quả và quyết định tiếp theo. Các ngưỡng vận hành là **thỏa thuận giả định của riêng ca học tập**, không phải khuyến nghị áp dụng nguyên xi cho sản phẩm khác.

| Thành phần | Quyết định đã ghi trong phiếu |
|---|---|
| Phạm vi và vấn đề | Tập cố định 1.000 cửa hàng có ít nhất hai thành viên, đến hạn gia hạn quý IV; ưu tiên nút thắt nhân viên chưa cùng vận hành trên lịch chung. Không mở phân khúc chuỗi lớn trong quý III. |
| Liên kết ba cấp | Kinh doanh: 860/1.000 tài khoản gia hạn quý IV. Sản phẩm: 650/1.000 đạt sử dụng cốt lõi bền vững cuối quý III. Kích hoạt: ít nhất 160 tài khoản trong nhóm 550 chưa đạt đầu kỳ chuyển sang đạt. Độ tin cậy: tỷ lệ thao tác thành công đạt 99% trên cửa sổ 28 ngày cuối quý III. |
| Cơ chế đóng góp và điều chưa biết | Mời được nhân viên và giảm lỗi có thể giúp lịch chung trở thành công cụ vận hành thật; giá trị đó có thể hỗ trợ gia hạn. Phỏng vấn và dữ liệu ban đầu chỉ gợi ý cơ chế, chưa loại trừ tác động của nhu cầu, giá hoặc hỗ trợ. |
| Định nghĩa đo | PM và phụ trách dữ liệu khóa danh sách tài khoản tại đầu quý III. Mỗi tài khoản đạt khi thỏa định nghĩa ở mục 5.1 trong bốn tuần trọn vẹn cuối quý; tuần tính từ thứ Hai đến Chủ nhật theo múi giờ Asia/Ho_Chi_Minh. Đếm mỗi tài khoản một lần, loại sự kiện trùng và dữ liệu thử nghiệm. |
| Nguồn và người chịu trách nhiệm | Dữ liệu gia hạn lấy từ hợp đồng, do phụ trách vận hành kinh doanh đối soát. Dữ liệu sử dụng lấy từ nhật ký lịch hẹn gắn mã tài khoản và thành viên, do phụ trách dữ liệu kiểm tra. PM sở hữu kết quả sản phẩm; trưởng từng nhóm điều phối phần đóng góp của nhóm. Chỉ chia sẻ báo cáo tổng hợp cho buổi rà soát. |
| Phụ thuộc phải bàn giao | Trước ngày 15/7 năm N, nhóm Độ tin cậy và phụ trách dữ liệu bàn giao sự kiện tạo/đổi lịch có mã tài khoản, mã thành viên, trạng thái thành công và dấu thời gian. Nhóm Kích hoạt xác nhận đủ trường và không đếm trùng trên bộ dữ liệu đối soát. Nếu chưa nghiệm thu, chưa đọc kết quả thử nghiệm như kết quả KR. |
| Lộ trình và quyền đổi giải pháp | Tháng 7 kiểm tra nguyên nhân và dữ liệu; tháng 8 thử hướng dẫn mời nhân viên trên 100 tài khoản đủ điều kiện trong nhóm 550; chỉ mở rộng sau khi đủ quan sát và đạt quy tắc bên dưới. PM được đổi initiative trong phân khúc và nguồn lực đã duyệt. Đổi đích, mẫu số hoặc phân khúc phải trình người phụ trách kinh doanh, ghi cả bản cũ và lý do. |
| Khoảng trống kế hoạch | 160 tài khoản chuyển sang đạt không bảo đảm đạt 650. Nếu mất 30 tài khoản vốn đạt thì cần thêm 70 tài khoản chuyển sang đạt ngoài 160. PM chưa xác nhận kế hoạch đủ đóng góp; phải bổ sung hướng có căn cứ hoặc thương lượng lại đích, không gán số 70 cho nhóm Độ tin cậy khi chưa có cơ sở. |
| Giới hạn và nhịp rà soát | Hàng tuần xem chất lượng dữ liệu, chuyển trạng thái tài khoản và phụ thuộc. Dừng mở rộng nếu tỷ lệ thao tác thành công dưới 96% trong cửa sổ bảy ngày, yêu cầu hỗ trợ mới vượt 20 yêu cầu/100 tài khoản triển khai/tuần, hoặc có sự cố truy cập trái phép đã xác nhận. Đọc kết quả sản phẩm cuối quý III và gia hạn sau khi đóng sổ quý IV. |

**Bảng quy tắc quyết định cho lần rà soát:**

| Điều kiện đầu vào | Kết luận hợp lệ | Hành động và trách nhiệm |
|---|---|---|
| Dữ liệu đã đối soát, đủ bốn tuần, không vi phạm giới hạn; tập thử có tín hiệu sử dụng tốt hơn mốc trước thử nghiệm | Có tín hiệu đáng tiếp tục khám phá, chưa chứng minh tác động nhân quả hoặc gia hạn | PM cân nhắc mở rộng từng bước nếu đủ sức tải; phụ trách dữ liệu đề xuất nhóm so sánh để kiểm chứng mạnh hơn. |
| Có tín hiệu sử dụng tốt nhưng một giới hạn bị vi phạm | Chưa đạt điều kiện mở rộng an toàn | PM tạm dừng mở rộng; trưởng nhóm liên quan xử lý nguyên nhân và chỉ đề nghị tiếp tục sau khi số đo trở lại giới hạn ở kỳ rà soát kế tiếp. |
| Sự kiện thiếu mã thành viên hoặc cửa sổ quan sát mới có hai tuần | Chưa đủ căn cứ xác nhận tài khoản đạt | Phụ trách dữ liệu sửa đo lường, ghi rõ phần chưa biết; PM không thay chỉ số bằng lượt bấm lời mời. |
| Cuối quý III có 580/1.000 tài khoản đạt, tỷ lệ thao tác thành công 99% | KR nhóm Độ tin cậy đạt; KR sản phẩm 58%, chưa đạt đích 65% | PM báo khoảng thiếu 70 tài khoản, kiểm tra rào cản còn lại và điều chỉnh lộ trình; chưa kết luận KR gia hạn quý IV. |

**Vì sao thiết kế như vậy?**

1. **Khóa tập đo và bốn tuần quan sát:** bảo đảm 450 tài khoản đầu kỳ và 650 tài khoản đích có cùng mẫu số, đồng thời đo sử dụng bền vững thay vì một đợt tăng ngắn ngay khi ra mắt.
2. **Tách kết quả chung khỏi đóng góp nhóm:** giữ được trách nhiệm đối với 160 tài khoản và 99% thao tác thành công mà không cộng hai đơn vị hoặc nhận công cho gia hạn chưa quan sát.
3. **Ghi cả khoảng trống và quyền quyết định:** lãnh đạo nhìn thấy phần đóng góp chưa đủ trước khi cam kết nguồn lực; nhóm vẫn có quyền đổi cách làm mà không âm thầm đổi đích.
4. **Đặt giới hạn trước khi mở rộng:** tín hiệu sử dụng không lấn át chất lượng, sức tải hỗ trợ hoặc quyền riêng tư. Một KR tốt hơn không hợp thức hóa trải nghiệm tệ hơn.

**Nhánh ngoại lệ về phân khúc:** nếu khi kiểm tra phát hiện 40 cửa hàng trong danh sách thực ra chỉ có một thành viên, không loại họ giữa kỳ để làm tỷ lệ tăng. Phụ trách dữ liệu ghi lỗi phân loại, tách báo cáo quan sát cho nhóm này và trình PM cùng người phụ trách kinh doanh xác nhận lại định nghĩa, tập đo, mốc đầu kỳ và đích. Trong thời gian chưa được duyệt, không tuyên bố KR đạt; nếu có bản điều chỉnh, công bố song song số theo định nghĩa gốc và định nghĩa sửa để giữ khả năng đối chiếu.

## 6. Thiết kế chỉ số để các cấp thực sự so được với nhau

### 6.1. Thống nhất tập người dùng và mẫu số

“65% khách hàng sử dụng” không đủ rõ. Cần chỉ ra tính trên khách hàng đang trả phí, khách hàng mới, khách hàng đủ điều kiện hay tập cố định đến hạn gia hạn.

Trong ví dụ, tập 1.000 tài khoản được khóa ở đầu kỳ để theo dõi. Không tự loại tài khoản sử dụng thấp khỏi mẫu số giữa kỳ. Quy tắc xử lý tài khoản đóng cửa, hợp nhất hoặc đổi gói phải được ghi trước và áp dụng nhất quán. Có thể báo cáo thêm phân tích điều chỉnh, nhưng không âm thầm thay định nghĩa để đạt mục tiêu.

### 6.2. Phân biệt kết quả sớm và kết quả trễ

Kết quả sớm là tín hiệu có thể quan sát trước kết quả kinh doanh, chẳng hạn sử dụng lịch chung. Kết quả trễ là kết quả xuất hiện sau đó, như gia hạn. “Sớm” chỉ nói về thời gian quan sát; nó không tự chứng minh chỉ số đó là nguyên nhân.

Cần căn chỉnh thời hạn. Nếu một tính năng chỉ đến tay khách hàng sau ngày họ quyết định gia hạn, không thể dùng nó để giải thích kết quả gia hạn trước đó. Khi chỉ số yêu cầu bốn tuần sử dụng liên tiếp, phải dành đủ thời gian quan sát sau khi triển khai, không lấy số liệu tuần đầu làm kết quả cuối.

### 6.3. Dùng chỉ số bảo vệ

Một chỉ số chính có thể tăng bằng cách gây hại ở nơi khác. Ví dụ, bắt buộc tạo thêm lịch hẹn để qua màn hình thiết lập có thể tăng số lịch nhưng giảm chất lượng dữ liệu.

Vì vậy, bên cạnh kết quả chính, nhóm nên theo dõi các giới hạn liên quan như:

- Tỷ lệ thao tác lỗi hoặc lịch hẹn trùng không xấu đi.
- Mức yêu cầu hỗ trợ phát sinh không vượt khả năng phục vụ đã thống nhất.
- Không tăng lịch hẹn giả, dữ liệu mẫu hoặc hành vi bị ép chỉ để đạt ngưỡng.
- Không làm giảm quyền riêng tư và sự tin cậy để lấy tăng trưởng sử dụng.

Cần định nghĩa ngưỡng, cách đo và cách xử lý khi vi phạm trước khi mở rộng thử nghiệm. Chỉ ghi “không ảnh hưởng chất lượng” là chưa đủ để ra quyết định.

### 6.4. Đo tác động mà không nhận công quá mức

Tài khoản dùng sản phẩm nhiều có thể vốn đã có nhu cầu cao hơn. Vì vậy, việc họ gia hạn nhiều hơn chưa chứng minh rằng tăng sử dụng sẽ tự gây ra tăng gia hạn.

Khi phù hợp, có thể thử nghiệm có nhóm so sánh với cách phân bổ hợp lý, lưu ý đơn vị tài khoản và thời gian theo dõi. Nếu không thể thử nghiệm, dùng phân tích theo phân khúc, diễn biến theo thời gian và nghiên cứu định tính để củng cố hoặc bác bỏ giả thuyết, đồng thời nói rõ giới hạn. Không gắn nhãn “tác động gia tăng” cho một phép so sánh trước và sau còn nhiều yếu tố nhiễu.

## 7. Trách nhiệm, phụ thuộc và liên kết ngang

Mỗi kết quả cần một người chịu trách nhiệm điều phối, nhưng không có nghĩa người đó làm hoặc kiểm soát mọi việc.

| Vai trò | Trách nhiệm trong liên kết |
|---|---|
| Lãnh đạo doanh nghiệp | Chọn ưu tiên, nêu đánh đổi, phân bổ nguồn lực và xử lý xung đột vượt thẩm quyền nhóm |
| PM hoặc người phụ trách sản phẩm | Làm rõ vấn đề, giả thuyết đóng góp, lựa chọn ưu tiên và quyết định điều chỉnh sản phẩm |
| Nhóm đa chức năng | Đề xuất cách tác động, triển khai, đo kết quả và báo sớm giới hạn thực thi |
| Phụ trách dữ liệu | Cùng thống nhất định nghĩa, kiểm tra chất lượng đo lường và giới hạn diễn giải |
| Bán hàng, hỗ trợ, chăm sóc khách hàng | Cung cấp bằng chứng, phối hợp triển khai và làm rõ yếu tố ngoài sản phẩm |

Khi một kết quả phụ thuộc nhiều nhóm, chọn rõ chủ sở hữu kết quả chung và phần đóng góp của từng nhóm. Không ghi cùng một KR vào nhiều bảng rồi xem như đã phân công xong.

Mỗi phụ thuộc quan trọng nên có ít nhất: kết quả cần bàn giao, bên cung cấp, bên nhận, thời điểm cần có, dấu hiệu bị trễ và quyết định dự phòng. Ví dụ, nhóm Kích hoạt cần sự kiện “nhân viên hoàn tất lịch hẹn thật” được đo chính xác trước khi đọc kết quả thử nghiệm. Nếu sự kiện chưa có, nhóm phải đánh dấu kết quả chưa đo được; không thay bằng lượt bấm lời mời rồi tuyên bố đã đạt sử dụng cốt lõi.

Không biến mọi nhóm hỗ trợ thành “chủ sở hữu gia hạn”. Nhóm nền tảng có thể cam kết một năng lực hoặc mức độ tin cậy cụ thể, giải thích năng lực đó mở khóa kết quả nào. Phần đóng góp gián tiếp vẫn có giá trị nếu quan hệ phụ thuộc và bằng chứng được mô tả trung thực.

## 8. Vận hành liên kết trong suốt chu kỳ

Một bản mục tiêu chỉ được mở ở đầu và cuối quý sẽ nhanh chóng lệch khỏi thực tế. Nhịp rà soát nên phù hợp tốc độ biến động của sản phẩm, không nhất thiết giống nhau cho mọi nhóm.

Trong buổi rà soát ngắn, tập trung vào năm câu hỏi:

1. Chỉ số đã thay đổi thế nào, với định nghĩa và chất lượng dữ liệu ra sao?
2. Điều gì mới cho thấy giả thuyết đóng góp mạnh lên hoặc yếu đi?
3. Phụ thuộc hoặc xung đột nào đang cản kết quả?
4. Giải pháp nào cần tiếp tục, đổi hướng hoặc dừng?
5. Có cần quyết định nguồn lực hoặc thay đổi mục tiêu ở cấp cao hơn không?

**Đổi initiative** thường có thể là quyền của nhóm nếu vẫn trong phạm vi và giới hạn đã thống nhất. **Đổi mục tiêu, đối tượng khách hàng hoặc cách tính KR** cần được xem xét ở cấp có trách nhiệm, ghi lý do và giữ lại mốc cũ để giải thích tiến triển. Không sửa đích âm thầm chỉ vì sắp hết chu kỳ.

Cuối chu kỳ, đánh giá riêng ba mặt: mức đạt kết quả, chất lượng thực thi và điều đã học về cơ chế đóng góp. Một thử nghiệm không đạt đích nhưng bác bỏ giả thuyết quan trọng có thể giúp tránh đầu tư sai tiếp; điều đó có giá trị học hỏi nhưng không biến KR chưa đạt thành đã đạt.

Không dùng riêng điểm OKR để kết luận năng lực cá nhân. Nếu biến mọi mục tiêu thành thước thưởng phạt cứng, nhóm có động cơ chọn đích dễ, che rủi ro hoặc tối ưu chỉ số cục bộ thay vì hợp tác.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Mọi nhóm đều có KR “tăng doanh thu 20%” | Không rõ ai tác động qua cơ chế nào | Giữ kết quả kinh doanh chung; giao Kích hoạt kết quả gần như ít nhất 160/550 tài khoản chưa đạt chuyển sang đạt cuối quý III, kèm giả thuyết đóng góp. |
| KR là “phát hành 5 tính năng” | Chỉ đo đầu ra, không biết người dùng được lợi gì | Trong ca lịch hẹn, dùng KR sản phẩm 650/1.000 tài khoản đạt sử dụng cốt lõi cuối quý III; đưa tính năng vào danh sách phương án được thử và thay đổi. |
| Ghép một tính năng sẵn có vào mọi mục tiêu | Lý do được viết sau quyết định, dễ chọn sai nút thắt | Kiểm tra điểm nhân viên bỏ dở và lý do không dùng lịch chung; so sánh sửa quyền truy cập với hướng dẫn mời trước khi chọn giải pháp. |
| Cộng các tỷ lệ có mẫu số khác nhau | Tạo ra con số đóng góp không có nghĩa | Cân đối tài khoản bằng `450 + 160 - 30 = 580`; báo tỷ lệ thao tác thành công 99% riêng, không cộng vào tỷ lệ tài khoản sử dụng. |
| Nhóm đạt chỉ số nhưng khách hàng khó chịu hơn | Thiếu giới hạn hoặc đang tối ưu đại diện sai | Trong ca mẫu, dừng mở rộng khi hỗ trợ vượt 20 yêu cầu/100 tài khoản/tuần; kiểm tra hành vi bị ép tạo lịch và chất lượng dữ liệu trước khi tiếp tục. |
| Nhóm nào cũng nghĩ nhóm khác phụ trách đo | Không có chủ sở hữu kết quả và phụ thuộc rõ | Chỉ định phụ trách dữ liệu đối soát sự kiện, Kích hoạt nghiệm thu trước 15/7 và PM ghi nhận chậm bàn giao; thiếu dữ liệu thì báo chưa đo được. |
| Quý này làm xong, quý này bắt buộc thấy gia hạn | Bỏ qua độ trễ giữa can thiệp và kết quả | Đọc sử dụng sau đủ bốn tuần trọn vẹn ở cuối quý III; chỉ đọc gia hạn của tập đến hạn sau khi đóng sổ quý IV. |
| Mỗi tuần có thêm một mục tiêu mới | Không còn lựa chọn ưu tiên thực sự, mọi cam kết tranh cùng nguồn lực | Khi nhận tính năng chuỗi lớn, yêu cầu người phụ trách kinh doanh quyết định phần việc cửa hàng nhỏ nào dừng hoặc giảm nguồn lực, rồi ghi tác động lên đích và lịch rà soát. |

## 9. Mẫu ghi quyết định liên kết

Mẫu sau là tài liệu làm việc ngắn, không phải biểu mẫu bắt buộc cho mọi tổ chức. Giá trị nằm ở các quyết định được làm rõ, không ở việc điền đủ ô.

```text
Kết quả doanh nghiệp cần hỗ trợ:
Khách hàng / phân khúc và vấn đề ưu tiên:
Kết quả sản phẩm được chọn:
Giả thuyết đóng góp và bằng chứng hiện có:
Kết quả nhóm chịu trách nhiệm:
Chỉ số, đơn vị, tập đo, mốc ban đầu, đích, thời hạn:
Nguồn dữ liệu và người phụ trách định nghĩa:
Độ trễ dự kiến giữa hành động và kết quả:
Giới hạn không được đánh đổi:
Phụ thuộc, chủ sở hữu và thời điểm cần:
Những phương án sẽ thử, không phải cam kết tính năng cố định:
Tín hiệu khiến nhóm đổi hướng hoặc dừng:
Quyền quyết định và thời điểm rà soát:
Điều chưa chọn làm trong chu kỳ này:
```

Sau khi điền, thử bỏ phần initiative rồi đọc lại. Nếu không còn hiểu nhóm muốn tạo ra thay đổi gì, bản liên kết vẫn đang xoay quanh giải pháp thay vì kết quả.

## Bài thực hành

Các bài độc lập với nhau; số liệu đều giả định. Bài 2 giữ tình huống lịch hẹn để luyện đối chiếu nhiều cấp, không dùng số của bài khác cộng vào ca này.

### Bài 1. Phân loại và nối chuỗi kết quả

Một sản phẩm đặt vật tư cho cửa hàng có bốn phát biểu: (a) “giúp cửa hàng bổ sung vật tư đúng lúc”; (b) “tỷ lệ cửa hàng có ít nhất một đơn đặt lại hợp lệ trong cửa sổ 30 ngày tăng từ 32% lên 40% trong quý II, trên tập cố định 500 cửa hàng trả phí đầu quý”; (c) “phát hành nút đặt lại đơn”; (d) “giữ nhiều cửa hàng trả phí hơn ở kỳ gia hạn quý III”. Nhóm chưa có bằng chứng rằng nút đặt lại là nguyên nhân chính khiến khách hàng quay lại.

**Đầu ra:** Phân loại từng phát biểu thành Objective, KR hoặc initiative và nêu cấp phù hợp. Viết một câu giả thuyết nối (b) với (d), chỉ ra một giả định cần kiểm tra và một dữ kiện còn thiếu để biến (d) thành KR đo được.

### Bài 2. Tính đóng góp và báo cáo đúng bằng chứng

Trong tình huống lịch hẹn, tập cố định có 1.000 tài khoản, đích cuối quý III là 65%. Đầu quý có 450 tài khoản đạt sử dụng cốt lõi bền vững. Cuối quý, nhóm Kích hoạt ghi nhận 160 tài khoản ban đầu chưa đạt nay đã đạt. Trong 450 tài khoản ban đầu, 30 tài khoản không còn đạt. Chưa có tài khoản chuyển từ chưa đạt sang đạt nào ngoài 160 tài khoản nói trên. Nhóm Độ tin cậy đã đạt tỷ lệ thao tác thành công 99% và nói rằng mục tiêu sử dụng 65% chắc chắn cũng đã xong.

**Đầu ra:** Trả lời đủ năm ý:

1. Tính số lượng và tỷ lệ tài khoản đạt cuối quý. Khoảng cách tới đích 65% là bao nhiêu?
2. Vì sao kết quả 99% không đủ để kết luận mục tiêu sản phẩm đã đạt?
3. Đề xuất một câu giả thuyết nối kết quả của nhóm Độ tin cậy với mục tiêu sử dụng. Nêu một yếu tố có thể làm giả thuyết sai.
4. Lãnh đạo muốn bổ sung một tính năng cho chuỗi cửa hàng lớn ngay trong quý. PM cần làm rõ đánh đổi nào trước khi nhận việc?
5. Viết lại câu “đã phát hành mẫu lịch nên mục tiêu gia hạn đã hoàn thành” thành một báo cáo đúng mức bằng chứng.

### Bài 3. Xử lý mẫu số và thời gian quan sát ở biên

Một nhóm đo mục tiêu 60% tài khoản dùng lịch chung bốn tuần liên tiếp, trên tập cố định 400 tài khoản đủ điều kiện đã khóa đầu tháng. Cuối kỳ có 220 tài khoản xác nhận đạt và 160 tài khoản xác nhận chưa đạt. Còn 20 tài khoản bị thiếu sự kiện trong một tuần do lỗi thu thập nên chưa thể phân loại. Quản lý đề nghị bỏ 20 tài khoản này khỏi mẫu số và tính `220/380`. Một đợt triển khai bổ sung mới có hai tuần dữ liệu cũng được đề nghị coi là “đạt bốn tuần” vì xu hướng đang tốt. Ngưỡng thành viên và định nghĩa sử dụng không đổi.

**Đầu ra:** Lập báo cáo ba trạng thái đạt/chưa đạt/chưa biết trên tập gốc; tính khoảng tỷ lệ có thể đạt nếu khôi phục được dữ liệu của 20 tài khoản, so với đích. Viết hai quy tắc chặn kết luận sai và chỉ rõ ai cần xử lý dữ liệu trước khi chấm KR.

### Bài 4. Thiết kế bản liên kết có xung đột nguồn lực

Một sản phẩm hóa đơn muốn tỷ lệ gia hạn của tập cố định 600 doanh nghiệp nhỏ đến hạn quý IV tăng từ mốc tham chiếu 75% lên 82%. Ở đầu quý III, 240/600 doanh nghiệp đạt định nghĩa sử dụng cốt lõi: gửi ít nhất một hóa đơn hợp lệ trong từng tuần của bốn tuần trọn vẹn trước mốc đo. Đích sản phẩm dự kiến là 360/600 vào cuối quý III, cũng theo cửa sổ bốn tuần trọn vẹn với cùng định nghĩa. Nhóm Kích hoạt ước tính có thể giúp 100 doanh nghiệp chưa đạt chuyển sang đạt, trong khi kế hoạch vẫn phải dự phòng 20 doanh nghiệp vốn đạt sẽ rơi xuống chưa đạt. Nhóm Nền tảng cần hai tuần để bàn giao đo lường cho thử nghiệm. Nhóm cũng được yêu cầu làm tính năng cho khách hàng lớn, lấy đi một nửa năng lực quý III nhưng chưa có bằng chứng giúp phân khúc doanh nghiệp nhỏ.

**Đầu ra:** Viết phiếu quyết định tối đa 12 dòng gồm liên kết ba cấp, ít nhất một KR nhóm phù hợp, giả thuyết, khoảng trống đóng góp, phụ thuộc có hạn bàn giao, hai chỉ số bảo vệ đo được, nhịp rà soát và người có quyền giải quyết xung đột. Nêu lựa chọn ưu tiên và điều kiện khiến bạn thay đổi lựa chọn. Không tự biến ước tính 100 thành kết quả bảo đảm.

### Đáp án gợi ý cho bài thực hành

<details>
<summary>Mở đáp án Bài 1–4 sau khi tự làm</summary>

**Bài 1.** (a) là Objective sản phẩm vì nêu giá trị cửa hàng cần nhận; (b) là KR sản phẩm vì có tập đo, mốc đầu, đích và thời hạn; (c) là initiative của nhóm thực thi vì chỉ là một cách tác động; (d) là hướng Objective doanh nghiệp vì chưa có định lượng. Có thể viết: “Nếu nhiều cửa hàng đặt lại trong 30 ngày nhờ giải quyết tốt nhu cầu bổ sung vật tư, họ có thể nhận giá trị thường xuyên hơn và sẵn sàng gia hạn quý III.” Giả định cần kiểm tra là đơn đặt lại giải quyết nhu cầu thật, không chỉ do khuyến mại ngắn hạn. Để viết KR gia hạn còn thiếu mốc ban đầu hoặc đích cụ thể, định nghĩa tập đến hạn và quy tắc tính gia hạn; không dùng ngay mẫu số 500 nếu chưa xác nhận cùng tập đến hạn.

**Bài 2.**

1. Số đạt cuối quý là `450 + 160 - 30 = 580`, tương ứng `58%`. Đích là 650 tài khoản nên còn thiếu 70 tài khoản, tương ứng 7 điểm phần trăm. Không nhầm 70 với 40 vì phải tính cả phần mất đi từ nhóm ban đầu.
2. Hai chỉ số khác đơn vị và đo hai hiện tượng khác nhau. Thao tác thành công hỗ trợ trải nghiệm nhưng không bảo đảm khách hàng có nhu cầu, mời nhân viên hoặc dùng liên tục đủ bốn tuần. Cũng không được dùng thành tích của một nhóm thay cho số đo kết quả chung.
3. Ví dụ: “Nếu cửa hàng ít gặp lỗi tạo và đổi lịch hơn, họ có thể duy trì lịch chung thường xuyên hơn, từ đó tăng số tài khoản đạt sử dụng cốt lõi.” Giả thuyết có thể sai nếu trở ngại chính là nhân viên không có quyền truy cập, không phải lỗi thao tác.
4. Cần làm rõ chiến lược phân khúc có đổi hay không, kết quả nào sẽ bị giảm nguồn lực, phụ thuộc nào bị trễ, ai quyết định và ảnh hưởng dự kiến lên mục tiêu hiện tại. Không nhận thêm việc mà giữ nguyên mọi cam kết như thể không có chi phí cơ hội.
5. Ví dụ: “Mẫu lịch đã được triển khai cho tập khách hàng đã thống nhất. Tại thời điểm rà soát, tỷ lệ sử dụng cốt lõi đạt 58%, còn cách đích 7 điểm phần trăm. Kết quả gia hạn quý IV chưa đủ thời gian quan sát; chưa thể kết luận tác động của mẫu lịch lên gia hạn.”

**Bài 3.** Báo cáo trên 400 tài khoản: xác nhận đạt `220/400 = 55%`; xác nhận chưa đạt `160/400 = 40%`; chưa biết `20/400 = 5%`. Khoảng tỷ lệ cuối có thể xác nhận sau khi khôi phục dữ liệu là từ `220/400 = 55%` đến `240/400 = 60%`. Đích 60% chỉ có thể đạt nếu cả 20 tài khoản chưa biết đều thực sự đạt; hiện tại chưa được tuyên bố đạt. `220/380 ≈ 57,9%` đổi mẫu số và che phần thiếu dữ liệu nên không thay báo cáo chính.

- Quy tắc 1: dữ liệu thiếu được gắn trạng thái “chưa biết”, giữ mẫu số gốc; phụ trách dữ liệu khôi phục, loại trùng và đối soát trước khi PM chấm KR. Nếu không thể khôi phục, ghi giới hạn đo lường và không tự suy đoán phần thiếu.
- Quy tắc 2: chỉ xác nhận đạt khi đủ bốn tuần theo định nghĩa đã khóa; hai tuần là tín hiệu sớm, không phải kết quả cuối. PM phải dành đủ cửa sổ quan sát hoặc công khai điều chỉnh lịch đọc kết quả theo thẩm quyền.

**Bài 4.** Một phiếu 11 dòng có thể là:

1. Kinh doanh: mục tiêu gia hạn quý IV là `82% × 600 = 492` doanh nghiệp; 75% chỉ là mốc tham chiếu, chưa phải đối chứng nhân quả.
2. Sản phẩm: tăng từ 240 lên 360/600 doanh nghiệp đạt định nghĩa sử dụng cốt lõi cuối quý III, giữ nguyên tập đo và bốn tuần quan sát.
3. Nhóm Kích hoạt đề xuất KR: ít nhất 100 doanh nghiệp chưa đạt đầu quý chuyển sang đạt cuối quý III; đây là đích cần thẩm định tính khả thi, không phải kết quả đã có.
4. Giả thuyết: gửi hóa đơn hợp lệ đều đặn giúp doanh nghiệp nhận giá trị vận hành và có thể hỗ trợ gia hạn; cần kiểm chứng nhu cầu thật và ảnh hưởng của giá.
5. Cân đối dự kiến: `240 + 100 - 20 = 320`; còn thiếu 40 để đạt 360 nên chưa thể duyệt kế hoạch là đủ đóng góp.
6. Phụ thuộc: trưởng nhóm Nền tảng bàn giao sự kiện hóa đơn hợp lệ cho phụ trách dữ liệu và Kích hoạt vào cuối tuần 2 quý III; đối soát xong mới đọc thử nghiệm.
7. Giới hạn 1, giả định đề xuất: tỷ lệ gửi hóa đơn lỗi không quá 1% tổng lượt gửi trong cửa sổ bảy ngày; vượt ngưỡng thì dừng mở rộng và xử lý lỗi.
8. Giới hạn 2, giả định đề xuất: không quá 15 yêu cầu hỗ trợ mới/100 doanh nghiệp triển khai/tuần; vượt ngưỡng thì giảm nhịp triển khai và xử lý nguyên nhân.
9. PM cùng dữ liệu rà soát hàng tuần, xem số chuyển sang đạt, số rơi xuống chưa đạt và độ tin cậy của giả thuyết; đọc đủ bốn tuần cuối quý.
10. Ưu tiên giữ nguồn lực cho doanh nghiệp nhỏ và giải quyết khoảng thiếu 40; tạm hoãn tính năng khách hàng lớn vì chưa có bằng chứng phục vụ mục tiêu đã chọn.
11. Người phụ trách kinh doanh quyết định nếu thay phân khúc hoặc nguồn lực; chỉ thay lựa chọn khi có bằng chứng cơ hội mới đáng đánh đổi và đã ghi lại tác động lên đích, phụ thuộc, mốc cũ.

Giới hạn 1% và 15 yêu cầu là đề xuất trong đáp án, cần đối chiếu baseline và sức tải thật trước khi dùng. Các phiếu khác vẫn hợp lệ nếu giữ đúng số học, không nhận công quá mức và thể hiện rõ đánh đổi.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao nhóm có thể liên kết trực tiếp với mục tiêu sản phẩm mà không cần tạo OKR cho mọi tầng quản lý?
2. Một chỉ số xuất hiện trước gia hạn có tự trở thành nguyên nhân của gia hạn không? Vì sao?
3. Khi nào hai nhóm có thể cùng đóng góp cho một kết quả mà không bị tính hai lần thành tích?
4. Khác biệt giữa đổi initiative và đổi mẫu số KR là gì đối với quyền quyết định và khả năng so sánh?
5. Vì sao một mục tiêu nền tảng hoặc bảo mật vẫn có thể được ưu tiên dù chưa quy đổi được thành số doanh thu cụ thể?
6. Nếu KR chính đạt nhưng giới hạn chất lượng bị vi phạm, nhóm nên báo cáo và hành động thế nào?

### Đáp án gợi ý cho câu hỏi tự kiểm tra

<details>
<summary>Mở đáp án Câu hỏi 1–6</summary>

1. Liên kết dựa trên cơ chế đóng góp và khả năng tác động, không phải số tầng tổ chức. Tạo thêm tầng khi không có quyết định khác biệt chỉ tăng chi phí phối hợp và dễ dẫn đến sao chép chỉ tiêu.
2. Không. Đó mới là tín hiệu sớm về thời gian; khách hàng có nhu cầu cao có thể vừa dùng nhiều vừa gia hạn nhiều. Cần bằng chứng phù hợp, chẳng hạn thử nghiệm có nhóm so sánh, trước khi khẳng định tác động nhân quả.
3. Khi có một định nghĩa và số đo kết quả chung, người điều phối rõ ràng, cùng phần đóng góp và phụ thuộc của từng nhóm. Tài khoản hoặc hiệu ứng chồng lặp phải được nhận diện; không cộng tổng số do mỗi nhóm tự nhận nếu cùng đối tượng.
4. Đổi initiative là thay cách tác động, thường nằm trong quyền của nhóm nếu không đổi phạm vi và giới hạn. Đổi mẫu số làm thay nghĩa chỉ số và mốc so sánh, nên phải được cấp có trách nhiệm xem xét, ghi phiên bản cũ và lý do thay đổi.
5. Công việc đó có thể bảo vệ giá trị hiện có, giảm rủi ro hoặc mở khóa năng lực cần thiết. Cần chỉ rõ rủi ro/năng lực, kết quả đo được và phụ thuộc được phục vụ, thay vì gán một mức doanh thu chưa có căn cứ.
6. Báo cả mức đạt KR lẫn vi phạm, không tuyên bố thành công trọn vẹn hoặc tiếp tục mở rộng mặc định. Áp dụng quy tắc dừng/khắc phục đã thống nhất, xác minh lại giới hạn rồi mới xét tiếp tục vì giá trị người dùng không chỉ nằm ở một con số.

</details>

## Checklist nghiệm thu

- [ ] Mỗi mục tiêu doanh nghiệp, sản phẩm và nhóm nêu được thay đổi cần đạt, không chỉ tên dự án hoặc tính năng.
- [ ] Mỗi mũi tên đóng góp có cơ chế giải thích, giả định và bằng chứng hoặc phần chưa biết được ghi rõ.
- [ ] Mỗi KR có đơn vị, tử số, mẫu số hoặc tập đo, baseline, đích, thời hạn và nguồn dữ liệu đủ để người khác tính lại.
- [ ] Các số chuyển từ chưa đạt sang đạt và từ đạt sang chưa đạt đã được cân đối, không cộng chồng đóng góp của nhiều nhóm.
- [ ] Khoảng trống giữa đóng góp dự kiến và đích chung được ghi thành quyết định cần xử lý, không được coi là tự biến mất.
- [ ] Cửa sổ quan sát đủ cho định nghĩa sử dụng và xuất hiện trước kết quả trễ cần giải thích.
- [ ] Tài khoản không phù hợp phân khúc và dữ liệu thiếu có quy tắc xử lý; không âm thầm loại khỏi mẫu số giữa kỳ.
- [ ] Mỗi giới hạn chất lượng hoặc an toàn có số đo, ngưỡng, người xử lý và hành động khi vi phạm.
- [ ] Phụ thuộc liên nhóm có bên giao, bên nhận, điều kiện nghiệm thu, hạn bàn giao và cách báo chậm.
- [ ] Người điều phối kết quả chung và người có quyền đổi mục tiêu/phân khúc được nêu tên vai trò rõ ràng.
- [ ] Báo cáo tách phát hành, hành vi sử dụng và gia hạn; không khẳng định quan hệ nhân quả từ tương quan hoặc trước–sau đơn giản.
- [ ] Nhịp rà soát và tiêu chí đổi/dừng initiative đã thống nhất; thay đổi chỉ số hoặc đích giữ được lịch sử so sánh.

## Kết luận

Liên kết mục tiêu doanh nghiệp, sản phẩm và nhóm thực thi không phải việc sao chép OKR từ cấp trên xuống. Đó là xây dựng một chuỗi giả thuyết đóng góp có thể kiểm tra, giao trách nhiệm phù hợp với khả năng tác động và giữ các nhóm cùng tối ưu giá trị cho khách hàng.

Một liên kết đủ tốt giúp trả lời được ba câu hỏi ngay khi có yêu cầu mới hoặc số liệu xấu đi: **Kết quả nào đang được phục vụ? Vì sao công việc này có thể tạo ra kết quả đó? Bằng chứng nào khiến chúng ta tiếp tục hoặc đổi hướng?**

## Tài liệu tham khảo

1. [Microsoft Learn — Align your OKRs to deliver transparency, visibility, and accountability](https://learn.microsoft.com/en-us/viva/goals/viva-goals-healthy-okr-program/align-okrs-overview). Tra cứu cách kết hợp liên kết từ trên xuống, từ dưới lên và liên kết ngang; mục tiêu nhóm hỗ trợ chứ không nhất thiết giống hệt mục tiêu cấp trên. Dùng phần nguyên lý liên kết, không coi bài học này là hướng dẫn triển khai phần mềm Viva Goals.
2. [Atlassian Team Playbook — Objectives and Key Results](https://www.atlassian.com/team-playbook/plays/okrs). Tra cứu quy trình nhóm xác định Objective, diễn đạt KR, chọn ưu tiên và theo dõi kết quả theo chu kỳ.
3. [What Matters — Top-Down OKRs: Cascading](https://www.whatmatters.com/okrs-explained/top-down-okrs-cascading). Tra cứu cách truyền định hướng giữa các cấp và xây mạng lưới đóng góp thay vì buộc bản đồ mục tiêu trùng sơ đồ tổ chức; đây là nguồn thực hành từ đội ngũ của tác giả *Measure What Matters*.
