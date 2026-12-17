# Trình bày đề xuất bằng vấn đề, bằng chứng, lựa chọn và đánh đổi

> **Trọng tâm bài học:** biến một ý tưởng sản phẩm thành yêu cầu quyết định có vấn đề cụ thể, bằng chứng kiểm tra được, lựa chọn so sánh công bằng và đánh đổi minh bạch. **Nguyên tắc cốt lõi:** tách quan sát khỏi diễn giải và dự báo; chỉ xin mức cam kết mà bằng chứng hiện có đủ sức hỗ trợ, đồng thời nêu điều kiện khiến nhóm phải đổi hướng.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Viết yêu cầu quyết định nêu đúng người có thẩm quyền, nguồn lực, giới hạn và thời hạn.
- Phân loại một phát biểu thành quan sát, diễn giải hoặc dự báo, kèm giới hạn bằng chứng.
- Lập ma trận ít nhất ba lựa chọn bằng cùng tiêu chí, có phương án giữ nguyên hoặc hoãn.
- Tính đúng tỷ lệ kích hoạt, điểm phần trăm và mức tăng tương đối từ cùng mẫu số.
- Soạn bản đề xuất ngắn có chi phí cơ hội, điều kiện không được vi phạm và quy tắc xem xét lại.

Một đề xuất sản phẩm không chỉ nhằm làm cho người nghe đồng ý với một tính năng. Nó phải giúp những người chịu trách nhiệm về kinh doanh, thiết kế, kỹ thuật và vận hành đưa ra một quyết định có căn cứ: **giải quyết vấn đề nào, dựa trên điều gì, chọn cách nào và chấp nhận mất gì**.

Trong quản lý sản phẩm, chất lượng của cuộc trình bày thể hiện ở khả năng ra quyết định sau cuộc họp, không phải ở số trang hay mức độ bóng bẩy của slide. Người nghe cần biết phần nào đã được quan sát, phần nào còn là giả thuyết và quyết định nào đang được yêu cầu ở họ.

Bài học này hướng dẫn cách tổ chức một đề xuất theo bốn thành phần: vấn đề, bằng chứng, lựa chọn và đánh đổi. Tình huống xuyên suốt là ví dụ giả định nhằm luyện cách lập luận; các con số không phải chuẩn ngành hay dữ liệu của một doanh nghiệp có thật.

## 1. Bắt đầu từ quyết định cần có, không bắt đầu từ danh sách tính năng

Trước khi soạn nội dung, hãy hoàn thành câu:

> Sau buổi trao đổi, tôi cần ai quyết định điều gì, trong giới hạn nào và trước thời điểm nào?

Một yêu cầu quá rộng như “xin ý kiến về onboarding” khiến mỗi người thảo luận theo một hướng. Một yêu cầu cụ thể hơn là:

> Xin người phụ trách sản phẩm phê duyệt dùng tối đa ba tuần công kỹ sư để thử nghiệm việc cho chủ cửa hàng bỏ qua bước mời nhân viên, thay cho hạng mục chỉnh dashboard trong đợt phát triển tới.

Câu này làm rõ cả tài nguyên được xin lẫn công việc bị dời. Tuy nhiên, quyền quyết định phải được xác nhận theo cách tổ chức thực tế của nhóm; chức danh Product Manager không tự động đồng nghĩa với quyền duyệt mọi thay đổi về nhân sự hoặc cam kết với khách hàng.

### Bản đồ quyết định tối thiểu

| Thành phần | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Quyết định | Cần chọn vấn đề, cách giải, ngân sách hay phát hành? | Có dành năng lực cho một thử nghiệm onboarding không? |
| Người quyết định | Ai có quyền chấp thuận trong phạm vi này? | Người phụ trách sản phẩm, sau khi thống nhất năng lực với kỹ thuật |
| Người cung cấp đầu vào | Ai biết rủi ro hoặc bằng chứng quan trọng? | Thiết kế, phân tích dữ liệu, hỗ trợ, kỹ thuật |
| Ranh giới | Điều gì được và không được thay đổi? | Đổi thứ tự onboarding, không đổi quyền truy cập |
| Thời hạn | Khi nào quyết định bắt đầu ảnh hưởng kế hoạch? | Trước buổi chốt phạm vi đợt phát triển tiếp theo |

Nếu cuộc họp chỉ nhằm khám phá vấn đề, hãy nói rõ chưa xin duyệt giải pháp. Nếu đang xin phát hành rộng, không dùng bằng chứng chỉ đủ cho việc thử nghiệm để tạo cảm giác rằng mọi rủi ro đã được kiểm chứng.

### Sơ đồ từ ý tưởng tới quyết định có thể xem xét lại

```mermaid
flowchart TD
    A["Xác định quyết định và người có thẩm quyền"] --> B["Phát biểu vấn đề của người dùng"]
    B --> C["Tách quan sát, diễn giải và dự báo"]
    C --> D{"Bằng chứng đủ cho mức cam kết đang xin?"}
    D -->|Chưa| E["Thu hẹp đề xuất hoặc bổ sung bằng chứng"]
    E --> C
    D -->|Đủ| F["So lựa chọn và chỉ rõ chi phí cơ hội"]
    F --> G{"Ràng buộc và điều kiện bắt buộc có đạt?"}
    G -->|Không| H["Đổi phạm vi, hoãn hoặc xin lại quyết định"]
    H --> F
    G -->|Có| I["Ghi quyết định, chủ trách nhiệm và cách kiểm chứng"]
    I --> J["Xem lại theo kết quả và điều kiện đổi hướng"]
    J --> B
```

Nhánh quay lại không phải dấu hiệu trình bày thất bại. Nếu chưa xác nhận cam kết với khách hàng hoặc dữ liệu đang sai, thu hẹp quyết định còn tốt hơn xin duyệt triển khai bằng một tiền đề chưa đúng.

## 2. Trình bày vấn đề bằng khoảng cách giữa thực tế và kết quả mong muốn

Một vấn đề tốt mô tả khó khăn của một nhóm người dùng và hệ quả đối với mục tiêu sản phẩm. Nó không lén cài sẵn giải pháp.

- **Tên tính năng:** “Cần thêm nút Bỏ qua.”
- **Triệu chứng:** “Nhiều người không hoàn thành onboarding.”
- **Phát biểu vấn đề:** “Một phần chủ cửa hàng mới dừng ở bước mời nhân viên trước khi tạo đơn đầu tiên. Luồng hiện tại yêu cầu họ thực hiện một việc chưa cần thiết để trải nghiệm giá trị cốt lõi.”

Câu cuối vẫn chứa một cách giải thích cần kiểm chứng: việc mời nhân viên có thể chưa cần thiết với một số người. Vì vậy, nên tách quan sát khỏi giả thuyết nguyên nhân thay vì trình bày cả hai như sự thật đã được chứng minh.

### Mẫu phát biểu vấn đề

> Với **[nhóm người dùng]**, khi **[bối cảnh/công việc]**, chúng ta quan sát thấy **[trở ngại]**. Điều này ảnh hưởng đến **[kết quả người dùng]** và có liên quan đến **[mục tiêu sản phẩm]**. Giả thuyết hiện tại là **[nguyên nhân có thể tác động]**, nhưng còn thiếu **[điều chưa biết]**.

Bốn kiểm tra giúp phát biểu không bị quá rộng:

1. **Có người dùng cụ thể:** người mới hay người quay lại, chủ tài khoản hay nhân viên?
2. **Có công việc thực tế:** họ muốn hoàn tất việc gì, không chỉ muốn bấm màn hình nào?
3. **Có ranh giới:** kênh, phiên bản hoặc thời đoạn nào đang được xem xét?
4. **Có hệ quả:** khó khăn này làm giảm giá trị nào hoặc gây thêm chi phí nào?

Không nên mở đầu bằng “đối thủ có tính năng này” rồi coi đó là bằng chứng về vấn đề. Tính năng của đối thủ có thể là một tín hiệu để tìm hiểu, nhưng không thay thế việc hiểu người dùng của sản phẩm mình.

## 3. Dùng bằng chứng để thu hẹp bất định, không để trang trí cho ý kiến

Bằng chứng có thể đến từ hành vi sử dụng, quan sát tác vụ, phỏng vấn, phản hồi hỗ trợ hoặc kết quả thử nghiệm. Các nguồn trả lời những câu hỏi khác nhau:

| Nguồn | Giúp trả lời | Điều không tự chứng minh được |
|---|---|---|
| Dữ liệu hành vi | Bao nhiêu người làm gì, ở đâu trong hành trình? | Vì sao họ làm vậy |
| Phỏng vấn và quan sát | Người dùng hiểu, mong đợi và vướng điều gì? | Tỷ lệ của hiện tượng trong toàn bộ thị trường |
| Yêu cầu hỗ trợ | Vấn đề nào khiến người dùng chủ động tìm trợ giúp? | Mọi người gặp vấn đề đều đã liên hệ hỗ trợ |
| Thử nghiệm có đối chứng phù hợp | Thay đổi có tạo khác biệt so với đối chứng không? | Tác động sẽ giống nhau ở mọi phân khúc và thời điểm |
| Ý kiến từ đội kinh doanh | Cam kết, cơ hội hoặc trở ngại nào đang xuất hiện? | Cơ hội đó đại diện cho toàn bộ người dùng |

### Ba lớp phải phân biệt

- **Quan sát:** những gì được ghi nhận, có nguồn và phạm vi rõ ràng.
- **Diễn giải:** lời giải thích có thể đúng cho quan sát đó.
- **Dự báo:** điều ta nghĩ sẽ xảy ra nếu chọn một hành động.

Ví dụ:

> Quan sát: 260 trong 800 cửa hàng đã tới bước mời nhân viên không đi tiếp qua bước đó trong cửa sổ theo dõi. Diễn giải: yêu cầu mời người khác có thể là trở ngại với chủ cửa hàng muốn thử một mình. Dự báo: cho bỏ qua bước này có thể giúp tăng số cửa hàng tạo được đơn đầu tiên.

Không được rút gọn thành “260 cửa hàng bỏ sản phẩm vì thiếu nút Bỏ qua”. Dữ liệu điểm dừng chưa xác định đầy đủ nguyên nhân; người dùng cũng có thể thiếu thời gian, gặp lỗi hoặc chưa thấy giá trị ở sản phẩm.

### Ghi chất lượng bằng chứng ngay cạnh kết luận

Một dữ kiện dùng trong đề xuất nên có ít nhất:

- Nguồn và người phụ trách truy xuất hoặc kiểm tra.
- Khoảng thời gian thu thập.
- Mẫu số, điều kiện được tính và định nghĩa sự kiện.
- Giới hạn đáng chú ý: mẫu nhỏ, thiên lệch tuyển người, thiếu sự kiện hoặc ảnh hưởng của chiến dịch khác.

Khi bằng chứng mâu thuẫn, không chỉ chọn nguồn ủng hộ đề xuất. Ví dụ, nếu chủ cửa hàng một người muốn bỏ qua lời mời nhưng chuỗi cửa hàng muốn thiết lập đội ngũ ngay, giải pháp có thể cần hai đường đi chứ không phải xóa bước mời cho tất cả.

## 4. Tình huống xuyên suốt: đề xuất thay đổi onboarding

Giả sử nhóm quản lý một sản phẩm SaaS giúp cửa hàng nhỏ quản lý đơn hàng. Mục tiêu quý là tăng số cửa hàng mới chạm được giá trị cốt lõi, được đo bằng việc tạo đơn hàng thật đầu tiên trong bảy ngày đầu.

**Quy ước dữ liệu trong ví dụ:** một cửa hàng là một tài khoản doanh nghiệp đủ điều kiện; chỉ xét luồng chủ tài khoản trên web. “Đơn hàng thật” không gồm dữ liệu mẫu và tài khoản nội bộ, được ghi nhận bằng cùng một quy tắc sự kiện ở mọi phương án. Những con số dưới đây là giả định của bài tập.

### Dữ kiện hiện có

Cohort gồm 1.000 cửa hàng đăng ký trong bốn tuần liên tiếp; khi trích xuất, tất cả đã có đủ bảy ngày để được theo dõi:

| Hành trình trong bảy ngày đầu | Số cửa hàng |
|---|---:|
| Đăng ký đủ điều kiện | 1.000 |
| Chưa tới bước mời nhân viên | 200 |
| Đã tới bước mời nhân viên | 800 |
| Tới nhưng chưa đi qua bước mời nhân viên | 260 |
| Đã đi qua bước mời nhân viên | 540 |
| Trong nhóm đã đi qua, chưa tạo đơn thật đầu tiên | 120 |
| Đã tạo ít nhất một đơn thật đầu tiên | 420 |

Các nhóm không đạt kích hoạt là 200 + 260 + 120 = 580 cửa hàng. Tỷ lệ kích hoạt toàn cohort là 420 / 1.000 = 42%. Tỷ lệ chưa qua bước mời trong số đã tới bước đó là 260 / 800 = 32,5%; không phải 26% của riêng nhóm đã tới. Hiện tại bước này là bắt buộc nên không có đường khác để tạo đơn.

Ngoài dữ liệu hành vi:

- Nhóm phỏng vấn 12 chủ cửa hàng chưa kích hoạt, được tuyển từ những người đồng ý trao đổi; 8 người nói muốn thử sản phẩm một mình trước khi mời nhân viên. Đây không phải mẫu ngẫu nhiên.
- Có 18 yêu cầu hỗ trợ về việc không biết mời ai hoặc có bắt buộc phải mời hay không. Các yêu cầu này có thể trùng với người được phỏng vấn và không được cộng như một nhóm người dùng độc lập.
- Đội kinh doanh đang xin chỉnh dashboard để phục vụ các buổi giới thiệu với khách hàng lớn. Chưa có bằng chứng trong tình huống cho thấy yêu cầu đó kém giá trị hơn onboarding.

### Kết luận nào đủ căn cứ?

**Đủ căn cứ:** bước mời nhân viên là một điểm dừng đáng chú ý trong luồng hiện tại; có bằng chứng định tính cho thấy sự bắt buộc này không phù hợp với một số chủ cửa hàng.

**Chưa đủ căn cứ:** bỏ bước mời sẽ cứu được toàn bộ 260 cửa hàng, hoặc chắc chắn tạo thêm doanh thu. Ngay cả người đi tiếp cũng có thể dừng trước khi tạo đơn hay không tiếp tục sử dụng sau đó.

**Giả thuyết có thể kiểm chứng:** nếu cho chủ cửa hàng bỏ qua việc mời nhân viên và mời lại sau khi tạo đơn đầu tiên, nhiều cửa hàng hơn sẽ đạt kích hoạt, trong khi khả năng thiết lập đội ngũ và quyền truy cập vẫn được giữ nguyên.

Phân biệt này giúp đề xuất đúng mức: xin nguồn lực cho một phép thử có giới hạn, chưa xin xây lại toàn bộ onboarding.

## 5. Đưa ra những lựa chọn thực sự có thể so sánh

Một đề xuất chỉ có “làm giải pháp tôi thích” và “không làm gì” thường bỏ sót các cách đạt mục tiêu ít tốn kém hơn. Ngược lại, liệt kê quá nhiều phương án nhỏ không khác nhau về bản chất sẽ khiến người nghe mất trọng tâm.

Nên chọn một số ít phương án khác nhau ở cơ chế tác động, chi phí hoặc độ bất định. Luôn xem xét phương án giữ nguyên, hoãn hoặc thu thập thêm bằng chứng khi đó là lựa chọn có ý nghĩa.

### Ma trận lựa chọn cho tình huống

Giả sử nhóm có thể bố trí tối đa bốn tuần công kỹ sư cho vấn đề này trong đợt phát triển tới. Ước lượng dưới đây do nhóm giả định để lập kế hoạch, chưa phải cam kết giao hàng; thời gian thiết kế, phân tích và kiểm thử cũng phải được xác nhận riêng.

| Phương án | Cơ chế dự kiến | Tuần công kỹ sư | Điều còn bất định | Hạn chế chính |
|---|---|---:|---|---|
| A. Giữ nguyên luồng | Không tạo thay đổi; dùng năng lực cho dashboard | 0 cho onboarding | Mức tổn thất nếu tiếp tục chờ | Điểm dừng hiện tại còn đó |
| B. Sửa lời giải thích tại bước mời | Giảm hiểu nhầm mà không đổi thứ tự | 1 | Vấn đề là hiểu nhầm hay thật sự chưa muốn mời? | Không bỏ được hành động bắt buộc |
| C. Cho bỏ qua và nhắc mời lại sau | Cho chủ cửa hàng trải nghiệm giá trị trước khi thiết lập đội ngũ | 3 | Tác động kích hoạt và khả năng quay lại mời | Có thêm nhánh luồng và trường hợp phải kiểm thử |
| D. Thiết kế lại toàn bộ onboarding | Sắp xếp lại nhiều bước theo nhu cầu sử dụng | 8 | Khó biết thay đổi nào tạo tác động | Vượt năng lực hiện được phép dùng |

Phương án D không bị kết luận là xấu chỉ vì đắt hơn. Trong phạm vi quyết định hiện tại, nó cần thêm ngân sách hoặc đổi lịch. Muốn xem xét D, người quyết định phải đồng thời giải quyết ràng buộc đó; không thể ghi nó ngang hàng như một lựa chọn triển khai ngay.

Bảng so sánh nên dùng cùng tiêu chí. Đừng ghi “tiềm năng doanh thu” cho phương án mình ủng hộ nhưng chỉ ghi “chi phí kỹ thuật” cho các phương án còn lại. Nếu chưa có ước lượng tác động đáng tin, ghi chưa biết thay vì tạo điểm số chính xác giả.

## 6. Nói thẳng đánh đổi và chi phí cơ hội

Đánh đổi là chấp nhận giảm một điều có giá trị để đạt điều khác có giá trị. Nó không đồng nghĩa với một danh sách rủi ro.

- **Đánh đổi:** dành ba tuần công cho onboarding thay vì dashboard.
- **Rủi ro:** nhánh bỏ qua có thể làm chủ cửa hàng quên thiết lập đội ngũ.
- **Ràng buộc:** chỉ có tối đa bốn tuần công kỹ sư trong đợt tới.
- **Điều kiện không được vi phạm:** không thay đổi kiểm tra quyền truy cập khi cho bỏ qua bước mời.

### Các đánh đổi cần đưa lên bàn

**Giá trị sớm so với mức độ đầy đủ:** C giúp thử một nút thắt cụ thể sớm hơn D, nhưng không xử lý những trở ngại khác trong onboarding.

**Tăng kích hoạt so với thiết lập đội ngũ:** việc tạo đơn có thể dễ hơn, trong khi lời mời nhân viên bị trì hoãn. Cần theo dõi cả hai chứ không chỉ chọn chỉ số đẹp hơn.

**Học nhanh so với chi phí duy trì:** một nhánh thử nghiệm có thể được hoàn nguyên, nhưng vẫn phát sinh công đo lường, hỗ trợ và dọn cấu hình sau thử nghiệm.

**Cơ hội người dùng mới so với nhu cầu bán hàng:** ưu tiên onboarding có nghĩa hạng mục dashboard bị lùi. Tác động tới buổi giới thiệu hoặc cam kết thương mại phải được kiểm tra với người phụ trách, không được mặc nhiên coi là bằng không.

### Viết đánh đổi bằng câu có chủ thể

> Chọn C đồng nghĩa đội sản phẩm dành ba tuần công kỹ sư cho thử nghiệm onboarding và dời hạng mục dashboard khỏi đợt phát triển này, nếu đội kinh doanh xác nhận không có cam kết bắt buộc bị ảnh hưởng. Chúng ta chấp nhận việc mời nhân viên diễn ra muộn hơn để kiểm tra giả thuyết về trải nghiệm giá trị sớm, nhưng không chấp nhận nới quyền truy cập.

Nếu có cam kết bắt buộc bị ảnh hưởng, đây là thông tin có thể làm thay đổi lựa chọn hoặc lịch, không phải chi tiết giấu trong phụ lục.

## 7. Khuyến nghị có điều kiện, có cách biết mình sai

Người trình bày cần đưa ra quan điểm thay vì đẩy mọi phân tích trở lại người quyết định. Một khuyến nghị tốt nói rõ vì sao chọn, còn nghi ngờ điều gì và điều gì sẽ khiến nhóm đổi ý.

> Khuyến nghị C vì nó trực tiếp kiểm tra giả thuyết về bước bắt buộc, nằm trong giới hạn năng lực và có thể hoàn nguyên. B rẻ hơn nhưng chỉ xử lý lời giải thích; D giải quyết phạm vi rộng hơn nhưng vượt giới hạn hiện tại. Khuyến nghị này phụ thuộc vào việc xác nhận không có cam kết dashboard bắt buộc và kỹ thuật giữ nguyên được quyền truy cập.

### Dự báo là giả thuyết, không phải lời hứa

Giả sử nhóm dùng mức tăng từ 42% lên 48% làm mục tiêu kỳ vọng để cân nhắc giá trị của phép thử:

- Mức tăng tuyệt đối: 48% − 42% = **6 điểm phần trăm**.
- Với 1.000 cửa hàng đủ điều kiện: kỳ vọng minh họa là 480 − 420 = **60 cửa hàng kích hoạt thêm**.
- Mức tăng tương đối: 6 / 42 ≈ **14,3%**, không phải 6% tương đối.

Con số 48% chưa phải kết quả đo được và chưa có cơ sở trong dữ kiện để coi là dự báo chắc chắn. Nó là giả định cần kiểm chứng; trong đề xuất phải gắn nhãn như vậy. Không lấy 60 cửa hàng nhân ngay với doanh thu bình quân để tuyên bố lợi nhuận tăng: còn thiếu tác động lên trả phí, duy trì sử dụng, chi phí phục vụ và thời gian thu tiền.

### Thiết kế phép thử ở mức cần cho quyết định

Trước triển khai, nhóm cần thống nhất:

1. **Đối tượng:** chủ cửa hàng mới đủ điều kiện trên web; loại trừ tài khoản nội bộ và dữ liệu mẫu theo quy tắc có trước.
2. **Phân nhóm:** nếu dùng thử nghiệm ngẫu nhiên, phân ở cấp cửa hàng để các thành viên cùng một cửa hàng không thấy hai luồng khác nhau. Đối chứng giữ nguyên; nhóm thử nghiệm có lựa chọn bỏ qua.
3. **Chỉ số chính:** tỷ lệ cửa hàng tạo ít nhất một đơn thật đầu tiên trong bảy ngày từ đăng ký.
4. **Chỉ số bảo vệ:** tỷ lệ đơn lỗi không tăng quá ngưỡng đã thống nhất; tỷ lệ cửa hàng cần làm việc theo nhóm nhưng không thiết lập được nhân viên không xấu đi ngoài mức chấp nhận. Định nghĩa và mẫu số của từng chỉ số phải được cố định trước khi xem kết quả.
5. **Điều kiện vận hành:** kiểm tra dữ liệu phân nhóm, sự kiện, khả năng tắt thử nghiệm và hướng dẫn hỗ trợ trước khi mở cho người dùng.
6. **Cách kết luận:** người phụ trách dữ liệu xác định cỡ mẫu, thời gian tuyển mẫu và mức bất định phù hợp với quyết định. Mỗi cửa hàng phải đủ cửa sổ bảy ngày; không dừng sớm chỉ vì biểu đồ tạm thời thuận lợi.

Trong ví dụ, nhóm có thể đặt mức tăng **ít nhất 4 điểm phần trăm** là lợi ích tối thiểu đáng cân nhắc để phát hành rộng; đây là ngưỡng giả định do nhóm chọn, khác với mục tiêu kỳ vọng 6 điểm. Mức tăng quan sát được vẫn phải được đánh giá cùng độ bất định và các chỉ số bảo vệ, không chỉ so điểm ước lượng với ngưỡng.

| Kết quả | Hành động đã thỏa thuận trước |
|---|---|
| Bằng chứng đủ tin cậy cho lợi ích có ý nghĩa, chỉ số bảo vệ đạt | Xin hoặc thực hiện mở rộng theo quyền đã duyệt; tiếp tục theo dõi |
| Dữ liệu chưa đủ để phân biệt lợi ích đáng kể với không đáng kể | Chưa kết luận thắng; cân nhắc kéo dài hoặc dừng theo ngân sách học hỏi |
| Lợi ích thấp hơn mức đáng đầu tư với độ tin cậy phù hợp | Dừng hoặc xem lại giả thuyết thay vì mở rộng chỉ vì đã xây xong |
| Có lỗi nghiêm trọng về quyền truy cập, tính toàn vẹn dữ liệu hoặc vận hành | Tắt nhánh thử nghiệm và xử lý lỗi, không chờ đủ mẫu |

Một “ngày xem lại” có thể được ấn định ngay. Ngày kết luận cuối cùng chỉ nên được cam kết khi đã biết lưu lượng và cỡ mẫu cần thiết. Hết thời hạn mà chưa đủ bằng chứng cũng là một kết quả phải báo cáo trung thực.

## 8. Sản phẩm mẫu: bản đề xuất một trang và quyết định có điều kiện

Một trang không có nghĩa là bỏ hết chi tiết quan trọng. Nó là lớp tóm tắt để người quyết định hiểu mạch lập luận; dữ liệu gốc, định nghĩa và phương pháp có thể để ở tài liệu kèm theo.

### Bản đề xuất minh họa

**Quyết định xin duyệt:** dành tối đa ba tuần công kỹ sư để thử nghiệm cho chủ cửa hàng bỏ qua bước mời nhân viên. Nếu được duyệt, hạng mục dashboard sẽ lùi khỏi đợt phát triển tới; cần xác nhận không có cam kết bắt buộc bị ảnh hưởng.

**Vấn đề:** một số chủ cửa hàng muốn thử sản phẩm một mình nhưng phải mời nhân viên trước khi tạo đơn đầu tiên. Chưa chứng minh được đây là nguyên nhân duy nhất của việc không kích hoạt.

**Bằng chứng:** trong cohort 1.000 cửa hàng đủ cửa sổ bảy ngày, 420 kích hoạt. Có 260 trong 800 cửa hàng tới bước mời chưa đi tiếp. Tám trong 12 người được phỏng vấn muốn thử một mình; mẫu tự nguyện, không dùng để ước lượng tỷ lệ toàn bộ người dùng. Có thêm 18 yêu cầu hỗ trợ liên quan, có thể trùng người.

**Lựa chọn:** giữ nguyên; chỉ sửa lời giải thích với một tuần công; thử cho bỏ qua với ba tuần công; hoặc thiết kế lại toàn bộ với tám tuần công, vượt phạm vi năng lực hiện tại.

**Khuyến nghị:** chọn thử cho bỏ qua. Phương án này kiểm tra trực tiếp giả thuyết với phạm vi nhỏ hơn thiết kế lại toàn bộ. Giữ nguyên quyền truy cập và giữ khả năng mời nhân viên về sau.

**Đánh đổi:** dashboard bị dời; onboarding có thêm nhánh cần bảo trì; việc mời nhân viên có thể diễn ra muộn hơn. Đổi lại, nhóm kiểm tra được liệu trải nghiệm giá trị sớm hơn có giúp kích hoạt hay không.

**Bằng chứng để quyết định tiếp:** thử nghiệm ở cấp cửa hàng, chỉ số chính là kích hoạt trong bảy ngày; mục tiêu kỳ vọng minh họa +6 điểm phần trăm, mức lợi ích tối thiểu để cân nhắc là +4 điểm. Chỉ mở rộng khi độ tin cậy phù hợp và chỉ số bảo vệ đạt; tắt ngay nếu phát hiện lỗi nghiêm trọng. Nhóm dữ liệu xác nhận cỡ mẫu và lịch trước khi chạy.

**Chủ trách nhiệm và điều kiện khởi động:** PM chốt phạm vi và ghi quyết định; kỹ thuật xác nhận ước lượng, quyền truy cập và khả năng hoàn nguyên; thiết kế xác nhận luồng; phân tích dữ liệu duyệt đo lường; kinh doanh xác nhận ảnh hưởng của việc dời dashboard. Xin phản hồi và quyết định trước buổi chốt phạm vi đợt tới.

Bản này cho người nghe đủ cơ sở để duyệt, không duyệt hoặc yêu cầu giải quyết một khoảng trống cụ thể. Nó không biến điều kiện chưa xác nhận thành lời cam kết chắc chắn.

### Ba lựa chọn thiết kế của bản đề xuất

1. **Đưa yêu cầu quyết định và việc bị dời lên đầu:** người duyệt nhìn thấy ngay giới hạn ba tuần công và chi phí cơ hội dashboard, thay vì đồng ý với ý tưởng rồi mới phát hiện tranh chấp nguồn lực.
2. **Đặt giới hạn bên cạnh bằng chứng:** 260/800 mô tả một điểm dừng; 8/12 mô tả trải nghiệm của mẫu tự nguyện. Giữ hai nguồn ở đúng vai trò giúp tránh biến tín hiệu nguyên nhân thành lời hứa về 260 cửa hàng được cứu.
3. **Tách duyệt thử nghiệm khỏi duyệt phát hành rộng:** mục tiêu kỳ vọng +6 điểm và lợi ích tối thiểu +4 điểm trả lời hai câu hỏi khác nhau. Quy tắc đo lường, quyền truy cập và quyền tắt thử nghiệm giúp quyết định có thể đảo ngược mà không che giấu chi phí duy trì.

### Đầu ra cuối buổi duyệt: biên bản mẫu

Tiếp nối đúng dữ kiện ở mục 4, giả sử người phụ trách sản phẩm có quyền phân bổ năng lực đã chấp thuận **có điều kiện** phương án C. Đây là diễn biến giả định để minh họa cách chốt đề xuất, không phải kết quả thử nghiệm đã xảy ra.

| Trường quyết định | Nội dung ghi nhận hoàn chỉnh |
|---|---|
| Quyết định và trạng thái | Chọn C trong giới hạn tối đa ba tuần công kỹ sư; chấp thuận có điều kiện, chưa được mở thử nghiệm |
| Người duyệt và người điều phối | Người phụ trách sản phẩm duyệt phân bổ; PM ghi biên bản, gom xác nhận và báo lại trước buổi chốt phạm vi đợt tới |
| Lý do | Kiểm tra trực tiếp giả thuyết về bước mời với phạm vi nhỏ hơn thiết kế lại toàn bộ; chưa đủ bằng chứng để hứa tăng kích hoạt hoặc doanh thu |
| Chi phí cơ hội | Dời dashboard khỏi đợt phát triển tới chỉ khi kinh doanh xác nhận không có cam kết bắt buộc bị ảnh hưởng |
| Cổng năng lực và luồng | Kỹ thuật xác nhận ước lượng, cách tắt nhánh và kiểm tra quyền; thiết kế xác nhận cả đường mời ngay lẫn mời sau; chưa xác nhận thì không chốt ngày giao |
| Cổng đo lường | Phân tích dữ liệu xác nhận định nghĩa, mẫu số, cỡ mẫu, thời gian tuyển mẫu, ngưỡng chỉ số bảo vệ và quy tắc xét độ bất định trước khi tuyển cửa hàng vào phép thử |
| Phạm vi được xem xét sau khi qua cổng | Thử ở cấp cửa hàng mới đủ điều kiện trên web; đối chứng giữ luồng cũ; không tự động mở rộng ra mọi cửa hàng |
| Mốc xem lại | PM báo tình trạng các cổng trước buổi chốt phạm vi; chỉ ấn định lịch đọc kết quả sau khi biết cỡ mẫu và bảo đảm mỗi cửa hàng đủ bảy ngày theo dõi |
| Điều kiện dừng hoặc xin quyết định lại | Có cam kết dashboard bắt buộc, ước lượng vượt giới hạn hoặc không giữ được quyền truy cập thì quay lại người duyệt; có lỗi nghiêm trọng khi chạy thì tắt nhánh ngay |

**Nhánh ngoại lệ:** sau buổi duyệt, nếu kinh doanh đưa ra một cam kết dashboard bắt buộc trong đúng đợt tới, PM cập nhật biên bản thành “chờ quyết định lại”, nêu tác động và trình lựa chọn giữ dashboard, thu hẹp phép thử hoặc xin nguồn lực khác. Không tự chuyển sang B chỉ vì rẻ hơn: B kiểm tra giả thuyết khác và vẫn cần được duyệt nếu thay phạm vi. Nếu người có thẩm quyền chưa phản hồi trước buổi chốt, giữ kế hoạch đã được duyệt trước đó và ghi rõ phép thử chưa được bắt đầu, không suy im lặng thành đồng ý.

## 9. Trình bày với các bên liên quan mà không đổi bản chất đề xuất

Mỗi bên quan tâm tới một phần khác nhau. Có thể thay đổi điểm nhấn, nhưng không thay đổi số liệu, độ bất định hoặc đánh đổi tùy người nghe.

| Người nghe | Điều cần làm rõ sớm | Không nên làm |
|---|---|---|
| Lãnh đạo sản phẩm/kinh doanh | Liên hệ mục tiêu, chi phí cơ hội, quyết định cần duyệt | Hứa chắc doanh thu khi mới có giả thuyết kích hoạt |
| Kỹ thuật | Phạm vi, phụ thuộc, quyền truy cập, hoàn nguyên, công bảo trì | Chốt ngày giao khi chưa cùng ước lượng |
| Thiết kế | Công việc người dùng, bằng chứng về trở ngại, các đường đi | Chỉ đưa nút cần vẽ và bỏ qua vấn đề |
| Phân tích dữ liệu | Định nghĩa, mẫu số, phân nhóm, ngưỡng kết luận | Chỉ yêu cầu một biểu đồ chứng minh giải pháp thành công |
| Hỗ trợ và kinh doanh | Người bị ảnh hưởng, cách giải thích, công việc bị dời | Báo thay đổi quá muộn hoặc coi phản hồi của họ là vật cản |

### Một mạch trình bày ngắn

1. Nêu quyết định cần có và khuyến nghị trong một đoạn.
2. Giải thích vấn đề cùng hệ quả đối với người dùng và mục tiêu.
3. Cho xem bằng chứng mạnh nhất, kèm giới hạn quan trọng.
4. So các lựa chọn bằng cùng tiêu chí.
5. Nêu điều chấp nhận đánh đổi và điều không được vi phạm.
6. Chốt kế hoạch kiểm chứng, trách nhiệm và yêu cầu quyết định.

Đưa kết luận lên đầu giúp người nghe biết họ đang đánh giá điều gì. Nó không có nghĩa là bỏ phần lập luận hoặc tìm mọi cách bảo vệ kết luận ban đầu.

### Xử lý câu hỏi khó

**“Sao không làm luôn bản onboarding mới?”**

> Thiết kế lại có thể giải quyết phạm vi rộng hơn, nhưng ước lượng hiện tại vượt năng lực đợt tới và khó tách tác động. Đề xuất này xin thử một giả thuyết hẹp trước. Nếu có thêm năng lực hoặc bằng chứng mới về nhiều nút thắt cùng lúc, nhóm sẽ so lại phương án.

**“Tám người nói vậy đã đủ kết luận chưa?”**

> Chưa đủ để ước lượng mức phổ biến. Phỏng vấn giúp hiểu một cơ chế có thể gây trở ngại; dữ liệu hành vi cho thấy điểm dừng. Hai nguồn đủ để cân nhắc một phép thử có giới hạn, chưa đủ để cam kết mức tăng.

**“Dashboard đang giúp bán hàng, vì sao lại dời?”**

> Đây là chi phí cơ hội thực sự. Nhóm cần biết cam kết, giá trị cơ hội và hạn chót liên quan trước khi chốt. Nếu có cam kết bắt buộc hoặc giá trị cao hơn, lựa chọn và lịch có thể phải đổi; hiện chưa có dữ kiện để gạt yêu cầu đó sang một bên.

**“Nếu làm rồi mà không hiệu quả thì sao?”**

> Phạm vi có cơ chế tắt và có ngân sách học hỏi. Nhóm sẽ không mở rộng chỉ vì đã tốn công. Kết quả âm giúp loại bớt giả thuyết, nhưng không tự biến chi phí đã bỏ ra thành thành công sản phẩm.

## 10. Tách phản biện khỏi bất đồng về ưu tiên

Không phải mọi phản đối đều cần thêm dữ liệu cùng loại. Hãy xác định phần nào của lập luận đang bị tranh luận:

| Loại bất đồng | Ví dụ | Cách xử lý phù hợp |
|---|---|---|
| Sự kiện | “Sự kiện tạo đơn đang ghi nhận trùng.” | Kiểm tra dữ liệu trước khi dùng kết luận |
| Diễn giải | “Họ dừng vì chưa nhập hàng, không phải vì mời nhân viên.” | Tìm bằng chứng phân biệt hai nguyên nhân hoặc thiết kế phép thử |
| Ước lượng | “Ba tuần công chưa tính kiểm thử nhánh cũ.” | Cập nhật cùng nhóm thực hiện; nêu lại tác động tới lựa chọn |
| Mục tiêu/ưu tiên | “Quý này cần giữ cam kết với khách hàng lớn hơn là kích hoạt mới.” | Đưa về người có quyền quyết định mục tiêu và chi phí cơ hội |
| Khẩu vị rủi ro | “Chưa chấp nhận mức ảnh hưởng này lên vận hành.” | Làm rõ giới hạn, giảm phạm vi hoặc không triển khai |

Đừng dùng thêm mười trích dẫn phỏng vấn để giải quyết tranh luận về ưu tiên quý. Đừng gọi một người là “không hiểu dữ liệu” khi họ thực sự đang giữ một cam kết mà bản đề xuất chưa ghi nhận.

Khi cuộc họp kết thúc, ghi lại:

- Quyết định được chấp thuận, từ chối hoặc hoãn.
- Lý do chính và bằng chứng được dùng.
- Phạm vi, năng lực và công việc bị dời.
- Điều kiện phải hoàn thành trước khi bắt đầu.
- Người chịu trách nhiệm, thời điểm xem lại và điều kiện xem xét lại quyết định.

“Có vẻ mọi người đồng ý” không thay thế một quyết định rõ ràng. Nếu chưa có người có thẩm quyền duyệt, ghi trạng thái chờ quyết định thay vì thông báo rằng dự án đã được thông qua.

## Lỗi thường gặp và cách sửa

### Bắt đầu bằng giải pháp rồi tìm số liệu hợp thức hóa

**Dấu hiệu:** chỉ trích phản hồi ủng hộ nút Bỏ qua, không xem các nguyên nhân khác.

**Nguyên nhân và hệ quả:** nhóm muốn bảo vệ giải pháp đã thích nên lọc bằng chứng; một lỗi kỹ thuật hay vấn đề nhập hàng có thể bị bỏ sót, khiến thử nghiệm không xử lý đúng nút thắt.

**Cách sửa:** ghi riêng quan sát, diễn giải và dự báo; nêu dữ kiện nào có thể làm nhóm từ bỏ phương án mình thích.

### Dùng mẫu số không nhất quán

**Dấu hiệu:** so tỷ lệ kích hoạt trên toàn bộ đăng ký ở kỳ trước với tỷ lệ trên nhóm đã tới bước mời ở kỳ sau.

**Nguyên nhân và hệ quả:** thay đối tượng tính mà vẫn giữ cùng nhãn chỉ số, tạo ra mức tăng giả. Chẳng hạn 420/1.000 và 420/800 không phải hai thời kỳ để kết luận hiệu quả tốt lên.

**Cách sửa:** thống nhất đối tượng đủ điều kiện, cửa sổ theo dõi và sự kiện; nếu thay định nghĩa, phải giải thích và không coi hai số là so sánh trực tiếp.

### Tạo chính xác giả

**Dấu hiệu:** tuyên bố “ROI 237%” từ tỷ lệ tăng kích hoạt chưa được kiểm chứng và doanh thu ước đoán.

**Nguyên nhân và hệ quả:** ghép các giả định chưa có bằng chứng thành một con số trông chắc chắn; người duyệt có thể phân bổ nguồn lực theo một lợi ích chưa được xác lập.

**Cách sửa:** trình bày giả định, phạm vi có thể hợp lý và thông tin còn thiếu. Khi chưa đủ dữ liệu tài chính, chỉ xin ngân sách học hỏi thay vì hứa lợi nhuận.

### Giấu chi phí cơ hội

**Dấu hiệu:** gọi phương án “chỉ ba tuần công” nhưng không nói công việc nào bị dời.

**Nguyên nhân và hệ quả:** chỉ đếm chi phí trực tiếp, bỏ qua năng lực dùng chung; người duyệt tưởng có thể làm cả onboarding và dashboard, còn đội thực hiện bị đặt vào hai cam kết xung đột.

**Cách sửa:** ghi rõ tổng công liên quan, phụ thuộc và lựa chọn bị từ bỏ. Tuần công là lượng nỗ lực, không tự bằng số tuần lịch; thêm người không nhất thiết chia đều được thời gian giao hàng.

### Chốt giải pháp mà không chốt cách ra quyết định tiếp

**Dấu hiệu:** “Ra mắt xong sẽ theo dõi số liệu” nhưng không ai biết số nào đủ tốt.

**Nguyên nhân và hệ quả:** nhóm nhầm hoàn tất tính năng với hoàn tất quyết định; dễ chọn chỉ số thuận lợi sau khi xem kết quả hoặc tiếp tục duy trì nhánh không tạo giá trị.

**Cách sửa:** xác định chỉ số chính, chỉ số bảo vệ, cách đọc độ bất định, người xem và điều kiện tiếp tục hoặc dừng trước khi mở thử nghiệm.

## Bài thực hành

Năm bài độc lập dưới đây dùng dữ kiện giả định và đi từ kiểm tra bằng chứng tới tổng hợp quyết định. Mỗi bài đã cung cấp đủ đầu vào riêng; không tự coi số cửa hàng dừng lại là số có thể cứu được.

### Bài 1. Phát biểu vấn đề không cài sẵn giải pháp

**Đầu vào:** một sản phẩm quản lý đơn hàng có 800 cửa hàng mới tới bước mời nhân viên, 260 chưa đi tiếp trong bảy ngày. Trong 12 chủ cửa hàng chưa kích hoạt tự nguyện phỏng vấn, 8 người muốn thử một mình. Chưa kiểm tra lỗi kỹ thuật tại bước này.

**Đầu ra:** viết phát biểu vấn đề tối đa bốn câu, phân biệt quan sát và giả thuyết; chỉ ra hai điều chưa được phép kết luận và một việc kiểm tra tiếp. Không dùng “thiếu nút Bỏ qua” làm tên vấn đề.

### Bài 2. Kiểm tra mức tăng trước khi trình bày

**Đầu vào:** tỷ lệ kích hoạt nền là 42% trên 1.000 cửa hàng đủ điều kiện. Hai bản nháp lần lượt ghi mục tiêu “tăng 6 điểm phần trăm” và “tăng 6% tương đối”; chưa có kết quả thử nghiệm.

**Đầu ra:** tính tỷ lệ đích và số cửa hàng tăng thêm kỳ vọng theo từng cách viết; viết một câu sửa bản nháp để không biến mục tiêu giả định thành kết quả đo được. Nếu phép tính cho số cửa hàng lẻ, giải thích ý nghĩa.

### Bài 3. So lựa chọn trong giới hạn nguồn lực

**Đầu vào:** tối đa bốn tuần công kỹ sư; A giữ nguyên luồng để làm dashboard, tốn 0 tuần công onboarding; B sửa lời giải thích, tốn 1; C cho bỏ qua và nhắc mời lại, tốn 3; D thiết kế lại toàn bộ, tốn 8. Vấn đề cần kiểm chứng là bước mời bắt buộc có cản người muốn thử một mình hay không. Chưa có ước lượng tác động đáng tin; quyền truy cập phải giữ nguyên.

**Đầu ra:** lập bảng cả bốn phương án bằng cùng tiêu chí gồm cơ chế, công, bất định và khả năng triển khai trong giới hạn; viết khuyến nghị tối đa 120 từ, nêu chi phí cơ hội, điều kiện bắt buộc và một dữ kiện có thể khiến bạn đổi ý.

### Bài 4. Xử lý ngoại lệ sau khi đã duyệt có điều kiện

**Đầu vào:** C đã được duyệt có điều kiện trong tối đa ba tuần công, thay dashboard nếu không ảnh hưởng cam kết bắt buộc. Trước khi bắt đầu, kinh doanh xác nhận dashboard có cam kết bắt buộc đúng đợt đó; kỹ thuật cập nhật C cần năm tuần công. Ngân sách tối đa vẫn là bốn tuần công và người duyệt chưa quyết định lại.

**Đầu ra:** ghi trạng thái quyết định hiện tại, hai điều kiện bị vi phạm và hành động của PM; đề xuất hai hướng xử lý để người có thẩm quyền lựa chọn. Nêu rõ có được tự khởi động C hoặc âm thầm chuyển sang B không.

### Bài 5. Tổng hợp bản đề xuất và câu hỏi quyết định

**Đầu vào:** 1.000 cửa hàng đủ bảy ngày có 420 kích hoạt; 260/800 cửa hàng tới bước mời chưa đi tiếp; 8/12 người tự nguyện phỏng vấn muốn thử một mình. Có 18 yêu cầu hỗ trợ có thể trùng người. A giữ nguyên, B sửa lời giải thích tốn một tuần công, C cho bỏ qua tốn ba, D làm lại toàn bộ tốn tám; giới hạn là bốn. Mục tiêu +6 điểm phần trăm và lợi ích tối thiểu +4 điểm đều là giả định để chốt trước phép thử. Chưa xác nhận cam kết dashboard, ngưỡng chỉ số bảo vệ, cỡ mẫu và lịch tuyển mẫu.

**Đầu ra:** soạn bản đề xuất tối đa 300 từ có vấn đề, bằng chứng và giới hạn, lựa chọn, khuyến nghị, đánh đổi, cách kiểm chứng và người xử lý điều kiện còn thiếu. Kết thúc bằng câu hỏi gửi người có thẩm quyền, nêu nguồn lực xin dùng, công việc bị dời và phạm vi chưa được phép triển khai.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

**Bài 1.** “Trong bảy ngày, 260/800 cửa hàng mới tới bước mời nhân viên chưa đi tiếp. Tám trong 12 chủ cửa hàng chưa kích hoạt tự nguyện trao đổi muốn thử một mình. Giả thuyết là việc phải mời nhân viên trước khi thử giá trị cốt lõi tạo trở ngại cho một số người. Cần kiểm tra lỗi ở bước này và quan sát tác vụ để phân biệt với các nguyên nhân khác.” Không được kết luận cả 260 cửa hàng dừng vì bắt buộc mời, hoặc 8/12 đại diện toàn bộ người dùng: dữ liệu điểm dừng chưa chứng minh nguyên nhân và mẫu phỏng vấn có thiên lệch tự chọn.

**Bài 2.** Tăng 6 điểm phần trăm cho tỷ lệ đích **48%** vì 42% + 6 điểm phần trăm = 48%, tương ứng 480 − 420 = **60 cửa hàng** tăng thêm kỳ vọng. Tăng 6% tương đối cho 42% × 1,06 = **44,52%**, tương ứng 445,2 − 420 = **25,2 cửa hàng** kỳ vọng, chỉ tăng 2,52 điểm phần trăm. Số lẻ là giá trị kỳ vọng toán học, không phải số cửa hàng quan sát được; khi báo kết quả thật phải dùng số đếm nguyên. Có thể sửa: “Mục tiêu giả định để lập kế hoạch là từ 42% lên 48%, tăng 6 điểm phần trăm; mức tăng này chưa được đo bằng thử nghiệm.” Hai cách viết không hoán đổi vì có mẫu nền khác nhau khi tính mức tăng.

**Bài 3.** Một bảng đạt yêu cầu:

| Lựa chọn | Cơ chế | Tuần công | Bất định | Trong giới hạn bốn tuần công? |
|---|---|---:|---|---|
| A | Giữ luồng, ưu tiên dashboard | 0 | Chi phí của việc chờ | Có, nhưng không thử thay đổi onboarding |
| B | Giảm hiểu nhầm bằng lời giải thích | 1 | Người dùng hiểu nhầm hay thật sự muốn mời sau? | Có, cần xác nhận tổng công liên quan |
| C | Bỏ bắt buộc, nhắc mời lại | 3 | Kích hoạt có tăng và thiết lập đội ngũ có xấu đi? | Có về công kỹ sư, còn cổng vận hành và đo lường |
| D | Đổi nhiều bước | 8 | Khó tách thay đổi nào có tác động | Không trong quyền hạn hiện tại |

Khuyến nghị mẫu: “Chọn C để thử trực tiếp giả thuyết về bước bắt buộc, không chọn D vì vượt giới hạn. Đổi lại, dashboard bị dời và có thêm nhánh cần bảo trì. Chỉ chạy khi giữ nguyên quyền truy cập, đo lường và hoàn nguyên đã sẵn sàng, đồng thời không ảnh hưởng cam kết dashboard bắt buộc. Nếu phát hiện lỗi kỹ thuật mới là nguyên nhân chính, cần xem lại lựa chọn.” C hợp lý theo cơ chế học hỏi, không phải vì đã biết nó có tác động cao nhất.

**Bài 4.** Ghi “**chờ quyết định lại, chưa được khởi động**”. Điều kiện không ảnh hưởng dashboard đã không đạt; ước lượng C mới là năm tuần công, vượt cả ba tuần công đã duyệt và trần bốn tuần công. PM cập nhật bằng chứng, ước lượng, chi phí cơ hội và đưa lại người có thẩm quyền. Hai hướng có thể trình: (1) giữ cam kết dashboard và hoãn C; (2) xin duyệt nguồn lực/lịch mới hoặc một phạm vi C nhỏ hơn có ước lượng lại, không đụng cam kết. Không tự bắt đầu C, cũng không âm thầm chuyển B vì quyền duyệt có điều kiện không cho phép thay phạm vi hay vượt trần. B chỉ được xem xét nếu còn phù hợp mục tiêu và được duyệt riêng.

**Bài 5.** Bản mẫu:

> Xin xem xét C trong tối đa ba tuần công kỹ sư, chưa xin phát hành rộng. Một số chủ cửa hàng mới có thể bị cản trải nghiệm giá trị khi phải mời nhân viên sớm. Quan sát: 420/1.000 kích hoạt trong bảy ngày; 260/800 tới bước mời chưa đi tiếp. Phỏng vấn tự nguyện 8/12 gợi ý nhu cầu thử một mình, không chứng minh tỷ lệ phổ biến. Không cộng 18 yêu cầu hỗ trợ thành 18 người khác.
>
> A giữ nguyên để làm dashboard; B sửa lời giải thích tốn một tuần công; C bỏ qua và nhắc mời lại tốn ba; D làm lại toàn bộ tốn tám, vượt giới hạn bốn. Khuyến nghị C vì thử trực tiếp giả thuyết về bước bắt buộc. Đánh đổi là dời dashboard và duy trì thêm nhánh, không nới quyền truy cập.
>
> Trước khi chạy, PM gom xác nhận: kinh doanh kiểm tra cam kết dashboard; kỹ thuật xác nhận quyền và hoàn nguyên; dữ liệu chốt cỡ mẫu, lịch và chỉ số bảo vệ. Thử ở cấp cửa hàng, cùng định nghĩa kích hoạt bảy ngày. +6 điểm là mục tiêu giả định, +4 điểm là lợi ích tối thiểu để cân nhắc; kết luận cần xét độ bất định và chỉ số bảo vệ. Lỗi nghiêm trọng thì tắt nhánh.
>
> Anh/chị duyệt có điều kiện tối đa ba tuần công cho C, dời dashboard chỉ khi không vướng cam kết bắt buộc và chưa mở thử trước khi đủ xác nhận, hay giữ dashboard và hoãn C?

Bản mẫu giữ quyết định ở mức thử nghiệm, gắn điều kiện còn thiếu với chủ trách nhiệm và không hứa mức tăng chưa có bằng chứng. Nếu người duyệt chưa trả lời, trạng thái vẫn là chờ quyết định, không phải đã được triển khai.

</details>

## Câu hỏi tự kiểm tra

1. “Người dùng dừng tại bước X” khác gì “bước X gây ra việc người dùng rời đi” về mức bằng chứng?
2. Tại sao vẫn đưa phương án giữ nguyên vào bảng khi nhóm rất muốn thay đổi?
3. Phân biệt đánh đổi, rủi ro và điều kiện không được vi phạm bằng vai trò của chúng trong quyết định.
4. Vì sao duyệt ba tuần công không tự động là cam kết giao trong ba tuần lịch?
5. Mục tiêu kỳ vọng và lợi ích tối thiểu đáng đầu tư khác nhau thế nào? Đạt điểm ước lượng mục tiêu có đủ để tuyên bố thắng không?
6. Nếu thay cách kể cho lãnh đạo và kỹ thuật, những nội dung nào phải giữ nhất quán? Nếu tranh luận là ưu tiên quý, thêm phỏng vấn có tự giải quyết được không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Câu đầu là quan sát hành vi; câu sau là kết luận nhân quả cần kiểm tra các giải thích khác và có thiết kế kiểm chứng phù hợp. Dùng câu đầu để chỉ nơi cần tìm hiểu, không tự biến nó thành bằng chứng giải pháp chắc chắn đúng.
2. Giữ nguyên là mốc so chi phí và hệ quả của việc thay đổi hoặc chờ. Bỏ nó ra khiến nhóm không thấy đầy đủ chi phí cơ hội và có thể bỏ qua lựa chọn hợp lý khi bằng chứng chưa đủ.
3. Đánh đổi là giá trị chủ động chấp nhận mất để đạt giá trị khác; rủi ro là kết quả bất lợi có thể xảy ra; điều kiện bắt buộc là giới hạn không được vượt. Phải thể hiện riêng để người duyệt không vô tình coi một vi phạm quyền truy cập là cái giá có thể chấp nhận.
4. Tuần công đo lượng nỗ lực, còn tuần lịch phụ thuộc năng lực thực sự sẵn có, phụ thuộc công việc và trình tự kiểm thử. Chỉ sau khi nhóm thực hiện xác nhận mới có cơ sở hứa lịch giao.
5. Mục tiêu kỳ vọng thể hiện mức tác động nhóm muốn kiểm chứng; lợi ích tối thiểu xác định mức đáng đầu tư. Điểm ước lượng chạm mục tiêu chưa đủ nếu độ bất định lớn, dữ liệu lỗi hoặc chỉ số bảo vệ không đạt; quy tắc kết luận cần được chốt trước khi xem kết quả.
6. Giữ nguyên dữ kiện, mẫu số, giới hạn bằng chứng, phạm vi, chi phí cơ hội và điều kiện dừng; chỉ đổi mức chi tiết và điểm nhấn. Nếu bất đồng nằm ở ưu tiên quý, cần người có quyền quyết định mục tiêu cân đối cam kết, không dùng thêm phỏng vấn cùng loại để né quyết định đó.

</details>

## Checklist nghiệm thu đề xuất

- [ ] Yêu cầu quyết định nêu ai duyệt, duyệt việc gì, giới hạn nguồn lực và thời hạn phản hồi.
- [ ] Phát biểu vấn đề nêu nhóm người dùng, bối cảnh, trở ngại và kết quả bị ảnh hưởng, không cài sẵn tên tính năng.
- [ ] Từng bằng chứng quan trọng có nguồn, kỳ thu thập, đối tượng, mẫu số và định nghĩa sự kiện để kiểm tra lại.
- [ ] Quan sát, diễn giải và dự báo được phân biệt; mục tiêu giả định không bị trình bày như kết quả đã đo.
- [ ] Tỷ lệ dùng cùng điều kiện đủ dữ liệu; điểm phần trăm không bị nhầm với phần trăm tương đối; không cộng trùng nguồn phản hồi.
- [ ] Bảng lựa chọn dùng cùng tiêu chí, có giữ nguyên hoặc hoãn và đánh dấu phương án vượt giới hạn.
- [ ] Đánh đổi nêu rõ công việc bị dời và bên xác nhận cam kết liên quan; tổng công không bị đánh đồng với lịch giao.
- [ ] Kế hoạch thử nêu chỉ số chính, chỉ số bảo vệ, đơn vị phân nhóm, cách xét độ bất định và người chốt điều kiện trước khi chạy.
- [ ] Có quy tắc cho dữ liệu chưa đủ, cam kết xung đột và lỗi nghiêm trọng; nêu ai dừng hoặc xin quyết định lại.
- [ ] Biên bản ghi rõ chấp thuận, từ chối hay chờ; mọi điều kiện có chủ trách nhiệm và mốc xem lại, không coi im lặng là duyệt.

## Kết luận

Một đề xuất đáng tin không làm biến mất bất định. Nó làm bất định trở nên nhìn thấy và có thể quản lý: vấn đề được phát biểu rõ, bằng chứng có giới hạn minh bạch, lựa chọn được so công bằng và đánh đổi được gọi đúng tên.

Hãy kết thúc bằng một yêu cầu quyết định cụ thể cùng điều kiện xem xét lại. Khi người nghe hiểu không chỉ “nên làm gì” mà cả “vì sao, thay cho việc gì, và khi nào phải đổi hướng”, cuộc trình bày mới thực sự giúp các bên liên quan cùng quản lý sản phẩm.

## Tài liệu tham khảo

1. [Atlassian Team Playbook: DACI Decision-Making Framework](https://www.atlassian.com/team-playbook/plays/daci): tra cứu cách phân vai điều phối, phê duyệt, đóng góp và nhận thông tin, cùng cấu trúc ghi quyết định để không nhầm người góp ý với người có quyền duyệt.
2. [GOV.UK Service Manual: Analyse a research session](https://www.gov.uk/service-manual/user-research/analyse-a-research-session): tra cứu cách tách quan sát khỏi diễn giải, tổng hợp phát hiện rồi xác định hành động và chia sẻ với các bên liên quan.
3. [HM Treasury: The Green Book](https://www.gov.uk/government/publications/the-green-book--2): tra cứu nguyên tắc thẩm định các lựa chọn theo mục tiêu, lợi ích, chi phí, rủi ro và bất định. Đây là hướng dẫn thẩm định khu vực công; bài học chỉ vận dụng tư duy so sánh minh bạch, không coi đó là nghĩa vụ pháp lý cho mọi quyết định sản phẩm.
