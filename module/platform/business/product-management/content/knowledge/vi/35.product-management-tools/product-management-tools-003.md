# Liên kết ý tưởng trong Jira Product Discovery với phản hồi khách hàng và công việc triển khai trên Jira

> **Trọng tâm bài học:** Nối phản hồi có mã nguồn với insight, idea, phiên bản PRD và công việc triển khai để đọc được cả căn cứ lẫn phần còn chờ xác nhận. **Nguyên tắc cốt lõi:** Tách dữ kiện khỏi diễn giải, chỉ chọn một nơi quản lý trạng thái giao việc và không xem liên kết công cụ hay phần trăm hoàn tất là bằng chứng đã duyệt hoặc đã tạo giá trị.

## Mục tiêu học tập

- Phân biệt nguồn phản hồi, insight, idea và công việc triển khai bằng câu hỏi mà mỗi đối tượng trả lời.
- Thiết kế hồ sơ insight có mã, bối cảnh, câu gốc, nhận định, giới hạn và cách truy xuất phù hợp quyền xem.
- Lựa chọn tạo mới hoặc liên kết công việc trong Delivery; kiểm chứng liên kết hai chiều thay vì chỉ dán URL.
- Đối chiếu phiên bản PRD và xác nhận của người duyệt trước khi bàn giao, xử lý được tình huống thiếu quyền hoặc thay đổi phạm vi.
- Dựng bộ hồ sơ Q01 mô phỏng có Jira là nguồn trạng thái duy nhất, Linear chỉ tham chiếu và Confluence ghi đúng phần còn chờ.

Một công việc có trạng thái “xong” trên Jira chưa trả lời được vì sao đội ngũ làm nó, đã nghe khách hàng nào, hay kết quả có giải quyết đúng vấn đề không. Ngược lại, một bảng ý tưởng có nhiều phản hồi cũng chưa chỉ ra đội nào đang triển khai và phạm vi nào đã được duyệt. Product Manager cần một chuỗi có thể lần theo từ bằng chứng đến quyết định rồi đến công việc thực tế.

Bài học thuộc chương **Công cụ quản lý sản phẩm** của module **PRODUCT_MANAGEMENT**, tập trung vào việc dùng công cụ để giữ mạch lập luận sản phẩm: xác định vấn đề người dùng, kiểm chứng giả thuyết, ưu tiên theo giá trị, bàn giao triển khai và quay lại đánh giá kết quả. Đích đến không phải tạo thật nhiều thẻ, mà là để người tiếp nhận công việc trả lời được: **làm cho ai, vì sao làm, dựa vào đâu, ai duyệt và đang triển khai phần nào**.

## Ý tưởng, bằng chứng và công việc là ba đối tượng khác nhau

Trong bài này, dùng ba khái niệm:

| Đối tượng | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Ý tưởng sản phẩm | Có cơ hội hoặc vấn đề nào đáng tìm hiểu, giải quyết? | Giúp người chơi hiểu trạng thái nhận thưởng khi mất phản hồi |
| Bằng chứng và diễn giải | Điều gì đã được quan sát; nhóm hiểu điều đó như thế nào? | Một câu phỏng vấn nguyên văn, bối cảnh của câu nói và nhận định có giới hạn |
| Công việc triển khai | Ai thực hiện thay đổi nào, theo phạm vi và điều kiện nghiệm thu nào? | Cải thiện cách hiển thị trạng thái nhận thưởng đã được duyệt |

Jira Product Discovery, viết tắt là **JPD**, có đối tượng idea và phần insights để đưa thông tin về nhu cầu người dùng vào thảo luận ưu tiên. Insight có thể bắt nguồn từ trích đoạn phỏng vấn, nghiên cứu hoặc yêu cầu hỗ trợ. Tuy nhiên, một mục được lưu dưới tên “insight” trong công cụ không tự chứng minh rằng diễn giải của người nhập là đúng. [Nguồn: Atlassian, What are insights?](https://support.atlassian.com/jira-product-discovery/docs/what-are-insights/)

Một ý tưởng có thể cần nhiều bằng chứng, trong đó có bằng chứng không ủng hộ giải pháp đang được đề xuất. Ví dụ, người muốn nhìn rõ số vàng và người không muốn đóng thêm hộp thoại đều có liên quan đến trải nghiệm nhận thưởng. Nếu chỉ gắn ý kiến ủng hộ hộp thoại, nhóm đã làm sai lệch hồ sơ trước khi bắt đầu triển khai.

Các mối quan hệ cần giữ có thể biểu diễn như sau:

```mermaid
flowchart TD
    S["Nguồn phản hồi được phép dùng"] --> I["Insight: câu gốc và diễn giải riêng"]
    I --> A["Idea JPD: vấn đề và giả thuyết"]
    A --> D["PRD và quyết định theo phiên bản"]
    A -->|"Liên kết Delivery"| J["Jira: công việc dự kiến và nguồn trạng thái"]
    D --> G{"Đủ phạm vi, phép đo và quyền xem?"}
    J --> G
    G -->|"Chưa"| H["Giữ chờ xác nhận, ghi phần thiếu"]
    H -->|"Bổ sung hồ sơ"| D
    G -->|"Đã xác nhận"| T["Bàn giao theo phiên bản được duyệt"]
    T --> N["Nghiệm thu và phát hành"]
    N --> O["Thu bằng chứng về kết quả người dùng"]
    O -->|"Cập nhật giả thuyết"| A
```

Mũi tên trong sơ đồ diễn tả quan hệ truy xuất do nhóm duy trì, không phải lời khẳng định rằng mọi dữ liệu tự động đồng bộ giữa các ứng dụng. Có thể chuẩn bị và liên kết một công việc còn chờ; chỉ nhánh đã đủ xác nhận mới cho phép bàn giao triển khai.

## Xác định nơi giữ thông tin gốc trước khi liên kết

Không cần đặt toàn bộ nội dung trong một công cụ. Cần xác định **nơi có quyền quyết định đối với từng loại thông tin**. Đây là thỏa thuận vận hành của nhóm, không phải cấu hình mặc định của JPD hay Jira.

| Loại thông tin | Nơi giữ thông tin gốc trong ví dụ | Cách dùng ở nơi khác |
|---|---|---|
| Tài liệu nghiên cứu | Kho nghiên cứu được cấp quyền | Dùng mã và trích đoạn đã ẩn danh; không phát tán cả hồ sơ |
| Vấn đề, giả thuyết, quyết định ưu tiên | Idea trên JPD | Công việc Jira dẫn về idea |
| Phạm vi PRD, người duyệt, lý do đổi | Tài liệu quyết định trên Confluence | Idea và Jira dẫn tới đúng phiên bản được duyệt |
| Người thực hiện và trạng thái giao việc | Jira | Đọc trạng thái qua liên kết, không sửa một bản sao độc lập |
| So sánh cách mô tả công việc | Bản mô phỏng Linear | Chỉ phục vụ học tập, không điều phối việc thật |

“Nơi duy nhất quản lý trạng thái giao việc” không có nghĩa ý tưởng nghiên cứu cũng phải mang cùng trạng thái với công việc kỹ thuật. Nhóm có thể còn đang xác minh nhu cầu trong khi một việc khảo sát kỹ thuật đã hoàn tất. Hai loại trạng thái trả lời hai câu hỏi khác nhau.

Đặt tên trường theo ý nghĩa nghiệp vụ trước. Những mục như “Điều chưa biết”, “Nguồn xác nhận” và “Phiên bản PRD được duyệt” có thể là các dòng trong mô tả. Không giả định công cụ có sẵn một trường chuẩn cho mọi mục, cũng không cần yêu cầu quản trị viên tạo nhiều trường tùy chỉnh ngay từ đầu.

## Chuẩn bị hồ sơ phản hồi có thể truy xuất

### Giữ dữ kiện gốc tách khỏi nhận định

Một hồ sơ phản hồi tối thiểu nên có:

- Mã nguồn ổn định, chẳng hạn mã cuộc phỏng vấn đã ẩn danh.
- Hoàn cảnh xảy ra vấn đề, gồm sự kiện hoặc điều kiện mà người tham gia đề cập.
- Trích đoạn nguyên văn, đánh dấu rõ nếu đã lược bớt.
- Nhận định của người nghiên cứu, không đặt trong dấu ngoặc kép như lời khách hàng.
- Giới hạn của nhận định và câu hỏi cần xác minh tiếp.
- Đường dẫn đến nguồn được phép chia sẻ, nếu có; người giữ nguồn khi tài liệu bị hạn chế.

Không có đường dẫn thật thì ghi “chưa có đường dẫn nguồn”, giữ mã và yêu cầu bổ sung trước bàn giao. Không tạo URL giả cho đẹp hồ sơ. Mã truy xuất chỉ hữu ích khi có người chịu trách nhiệm giúp người được phép tìm lại nguồn.

Ví dụ minh họa về cấu trúc, chưa phải một bản ghi đã tạo trong ứng dụng:

```text
Nguồn: PV01
Bối cảnh: Kết nối bị ngắt
Nguyên văn: “Tôi thấy nút vẫn sáng nên tưởng mình chưa nhận được.”
Nhận định của nhóm: Trạng thái nút có thể khiến người chơi hiểu sai kết quả.
Giới hạn: Câu nói không chứng minh giao dịch thất bại hoặc cộng thưởng hai lần.
Câu hỏi tiếp: Người chơi đã thấy gì ngay trước và sau gián đoạn?
Truy xuất: Mã PV01 trong bộ dữ liệu học tập đã ẩn danh.
```

### Kiểm soát trùng lặp và quyền xem

Một câu nói được trích trong hai báo cáo vẫn là một nguồn gốc. Đừng biến số lượng insight thành số khách hàng duy nhất, hoặc coi người phản hồi nhiều lần là nhiều người khác nhau. Khi cần đếm người hay tài khoản, phải có quy tắc nhận diện được phép sử dụng và mẫu số rõ ràng.

Trước khi đưa phản hồi vào idea hoặc công việc Jira, kiểm tra đối tượng đọc ở đích. Một nhóm phát triển có thể cần biết nhu cầu và điều kiện nghiệm thu nhưng không cần tên, địa chỉ liên hệ, bản ghi âm hay tài khoản của người tham gia. Quyền xem tài liệu gốc và quyền xem thẻ triển khai phải được kiểm tra riêng. Một liên kết hỏng quyền truy cập cần được xử lý bằng cấp quyền đúng đối tượng hoặc cung cấp bản tóm lược đã được phép, không bằng việc sao chép toàn bộ nội dung nhạy cảm sang nơi rộng quyền hơn.

Nếu dùng AI để hỗ trợ tóm tắt, chỉ đưa nội dung đã được phép và vẫn giữ đối chiếu với mã nguồn. Đoạn tổng hợp do AI viết không thay thế cho nguồn gốc, cũng không được làm chứng cứ cho chính nó.

## Tạo idea đủ rõ để thảo luận giá trị

### Thao tác và điều kiện truy cập

Trong JPD Cloud, cần có space và quyền tạo idea phù hợp. Creator có thể tạo idea; contributor chỉ tạo được khi tính năng này được cho phép trong space. Mở đúng space, dùng thao tác tạo idea trong view, đặt tên và điền mô tả rồi lưu. Không dùng việc nhìn thấy một view làm bằng chứng rằng mọi thao tác đều được cấp quyền. [Nguồn: Atlassian, Create ideas](https://support.atlassian.com/jira-product-discovery/docs/create-ideas-from-the-create-blue-button/)

Tên và vị trí một số nhãn có thể khác giữa trải nghiệm giao diện đang được triển khai. Bài dùng “space” và “work item” theo tài liệu Atlassian; môi trường học có thể còn hiển thị “project”, “issue” hoặc “delivery ticket”. Hãy nhận diện chức năng và kiểm tra tài liệu tương ứng, thay vì cố làm đúng vị trí nút trong một ảnh chụp cũ.

### Nội dung của một idea

Một tên idea tốt nêu vấn đề hoặc kết quả mong muốn, tránh biến một giải pháp chưa kiểm chứng thành mệnh lệnh. “Làm rõ trạng thái nhận Q01 khi mất phản hồi” giữ nhiều hướng giải quyết hơn “Bắt buộc mở hộp thoại nhận thưởng”.

Có thể bắt đầu từ khung mô tả sau:

```text
Vấn đề: Ai đang gặp khó khăn gì, trong hoàn cảnh nào?
Giá trị kỳ vọng: Nếu giải quyết được, trải nghiệm hoặc kết quả nào sẽ tốt hơn?
Bằng chứng hiện có: Mã nguồn và liên kết tới các insight liên quan.
Giới hạn: Chưa biết gì; không được suy ra điều gì từ dữ liệu hiện tại?
Giả thuyết: Thay đổi nào có thể tạo ra kết quả kỳ vọng?
Cách kiểm chứng: Cần quan sát hoặc đo gì trước và sau triển khai?
Phạm vi đang cân nhắc: Phần nào thuộc ý tưởng, phần nào không thuộc?
Quyết định gần nhất: Chưa duyệt / đã duyệt phần nào, bởi ai, theo tài liệu nào?
```

Đây là mẫu nội dung do nhóm lựa chọn. Nó không yêu cầu một loại work item, trạng thái hay bộ trường dựng sẵn cụ thể.

Một idea chưa được duyệt vẫn có thể có một việc kỹ thuật nhằm tìm hiểu tính khả thi. Khi đó, ghi rõ mục tiêu của việc kỹ thuật là thu hẹp bất định, không để sự tồn tại của thẻ Jira bị hiểu thành cam kết phát hành tính năng.

## Gắn phản hồi bằng insights thay vì chôn trong bình luận

Để thêm một insight trực tiếp, mở idea, chọn **Insights → Create an insight**, nhập mô tả và thêm liên kết nguồn nếu phù hợp. Có thể dùng labels để phân loại rồi chọn **Create**. Atlassian cho phép tạo insight không cần nối tới một ứng dụng dữ liệu được hỗ trợ; một liên kết thông thường không đồng nghĩa dữ liệu ở nguồn sẽ được trích xuất hay cập nhật tự động. [Nguồn: Atlassian, Create insights in your idea](https://support.atlassian.com/jira-product-discovery/docs/create-insights-in-your-idea/)

Nên tách các nguồn có ý nghĩa khác nhau thành các mục dễ kiểm tra, thay vì dán một đoạn tổng kết không có mã. Với mỗi mục, người đọc phải nhìn ra phần nào là lời khách hàng và phần nào là nhận định của nhóm.

Một cách tổ chức nhãn cho bài thực hành là `Q01`, `mat-phan-hoi`, `tra-cuu-lai`, `kha-nang-tiep-can` và `can-xac-minh`. Đây là ví dụ quy ước nội bộ, không phải hệ nhãn chuẩn Atlassian. Chỉ dùng nhãn phục vụ một câu hỏi thực tế. Nhãn “ưu tiên cao” do người nhập tự chọn không thay được lý do ưu tiên.

Nếu một nguồn chỉ ủng hộ một phần ý tưởng, hãy ghi phần đó. Câu “muốn xem số vàng đã cộng” ủng hộ nhu cầu xác nhận kết quả, chưa chỉ định phải dùng hộp thoại. Câu “đừng bắt tôi đóng thêm một hộp thoại” giới hạn giải pháp chặn luồng chơi. Cả hai cần hiện diện khi đội thảo luận cùng một idea.

Một người khác nên thử đọc ngược từ nhận định về nguồn: mở idea, chọn một insight, tìm mã và kiểm tra câu gốc. Nếu không làm được, chuỗi truy xuất chưa đủ tốt dù bảng có nhiều mục.

## Chuyển ý tưởng thành công việc triển khai trên Jira

### Chọn liên kết việc có sẵn hoặc tạo việc mới

Trước khi tạo, tìm trong phạm vi đội phụ trách xem công việc tương đương đã có chưa. Tạo thẻ mới cho một yêu cầu đã được đội xử lý dễ tạo hai người phụ trách và hai trạng thái mâu thuẫn. Thống nhất phạm vi với người chịu trách nhiệm triển khai trước khi xem việc liên kết là hoàn tất bàn giao.

Trong idea, mở **Delivery**. Cần là creator/admin của JPD và có quyền phù hợp ở Jira.

- **Đã có việc:** chọn **Link a Jira work item**, chọn site, space và công việc, rồi **Add**.
- **Chưa có việc:** chọn **+ Create work item**, chọn đích và loại công việc, kiểm tra tên rồi **Create**.

Bài tập dùng cùng site Cloud. Với instance từ xa, cần quản trị viên thiết lập liên kết ứng dụng. Kiểm tra công việc xuất hiện trong Delivery và truy được idea từ Jira. [Nguồn: Atlassian, hướng dẫn liên kết Delivery](https://support.atlassian.com/jira-product-discovery/docs/link-an-idea-to-a-jira-issue/)

Liên kết Delivery khác với dán URL trong mô tả: URL giúp đi đến tài liệu, còn quan hệ Delivery phục vụ theo dõi triển khai. Không ghi đã nối Delivery khi mới dán đường dẫn.

### Bàn giao phạm vi, không chỉ bàn giao tiêu đề

Đội phát triển cần đủ thông tin để thực hiện và nghiệm thu mà không phải suy diễn từ câu phỏng vấn. Một công việc nên có:

| Mục bàn giao | Nội dung cần có |
|---|---|
| Mục tiêu của thay đổi | Kết quả người dùng cần đạt, không chỉ tên thành phần giao diện |
| Liên kết ngữ cảnh | Idea và PRD đúng phiên bản được duyệt |
| Phạm vi | Luồng nào được xử lý, ngoại lệ quan trọng, phần nào chưa làm |
| Điều kiện chấp nhận | Hành vi quan sát được để xác định đúng hoặc sai |
| Người phụ trách | Người thực hiện và người xác nhận kết quả, theo thỏa thuận của đội |
| Cách kiểm chứng hiệu quả | Phép đo hoặc kế hoạch kiểm tra; điều kiện chưa chốt phải ghi rõ |

Không bắt buộc một idea phải tương ứng đúng một epic. Quan hệ nên phản ánh phạm vi thực tế. Bài thực hành dùng một công việc triển khai để học cách nối mạch; trong dự án thật có thể cần tách nhỏ sau khi đã hiểu rõ thay đổi. Không liên kết cả một epic lớn chỉ vì nó chứa một việc nhỏ có liên quan, rồi diễn giải toàn bộ tiến độ epic là tiến độ của ý tưởng này.

Jira còn có liên kết giữa các work item như quan hệ phụ thuộc hoặc liên quan. Nhóm chọn loại quan hệ phù hợp với ý nghĩa thực, thay vì dùng mọi liên kết như “chặn”. Cách nối các công việc Jira với nhau là chức năng riêng, không thay cho quan hệ Delivery từ idea. [Nguồn: Atlassian, Link work items](https://support.atlassian.com/jira-software-cloud/docs/link-issues/)

## Đọc trạng thái triển khai mà không đánh đồng với giá trị sản phẩm

Delivery progress được tính từ công việc đã liên kết. Atlassian cung cấp cách tính theo số lượng work item hoặc story points và các chế độ xét cấu trúc công việc khác nhau. Chế độ **Simple** chỉ tổng hợp các công việc được liên kết, không xét việc con. Cấu hình áp dụng cho toàn space, nên không thay đổi chỉ để một idea trông “đúng hơn”. [Nguồn: Atlassian, Configure the delivery progress field](https://support.atlassian.com/jira-product-discovery/docs/configure-the-delivery-progress-field/)

Để đọc một con số tiến độ, phải biết:

1. Những công việc nào đang được liên kết và phần phạm vi nào chưa được đưa vào.
2. Nhóm đang đếm công việc hay dùng ước lượng.
3. Công việc con có được tính theo cấu hình đang dùng không.
4. Định nghĩa “hoàn tất” của đội có gồm kiểm thử và phát hành hay chỉ hoàn tất phát triển.

Phần trăm hoàn tất là tín hiệu thực thi, không phải phần trăm người dùng được hưởng lợi. “Tất cả việc đã đóng” không chứng minh trạng thái nhận thưởng dễ hiểu, không gây cản trở và có thể tiếp cận. Sau triển khai, Product Manager phải trở lại giả thuyết và bằng chứng về kết quả.

Không cần tạo một cột trạng thái giao việc thủ công khác trên JPD để cập nhật song song với Jira. Nếu có báo cáo tĩnh, ghi rõ đó là ảnh chụp tại một thời điểm và dẫn tới công việc gốc. Khi báo cáo khác Jira, kiểm tra công việc gốc trước rồi sửa báo cáo, không yêu cầu kỹ sư cập nhật hai nơi.

Trong Jira, quyền tạo việc, sửa trường và chuyển trạng thái là các quyền khác nhau; quyền liên kết cũng có điều kiện riêng. Một người thấy được công việc không có nghĩa người đó sửa được mọi thứ. Khi thao tác không khả dụng, kiểm tra quyền và workflow với quản trị viên thay vì tạo một thẻ thay thế ở nơi khác. [Nguồn: Atlassian, Work item permissions in a space](https://support.atlassian.com/jira-cloud-administration/docs/work-item-permissions/)

## Dùng Confluence để giữ quyết định và phiên bản PRD

Có thể đưa URL của trang Confluence vào mô tả idea hoặc dùng trường Hyperlink trong JPD để dẫn đến đặc tả. Bài này chỉ cần liên kết đến một hồ sơ quyết định đã được cấp quyền phù hợp. [Nguồn: Atlassian, Use Confluence with Jira Product Discovery](https://support.atlassian.com/jira-product-discovery/docs/use-confluence-with-jira-product-discovery/)

Tên phiên bản PRD trong ví dụ là quy ước quản lý nội dung của nhóm. Nó không phải bằng chứng có sẵn rằng một người đã phê duyệt. Trang ghi chép, bình luận thảo luận hoặc lịch sử thay đổi không nên bị đọc thành quyết định duyệt nếu chưa có xác nhận rõ.

Một bản ghi quyết định tối thiểu gồm:

| Nội dung | Cách ghi hữu ích |
|---|---|
| Quyết định | Duyệt phần nào, từ chối hoặc hoãn phần nào |
| Người duyệt | Tên hoặc vai trò cần xác nhận; không điền như đã duyệt khi còn chờ |
| Phiên bản PRD | Mã phiên bản và nơi truy cập chính xác |
| Căn cứ | Mã phản hồi, kết quả kiểm tra, giới hạn mẫu |
| Lý do thay đổi | Vì sao bản mới khác bản cũ, nhận định nào đã bị loại bỏ |
| Ảnh hưởng đến triển khai | Công việc nào phải sửa phạm vi hoặc kiểm tra lại |
| Bước tiếp theo | Ai làm gì, điều kiện nào cần đạt trước khi bàn giao |

Nếu đổi ý tưởng sau khi việc Jira đã bắt đầu, cập nhật quyết định trước, thông báo đúng người chịu trách nhiệm và chỉ ra phần phạm vi bị ảnh hưởng. Không âm thầm thay bản PRD rồi coi liên kết cũ đã đủ truyền đạt thay đổi. Nếu buộc phải lưu tóm lược ở nhiều nơi, ghi rõ nguồn chuẩn và phiên bản mà mỗi tóm lược đang phản ánh.

## Sản phẩm mẫu: nối hồ sơ Q01 từ phản hồi đến triển khai

### Đề bài và dữ liệu được sử dụng

**Mã tình huống: `nghien-cuu-va-do-luong-q01`.** Bài này chỉ thực hành nhánh nối công cụ nghiên cứu, JPD, Jira và hồ sơ quyết định. Không sử dụng bảng sự kiện đo lường, các lần thử ra mắt hay giả định tính điểm ưu tiên của các nhánh khác để bổ sung bằng chứng cho ý tưởng.

Hành Trình Sao thử cách hiển thị trạng thái sau khi mất phản hồi. Trong mùa **M01**, mỗi tài khoản đủ điều kiện chỉ nhận **Q01 một lần, trị giá 100 vàng**. Dữ liệu là giả lập.

| Mã | Hoàn cảnh | Câu gốc |
|---|---|---|
| PV01 | Kết nối bị ngắt | “Tôi thấy nút vẫn sáng nên tưởng mình chưa nhận được.” |
| PV02 | Vừa thắng trận | “Tôi muốn xem số vàng đã cộng trước khi thoát màn.” |
| PV03 | Chơi các trận liên tiếp | “Tôi muốn vào trận kế tiếp ngay, đừng bắt tôi đóng thêm một hộp thoại.” |
| PV04 | Mở lại ứng dụng sau khi mất mạng | “Tôi cần chỗ xem lại lần nhận gần nhất.” |
| PV05 | Dùng trình đọc màn hình | “Tôi nghe thấy chữ đang chờ, sau đó chẳng nghe gì nữa.” |

Hồ sơ kiểm tra riêng **GD01** cho biết hai yêu cầu cho cùng Q01 của **P01** trỏ tới **một bút toán cộng 100 vàng**. Không có khóa nối người trả lời phỏng vấn với P01. GD01 do người rà soát giữ để kiểm tra riêng, không phải bằng chứng rằng một người PV cụ thể đã nhận thưởng một hay hai lần. Chỉ các câu đã ẩn danh và mã PV được phép dùng để thử công cụ AI; loại tên, địa chỉ liên hệ, bản ghi âm và mã tài khoản khỏi đầu vào.

Bản tóm tắt AI hiện có nhận định sai rằng cả năm người đều muốn hộp thoại bắt buộc, gán cho PV02 lời nói bị trừ vàng, gán GD01 cho PV01 và đề xuất bỏ thông báo âm thanh. PRD gợi ý chỉ viết “Khi thành công thì hiện hộp thoại, mục tiêu là phản hồi nhanh hơn”. Đây là nội dung phải kiểm chứng, không phải phạm vi đã được duyệt.

### Quy trình xây dựng hồ sơ mẫu

1. Soạn một idea trên JPD về trạng thái nhận Q01 sau gián đoạn. Giữ câu hỏi sản phẩm mở, không mặc định hộp thoại bắt buộc là giải pháp cuối cùng.
2. Gắn các phản hồi PV liên quan dưới dạng insights hoặc dựng bản mô phỏng có cùng cấu trúc. Mỗi mục phải có mã, câu gốc, bối cảnh, nhận định và giới hạn. Giữ PV03 khi cân nhắc nhu cầu PV02; không bỏ PV05 vì chỉ có một người nêu vấn đề tiếp cận.
3. Chuẩn bị **một** công việc triển khai trên Jira, nối qua Delivery nếu có môi trường học được cấp quyền. Ghi đúng idea và bản PRD mà công việc dựa vào. Bản chưa được duyệt phải thể hiện trạng thái chờ, không trình bày như đội đã cam kết làm.
4. Mô tả **cùng công việc đó** trong một bản mô phỏng Linear khác để so sánh cách diễn đạt. Không tạo một luồng điều phối việc thứ hai và không giả định có đồng bộ tự động giữa Linear với Jira.
5. Chọn một nơi duy nhất quản lý người thực hiện và trạng thái giao việc. Với bài này, chọn Jira; bản Linear ghi rõ “mô phỏng, không dùng giao việc”.
6. Soạn bản ghi Confluence về phiên bản PRD, người duyệt và lý do thay đổi. Product Manager duyệt phạm vi; người phụ trách phân tích xác nhận phép đo trước khi chuyển đội phát triển. Nếu chưa xác nhận, ghi “chờ duyệt” và nêu phần còn thiếu.

Có thể hoàn thành trên giấy hoặc bằng bảng Markdown nếu không có sandbox. Khi đó phải đánh dấu “mô phỏng”, dùng mã minh họa và mô tả liên kết cần tạo; không báo đã tạo dữ liệu trên dịch vụ thật.

Đầu ra của quy trình là bộ hồ sơ có thể rà soát đầu-cuối: bảng nguồn, idea, một công việc Jira dự kiến, bản mô phỏng Linear của cùng việc và bản ghi quyết định Confluence. Trạng thái chờ trong đầu ra là kết quả hợp lệ của rà soát, không phải bằng chứng đội đã nhận triển khai.

### Một cách đối chiếu hồ sơ bằng chứng

| Mã | Nhận định được nguồn hỗ trợ | Điều không được suy ra |
|---|---|---|
| PV01 | Người tham gia hiểu trạng thái nút là chưa nhận được khi kết nối bị ngắt | Không chứng minh đã cộng hai lần hoặc bị trừ vàng |
| PV02 | Muốn nhìn thấy số vàng đã cộng trước khi rời màn | Không khẳng định muốn hộp thoại bắt buộc; không nói bị trừ vàng |
| PV03 | Muốn tiếp tục chơi, không muốn bị buộc đóng thêm hộp thoại | Không chứng minh mọi thông tin xác nhận đều không cần thiết |
| PV04 | Có nhu cầu xem lại lần nhận gần nhất sau khi mở lại ứng dụng | Chưa xác định được cách bố trí hay phạm vi lịch sử tối ưu |
| PV05 | Người dùng trình đọc màn hình không nghe thấy cập nhật sau trạng thái chờ | Không có cơ sở bỏ thông báo âm thanh hoặc xem khả năng tiếp cận là tùy chọn |
| GD01, kiểm tra riêng | Hai yêu cầu cùng Q01 của P01 liên hệ với một bút toán 100 vàng | Không được gắn P01 với PV01 hoặc suy rộng thành kết luận cho mọi tài khoản |

Năm trích đoạn phỏng vấn là dữ liệu định tính để xác định nhu cầu và giả thuyết. Chúng không chứng minh tỷ lệ gặp lỗi trong toàn bộ người chơi. Đặc biệt, không có phát biểu bị trừ vàng hoặc bằng chứng cộng hai lần trong hồ sơ này.

### Idea và công việc triển khai mẫu

Các mã `IDEA-Q01`, `JIRA-Q01` và `LIN-MOCK-Q01` dưới đây chỉ là nhãn mô phỏng, không phải khóa công việc đã tồn tại trên dịch vụ.

```text
IDEA-Q01
Tên: Làm rõ trạng thái nhận Q01 khi mất phản hồi
Vấn đề: Người chơi có thể không hiểu đã nhận thưởng hay chưa khi luồng bị gián đoạn.
Giá trị kỳ vọng: Biết trạng thái và có thể tiếp tục chơi hoặc tra cứu lại phù hợp.
Bằng chứng: PV01, PV02, PV03, PV04, PV05, mỗi nguồn được lưu riêng và có giới hạn.
Giả thuyết đang kiểm chứng: Xác nhận rõ trong ngữ cảnh và khả năng xem lại
có thể giải quyết nhu cầu mà không buộc mọi người đóng thêm hộp thoại.
Chưa biết: Cách hiển thị nào giúp người chơi hiểu đúng mà ít gây cản trở nhất.
Ràng buộc: Q01 trong M01 chỉ cấp một lần, 100 vàng cho tài khoản đủ điều kiện;
phải xử lý nhu cầu tiếp cận, không xem đó là phần thêm nếu còn thời gian.
PRD: PRD-Q01 v0.2, bản đề xuất chờ xác nhận.
Delivery dự kiến: JIRA-Q01, chưa được xem là cam kết trước khi duyệt.
```

Đoạn về xác nhận trong ngữ cảnh và xem lại là **giả thuyết của nhóm**, không được ghi như nguyên văn do tất cả người tham gia cùng yêu cầu. Ý tưởng cũng không đính kèm GD01 vào đầu vào AI hay dùng nó để xác nhận hành vi của PV01.

```text
JIRA-Q01 — Công việc triển khai dự kiến
Mục tiêu: Làm rõ trạng thái nhận Q01 sau gián đoạn theo phạm vi được duyệt.
Ngữ cảnh: IDEA-Q01; bằng chứng PV01–PV05 trong hồ sơ đã ẩn danh.
Phạm vi đề xuất: Xử lý phần xác nhận trạng thái và đường tra cứu lại;
không mặc định hộp thoại bắt buộc, không đổi điều kiện hay giá trị thưởng.
Tham chiếu: PRD-Q01 v0.2; hồ sơ quyết định trên Confluence.
Điều kiện để bắt đầu: Product Manager duyệt phạm vi;
người phụ trách phân tích xác nhận phép đo; đội triển khai làm rõ phần còn thiếu.
Nghiệm thu cần làm rõ trong PRD: Người dùng hiểu đúng trạng thái kể cả sau
mất phản hồi; không vượt quy tắc một lần/100 vàng; cập nhật phải tiếp cận được.
Người thực hiện: Chưa phân công trong mô phỏng.
Trạng thái: Chờ xác nhận phạm vi, chưa coi là đang triển khai.
Nguồn chuẩn về giao việc: Jira.
```

Công việc trên đã có lý do tồn tại và giới hạn, nhưng **chưa đủ để tự động chuyển sang làm**. PRD vẫn cần mô tả hành vi cụ thể, các ngoại lệ và tiêu chí đo kiểm chứng được. “Phản hồi nhanh hơn” không nêu rõ đo gì, từ mốc nào, trên tập nào và điều kiện đạt ra sao. Không tự thêm một ngưỡng thời gian để làm bản PRD trông hoàn chỉnh. Đây là điểm cần người phụ trách xác nhận trước bàn giao.

Bản Linear tương ứng chỉ cần ghi cùng mục tiêu, phạm vi, liên kết ngữ cảnh và phần còn chờ, kèm dòng:

```text
LIN-MOCK-Q01
Bản mô phỏng của JIRA-Q01 để so sánh cách mô tả công việc.
Không dùng phân công hoặc cập nhật trạng thái thực thi.
Nguồn chuẩn khi làm việc thật: JIRA-Q01 trên Jira.
Không có cơ chế đồng bộ được giả định trong bài này.
```

Không đặt một người phụ trách khác hoặc đánh dấu hoàn tất ở bản mô phỏng rồi dùng nó làm báo cáo tiến độ. Nếu sau này nhóm chọn Linear thay Jira, phải có quyết định chuyển nguồn chuẩn và quy tắc xử lý bản cũ, không duy trì hai nơi cùng có quyền quyết định trạng thái.

### Bản ghi quyết định mẫu trên Confluence

Bảng dưới là hồ sơ đề xuất trong bài tập, chưa phải quyết định đã được phê duyệt.

| Mục | Nội dung mẫu |
|---|---|
| Tài liệu | PRD-Q01 v0.2, bản đề xuất thay cho bản AI gợi ý |
| Trạng thái duyệt | Chờ duyệt phạm vi và xác nhận phép đo |
| Người duyệt phạm vi | Product Manager, chưa có xác nhận trong mô phỏng |
| Người xác nhận phép đo | Người phụ trách phân tích, chưa có xác nhận trong mô phỏng |
| Lý do sửa | Bỏ diễn giải cả năm người muốn hộp thoại; phục hồi giới hạn PV02 và PV03; giữ nhu cầu PV05; loại suy diễn nối PV01 với GD01 |
| Điểm còn mở | Hành vi ở các tình huống gián đoạn, tiêu chí nghiệm thu, phép đo có định nghĩa rõ |
| Liên kết cần có | IDEA-Q01; JIRA-Q01; hồ sơ PV đã ẩn danh trong phạm vi quyền xem phù hợp |
| Điều kiện bàn giao | Phạm vi và phép đo được xác nhận, người thực hiện đọc được nguồn cần thiết |

Khi thật sự được duyệt, điền người xác nhận và thời điểm thực tế, chỉ rõ phiên bản được duyệt. Một bản mới sửa nội dung quan trọng phải được xem xét lại theo quy trình của đội, không kế thừa nhãn “đã duyệt” của bản trước chỉ vì dùng cùng đường dẫn.

### Quy tắc nghiệm thu bộ hồ sơ và nhánh ngoại lệ

Đây là **quy tắc vận hành đề xuất của nhóm**, không phải workflow cài sẵn của Atlassian. Bảng kiểm tra hồ sơ, không tự bổ sung một ngưỡng tốc độ hay quyết định thiết kế còn thiếu trong PRD.

| Mã | Điều kiện đầu vào | Hành động và kết quả quan sát được |
|---|---|---|
| R1 | Nhận định trên idea không có câu gốc hỗ trợ, hoặc dùng GD01 để gán hành vi cho một mã PV | Loại nhận định khỏi căn cứ quyết định; ghi phần sửa trong nhật ký, không chuyển GD01 hay mã tài khoản vào đầu vào AI |
| R2 | PRD-Q01 v0.2 chưa có một trong hai xác nhận: Product Manager duyệt phạm vi, người phụ trách phân tích xác nhận phép đo | JIRA-Q01 giữ “Chờ xác nhận phạm vi”; Confluence ghi rõ xác nhận nào thiếu và người cần bổ sung; không báo đã sẵn sàng phát triển |
| R3 | Đã có hai xác nhận đúng phiên bản, hành vi và ngoại lệ đủ kiểm thử, người nhận mở được các nguồn cần thiết | Cho phép bàn giao theo phiên bản đó; chỉ Jira được cập nhật người thực hiện và trạng thái giao việc; đây là nhánh điều kiện, chưa xảy ra trong dữ liệu mẫu |
| R4 | Mô tả có URL Jira nhưng chưa xác minh được quan hệ Delivery | Ghi “Liên kết Delivery chưa xác minh”; kiểm tra trong idea và công việc đích, không báo đã nối hoặc đã có tiến độ tổng hợp |
| R5 | Người nhận mở được Jira nhưng không mở được PRD trên Confluence | Giữ việc chờ bàn giao; người giữ tài liệu xử lý quyền đúng đối tượng hoặc cung cấp bản được phép chia sẻ; không sao chép hồ sơ hạn chế vào thẻ rộng quyền hơn |
| R6 | PRD đổi phần quan trọng sau lần xác nhận gần nhất | Ghi bản mới và phần ảnh hưởng; yêu cầu xác nhận lại phần thay đổi trước khi tiếp tục phần việc bị ảnh hưởng, giữ lịch sử bản đã duyệt thay vì sửa nhãn cũ |

Các điều kiện chấp nhận sau giúp người rà soát kiểm tra cùng một kết quả:

- **AC1:** Cho trước câu PV02 và PV03, khi đọc insight và idea, thì nhận định phải giữ cả nhu cầu xem số vàng lẫn giới hạn không ép đóng hộp thoại; không có câu “cả năm người muốn hộp thoại”.
- **AC2:** Cho trước PRD-Q01 v0.2 chưa được xác nhận phép đo, khi rà JIRA-Q01 và Confluence, thì cả hai thể hiện phần còn chờ; LIN-MOCK-Q01 không có người thực hiện hay trạng thái thực thi độc lập.
- **AC3:** Cho trước người nhận thiếu quyền đọc PRD, khi thử truy ngược từ công việc, thì hồ sơ báo đúng bước bị chặn và cách xử lý quyền; không tuyên bố chuỗi truy xuất đã đạt.
- **AC4:** Cho trước không có sandbox, khi nộp bộ hồ sơ, thì mọi mã đều được ghi là mô phỏng và Delivery là quan hệ cần tạo/xác minh, không có tuyên bố đã lưu trên dịch vụ thật.

**Ba lựa chọn thiết kế cần giữ:**

1. **Giữ từng nguồn PV riêng:** Người duyệt kiểm tra được nhận định và ý kiến trái chiều. Gộp thành một câu tóm tắt AI sẽ che mất PV03 và vấn đề tiếp cận của PV05.
2. **Tách liên kết khỏi phê duyệt:** Idea và công việc có thể đã nối nhưng chưa được làm. Cổng xác nhận theo phiên bản giúp đội tránh thực thi một câu mơ hồ như “phản hồi nhanh hơn”.
3. **Chỉ một nguồn giao việc:** Jira giữ người thực hiện và trạng thái, Confluence giữ quyết định, Linear chỉ so sánh cách mô tả. Phân quyền theo loại thông tin tránh hai người cùng được giao một việc hoặc hai báo cáo tiến độ bất đồng.

**Kết quả rà soát mẫu:** Hồ sơ truy được từ câu PV đến IDEA-Q01, PRD-Q01 v0.2 và JIRA-Q01 dự kiến, nhưng R2 vẫn chặn bàn giao vì chưa có xác nhận phạm vi và phép đo. Nếu thiếu quyền thì áp dụng thêm R5. Không dùng các phép đo, điểm ưu tiên hay đợt ra mắt của nhánh khác để lấp chỗ thiếu này.

## Lỗi thường gặp và cách sửa

| Biểu hiện | Vấn đề thực chất | Cách xử lý |
|---|---|---|
| Idea có nhiều insight nhưng không có mã nguồn | Không truy xuất được nhận định | Bổ sung mã, câu gốc và người giữ nguồn trước khi dùng để quyết định |
| Mỗi bản sao câu phỏng vấn được tính là một khách hàng | Thổi phồng mức phổ biến của nhu cầu | Nhận diện nguồn gốc, tách số insight khỏi số người duy nhất |
| Chỉ có URL Jira trong mô tả | Chưa xác nhận quan hệ Delivery nên không có căn cứ báo đã theo dõi triển khai qua quan hệ này | Kiểm tra đúng mục trong Delivery và công việc đích; nếu chỉ có URL thì ghi liên kết tham khảo, chưa xác minh Delivery |
| Mất nút tạo hoặc liên kết | Có thể thiếu quyền hoặc cấu hình | Kiểm tra vai trò JPD, quyền Jira và thiết lập tích hợp phù hợp |
| Có việc Jira nhưng không có người duyệt phạm vi | Nhầm chuẩn bị công việc với cam kết triển khai | Giữ trạng thái chờ, nêu rõ điều kiện bắt đầu |
| Jira và bản Linear có hai người phụ trách | Hai nơi đang điều phối cùng một việc | Chọn một nguồn chuẩn; ghi rõ bản còn lại chỉ mô phỏng hoặc tham chiếu |
| Progress tăng sau khi bỏ bớt việc chưa hoàn tất | Thay đổi mẫu số đang bị hiểu là tiến bộ thực tế | Ghi lý do đổi phạm vi, kiểm tra lại công việc cần làm |
| Công việc xong nhưng chưa biết người dùng hiểu hơn không | Chưa kiểm chứng hiệu quả | Quay lại giả thuyết, phép đo và bằng chứng sau phát hành |
| Ai cũng có link nhưng người nhận không mở được | Có liên kết nhưng chưa có quyền truy cập đúng | Kiểm tra với vai trò người nhận; cấp đúng quyền hoặc dùng bản được phép chia sẻ |
| PRD cập nhật nhưng công việc vẫn dựa vào bản cũ | Đứt mạch quyết định và triển khai | Ghi phiên bản, phần thay đổi, người cần xác nhận và tác động đến công việc |

## Bài thực hành

Làm từng bài độc lập bằng Markdown; không cần tạo dữ liệu trên ứng dụng thật. Với mỗi bài chỉ dùng dữ kiện được nêu và hồ sơ PV của tình huống Q01, không nhập bảng sự kiện đo lường, điểm ưu tiên hay các đợt thử ra mắt.

### Bài 1. Sửa một insight trước khi liên kết

**Đầu vào:** PV02 nói “Tôi muốn xem số vàng đã cộng trước khi thoát màn.” Bản nháp insight ghi “Người dùng bị trừ vàng nên muốn hộp thoại bắt buộc”, không ghi bối cảnh. PV02 xảy ra ngay sau khi thắng trận; nguồn là câu đã ẩn danh trong dữ liệu học tập, chưa có URL nguồn.

**Yêu cầu đầu ra:** Viết lại một hồ sơ insight gồm mã, bối cảnh, câu gốc, nhận định, giới hạn và cách truy xuất. Nêu hai kết luận phải loại khỏi bản nháp và lý do. Không bịa URL hoặc bổ sung phát biểu cho người tham gia.

### Bài 2. Phân biệt tham khảo URL và Delivery

**Đầu vào:** Trong tình huống mô phỏng, IDEA-Q01 đã có URL tham khảo tới một công việc Jira hiện có cùng phạm vi. Người học là contributor chưa được cấp quyền tạo/liên kết Delivery; chưa có bằng chứng công việc xuất hiện trong Delivery. Có đề xuất tạo thêm một thẻ mới trên Jira để bỏ qua lỗi quyền.

**Yêu cầu đầu ra:** Lập kế hoạch xử lý bốn bước: trạng thái được phép báo cáo lúc này, cách tránh trùng công việc, vai trò/quyền cần kiểm tra và bằng chứng sau thao tác thành công. Viết một câu kết luận dùng được nếu sandbox vẫn không cấp quyền. Không yêu cầu cấp quyền quản trị rộng hơn nhu cầu.

### Bài 3. Xử lý bất đồng nguồn trạng thái và quyền xem

**Đầu vào:** Báo cáo mô phỏng ghi JIRA-Q01 còn chờ xác nhận phạm vi, chưa phân công. Một bản Linear mô phỏng lại ghi “đã hoàn tất” và gán một người làm khác. Confluence ghi PRD-Q01 v0.2 chưa được người phụ trách phân tích xác nhận; người nhận bàn giao không mở được PRD. Chưa có quyết định đổi nguồn chuẩn khỏi Jira.

**Yêu cầu đầu ra:** Viết bốn quyết định sửa hồ sơ, mỗi quyết định có nơi sửa và lý do. Chỉ rõ phần có thể kết luận từ dữ liệu này, phần phải kiểm tra lại ở nguồn và điều kiện tối thiểu trước bàn giao. Không coi nhãn hoàn tất trong bản Linear là bằng chứng phát hành.

### Bài 4. Thiết kế bộ hồ sơ truy xuất hai chiều

**Đầu vào:** Dùng riêng PV01–PV05 và các ràng buộc Q01/M01/100 vàng của sản phẩm mẫu. Hai xác nhận duyệt chưa có; không có sandbox. GD01 chỉ dành cho người rà soát, không được đưa vào đầu vào AI. Bản AI/PRD sai đã nêu ở sản phẩm mẫu là nội dung cần sửa, không phải yêu cầu được duyệt.

**Yêu cầu đầu ra:** Nộp một bảng liên kết gồm năm nguồn PV, một idea, một công việc Jira dự kiến, một bản Linear mô phỏng của cùng việc và một hồ sơ Confluence. Thêm ba tiêu chí Given–When–Then cho chất lượng hồ sơ: bảo toàn bằng chứng, chờ xác nhận đúng phiên bản và xử lý thiếu quyền. Ghi ba lý do chọn thiết kế; nêu một điều chưa biết và người cần xác nhận. Mọi liên kết phải là mã tham chiếu mô phỏng hoặc URL thật đã biết, không URL bịa.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đối chiếu 4 bài thực hành</summary>

**Bài 1.** Hồ sơ hợp lệ:

| Trường | Nội dung |
|---|---|
| Mã | PV02 |
| Bối cảnh | Vừa thắng trận |
| Câu gốc | “Tôi muốn xem số vàng đã cộng trước khi thoát màn.” |
| Nhận định của nhóm | Có nhu cầu kiểm tra số vàng đã cộng trước khi rời màn |
| Giới hạn | Chưa xác định cách hiển thị; không có lời nói bị trừ vàng |
| Truy xuất | Mã PV02 trong dữ liệu học tập đã ẩn danh; chưa có đường dẫn nguồn |

Loại “bị trừ vàng” vì không có trong câu gốc; loại “muốn hộp thoại bắt buộc” vì đây là một giải pháp tự gán, không phải nhu cầu được phát biểu. Insight phải tách nhận định khỏi nguyên văn để người đọc tự kiểm chứng được.

**Bài 2.** Bốn bước phù hợp:

1. Báo “Có URL tham khảo; Delivery chưa xác minh”, vì URL không chứng minh quan hệ triển khai đã được tạo.
2. Giữ công việc hiện có cùng phạm vi, kiểm tra đúng mã/đích và không tạo thêm chỉ để vượt trở ngại quyền.
3. Nhờ creator/admin JPD có quyền Jira phù hợp thực hiện hoặc kiểm tra quyền cần thiết với quản trị viên. Không coi contributor là đủ quyền cho thao tác này, cũng không xin toàn quyền quản trị chỉ để liên kết.
4. Sau thao tác được phép, kiểm tra công việc xuất hiện ở Delivery của đúng idea và liên kết idea đọc được từ Jira; trong mô phỏng ghi đây là bằng chứng cần thu, không giả nhận đã thu được.

Nếu chưa có quyền: “Bản mô phỏng đã xác định công việc đích; liên kết Delivery còn chờ người có quyền thực hiện và kiểm chứng.” Câu này phản ánh đúng phần đã chuẩn bị và phần chưa làm. Quyền cho thao tác Delivery được nêu trong [hướng dẫn Atlassian](https://support.atlassian.com/jira-product-discovery/docs/link-an-idea-to-a-jira-issue/).

**Bài 3.** Bốn quyết định:

| Nơi xử lý | Quyết định và lý do |
|---|---|
| Jira và báo cáo tham chiếu | Giữ Jira là nguồn trạng thái; kiểm tra công việc gốc trước khi xuất báo cáo. Dữ liệu hiện có chỉ cho biết còn chờ và chưa phân công, không đủ chứng minh đã phát hành |
| Linear mô phỏng | Bỏ người làm và nhãn hoàn tất độc lập; ghi “mô phỏng, không dùng giao việc”, dẫn mã Jira để tránh hai nơi điều phối |
| Confluence và tham chiếu PRD trong Jira | Giữ v0.2 ở trạng thái chưa đủ xác nhận; nêu người phụ trách phân tích cần xác nhận phép đo, đồng thời kiểm tra riêng xác nhận phạm vi của Product Manager, không suy ra từ im lặng |
| Quyền xem tài liệu | Người giữ PRD kiểm tra quyền cho người nhận; chưa bàn giao khi không đọc được. Nếu cần tóm lược thì chỉ dùng bản được phép, không mở rộng chia sẻ cả hồ sơ |

Chỉ được bàn giao khi có cả hai xác nhận đúng phiên bản, hành vi/ngoại lệ và phép đo đủ rõ, người nhận đọc được nguồn cần thiết. Cách sửa này xử lý cả mâu thuẫn nguồn trạng thái lẫn điều kiện còn thiếu, thay vì chỉ đổi nhãn báo cáo cho đồng nhất.

**Bài 4.** Một bộ hồ sơ đáp ứng yêu cầu có thể trình bày gọn như sau. Tất cả mã là mô phỏng, không phải khóa đã tạo trên dịch vụ:

| Đối tượng | Nội dung và quan hệ cần có |
|---|---|
| PV01 | Giữ câu gốc và bối cảnh mất kết nối; nhận định về cách hiểu trạng thái nút, không suy ra cộng hai lần; tham chiếu IDEA-Q01 |
| PV02 | Giữ câu gốc và bối cảnh vừa thắng trận; nhận định nhu cầu nhìn số vàng, chưa áp đặt hộp thoại; tham chiếu IDEA-Q01 |
| PV03 | Giữ câu gốc và bối cảnh chơi liên tiếp; giới hạn giải pháp buộc đóng hộp thoại, đặt cạnh PV02; tham chiếu IDEA-Q01 |
| PV04 | Giữ câu gốc và bối cảnh mở lại sau mất mạng; nhận định nhu cầu xem lại, chưa chốt bố trí lịch sử; tham chiếu IDEA-Q01 |
| PV05 | Giữ câu gốc và bối cảnh dùng trình đọc màn hình; giữ yêu cầu kiểm tra thông báo trạng thái trên ứng dụng, không gạt bỏ vì ít người nêu; tham chiếu IDEA-Q01 |
| IDEA-Q01 | Vấn đề hiểu trạng thái sau gián đoạn; năm insight có mã và câu gốc từ đầu vào; giả thuyết xác nhận trong ngữ cảnh và xem lại; dẫn PRD-Q01 v0.2 và Delivery dự kiến tới JIRA-Q01 |
| JIRA-Q01 | Một việc dự kiến theo idea và v0.2; giữ quy tắc Q01 một lần/100 vàng trong M01; chờ Product Manager duyệt phạm vi và người phụ trách phân tích xác nhận phép đo, chưa phân công |
| LIN-MOCK-Q01 | Cùng mục tiêu/phạm vi/tham chiếu của JIRA-Q01; mô phỏng, không dùng giao việc, không có trạng thái thực thi riêng hay giả định đồng bộ |
| Hồ sơ Confluence mô phỏng | Ghi v0.2 chờ duyệt; vai trò của hai người xác nhận; lý do loại các suy diễn AI; dẫn mã idea, Jira và nguồn đã ẩn danh; không đưa GD01 vào đầu vào AI |

Trong bài nộp, điền nguyên văn từng câu PV từ đầu vào vào hồ sơ tương ứng, không thay câu gốc bằng dòng nhận định trong bảng đáp án. Bảng trên nêu nội dung kiểm tra để tránh lặp lại nguyên bộ trích đoạn.

Ba tiêu chí hồ sơ có thể là: (1) **Given** PV02 và PV03, **When** đọc từ idea về insight, **Then** tìm được cả hai câu gốc và không có kết luận cả năm người muốn hộp thoại; (2) **Given** v0.2 chưa đủ xác nhận, **When** rà công việc và hồ sơ quyết định, **Then** thấy phần còn chờ và không có tuyên bố đã sẵn sàng phát triển; (3) **Given** người nhận thiếu quyền PRD, **When** thử truy ngược từ Jira, **Then** có bước xử lý quyền và giữ chờ bàn giao, không sao chép nguồn hạn chế.

Ba lý do: tách nguồn để kiểm tra được nhận định, gắn phiên bản để tránh duyệt nhầm và giữ một nguồn giao việc để không tạo hai mệnh lệnh mâu thuẫn. Một điều chưa biết là định nghĩa phép đo đủ rõ cho mục tiêu “phản hồi nhanh hơn”; người phụ trách phân tích phải xác nhận định nghĩa, không tự mượn ngưỡng từ nhánh đo lường. Kết quả là hồ sơ rà soát đầy đủ với chỗ chờ minh bạch, chưa phải PRD đã được duyệt.

</details>

## Câu hỏi tự kiểm tra

1. Một insight khác câu trích phỏng vấn và idea ở điểm nào?
2. Vì sao không thể dùng năm insight để kết luận có năm khách hàng duy nhất cùng ủng hộ một giải pháp?
3. Dán URL công việc Jira vào mô tả idea đã đủ chứng minh theo dõi Delivery chưa?
4. Điều gì cần kiểm tra trước khi diễn giải Delivery progress tăng là đội đã tiến bộ?
5. Nếu công việc đã liên kết mà PRD chưa được duyệt, có thể xem đó là cam kết triển khai không? Vì sao?
6. Vì sao lịch sử sửa trang Confluence và một bản Linear ghi hoàn tất không thay được xác nhận phạm vi, phép đo và trạng thái Jira?

### Đáp án gợi ý câu hỏi tự kiểm tra

<details>
<summary>Mở đối chiếu 6 câu tự kiểm tra</summary>

1. **Câu trích là dữ kiện gốc; insight gồm diễn giải dựa trên dữ kiện; idea nêu vấn đề hoặc cơ hội cùng giả thuyết cần xem xét.** Tách ba lớp giúp tránh coi một lời khách hàng là quyết định giải pháp hoặc coi suy luận của nhóm là nguyên văn.
2. **Một nguồn có thể được trích thành nhiều insight; các ý kiến cũng có thể khác nhau.** Cần kiểm tra nguồn gốc và quy tắc đếm người duy nhất; với Q01, PV02 chưa chỉ định hộp thoại còn PV03 phản đối việc buộc đóng thêm hộp thoại.
3. **Chưa đủ.** Cần kiểm tra quan hệ trong Delivery và công việc đích; URL chỉ giúp điều hướng. Không có quyền hay sandbox thì ghi quan hệ cần tạo/xác minh, không báo đã nối.
4. **Kiểm tra danh sách liên kết, thay đổi phạm vi/mẫu số, cách tính theo công việc hay điểm và cách xét việc con.** Bỏ việc chưa xong có thể làm progress tăng mà không có đầu ra mới; dù tăng thật vẫn chưa chứng minh tác động đến người dùng.
5. **Không.** Liên kết cho biết quan hệ, không xác nhận người có thẩm quyền đã duyệt. Công việc có thể chỉ là dự thảo hoặc việc khảo sát kỹ thuật; phải ghi rõ mục đích và điều kiện bắt đầu.
6. **Lịch sử trang cho biết đã sửa gì, không tự chứng minh ai đã xác nhận đúng phiên bản; Linear trong bài chỉ mô phỏng.** Phải có xác nhận phạm vi của Product Manager, phép đo của người phụ trách phân tích và đọc trạng thái giao việc từ Jira. Đây là thỏa thuận vận hành của bài, không phải cơ chế phê duyệt hay đồng bộ mặc định giữa công cụ.

</details>

## Checklist nghiệm thu

- [ ] Mỗi insight có mã, bối cảnh, câu gốc, nhận định riêng và giới hạn; người được phép tìm lại được nguồn.
- [ ] Hồ sơ giữ cả PV02 và PV03; không suy ra tất cả cùng muốn hộp thoại hoặc có người bị trừ vàng.
- [ ] Nhu cầu tiếp cận từ PV05 vẫn hiện diện trong idea và phần cần kiểm tra, không bị gạt vì số ý kiến ít.
- [ ] Không có liên kết suy diễn giữa PV01 với P01; đầu vào AI chỉ có câu đã ẩn danh và mã PV, không có GD01 hay dữ liệu nhận dạng.
- [ ] Idea nêu vấn đề, giả thuyết và điều chưa biết; không trình bày giải pháp chưa kiểm chứng như mệnh lệnh đã duyệt.
- [ ] Đã kiểm tra công việc tương đương trước khi tạo mới; Delivery thật có bằng chứng từ hai phía hoặc được ghi rõ chưa xác minh trong mô phỏng.
- [ ] Chỉ Jira quản lý người thực hiện và trạng thái; bản Linear ghi rõ mô phỏng, không điều phối việc và không giả định đồng bộ.
- [ ] Công việc dẫn đúng phiên bản PRD; Confluence ghi ai duyệt phạm vi, ai xác nhận phép đo, lý do sửa và các phần còn chờ.
- [ ] Không bàn giao trước hai xác nhận đúng phiên bản và tiêu chí hành vi/ngoại lệ đủ kiểm thử; không tự điền ngưỡng đo còn thiếu.
- [ ] Người nhận mở được nguồn cần thiết bằng quyền phù hợp; nếu thiếu quyền có bước xử lý, không sao chép hồ sơ nhạy cảm sang nơi rộng quyền.
- [ ] Khi đọc progress, đã ghi phạm vi liên kết và cấu hình tính; không dùng tiến độ làm bằng chứng giá trị hay tỷ lệ người chơi hiểu đúng.
- [ ] Mọi mã/quan hệ mô phỏng được ghi rõ; không có URL bịa hoặc tuyên bố đã tạo dữ liệu trên dịch vụ thật khi chỉ làm bài trên giấy.

## Giữ chuỗi liên kết hữu ích trong công việc hằng ngày

Khi có phản hồi mới, bổ sung nguồn và xem nó có thay đổi vấn đề hay chỉ bổ sung mức độ tin cậy. Khi quyết định ưu tiên thay đổi, ghi lý do trong idea và hồ sơ quyết định. Khi phạm vi triển khai đổi, cập nhật bản PRD được dùng và kiểm tra lại công việc liên kết. Khi phát hành, ghi kết quả nghiệm thu rồi thu bằng chứng về hiệu quả, không đóng vòng học chỉ vì trạng thái Jira đã hoàn tất.

Một hồ sơ tốt cho phép hai hướng đọc:

- **Từ phản hồi đến triển khai:** người tham gia nói gì → nhóm hiểu ra sao → quyết định gì → công việc nào đang xử lý.
- **Từ công việc về căn cứ:** đội đang làm gì → phạm vi được ai duyệt → dựa trên nguồn nào → còn bất định gì.

Với Q01, kết quả đúng là giữ nguyên tiếng nói khác nhau của PV02 và PV03, không bỏ nhu cầu tiếp cận của PV05, không nối người phỏng vấn với P01, dùng Jira làm nơi duy nhất quản lý giao việc và thể hiện trung thực phần PRD còn chờ duyệt. Công cụ chỉ giúp giữ mạch này khi con người không xóa mất giới hạn của bằng chứng.

## Tài liệu tham khảo

Các nguồn Atlassian chính thức dưới đây dùng cho chức năng công cụ. Bảng R1–R6, mã hồ sơ và cổng xác nhận là quy ước học tập của nhóm, không phải tính năng sẵn có được tài liệu khẳng định.

1. [Atlassian — What are insights?](https://support.atlassian.com/jira-product-discovery/docs/what-are-insights/): Tra vai trò của insight và các loại nguồn làm căn cứ ưu tiên.
2. [Atlassian — Create ideas](https://support.atlassian.com/jira-product-discovery/docs/create-ideas-from-the-create-blue-button/): Tra điều kiện tạo idea và việc bật quyền tạo idea cho contributor; không suy ra quyền Delivery từ quyền tạo idea.
3. [Atlassian — Create insights in your idea](https://support.atlassian.com/jira-product-discovery/docs/create-insights-in-your-idea/): Tra cách thêm insight, mô tả, liên kết nguồn và nhãn.
4. [Atlassian — Link an idea to a Jira work item](https://support.atlassian.com/jira-product-discovery/docs/link-an-idea-to-a-jira-issue/): Tra thao tác tạo/liên kết Delivery, vai trò cần có và việc xem liên kết từ hai phía.
5. [Atlassian — Configure the delivery progress field](https://support.atlassian.com/jira-product-discovery/docs/configure-the-delivery-progress-field/): Tra cấu hình tính tiến độ, cách xét việc con và phạm vi áp dụng cho space.
6. [Atlassian — Use Confluence with Jira Product Discovery](https://support.atlassian.com/jira-product-discovery/docs/use-confluence-with-jira-product-discovery/): Tra cách liên kết đặc tả Confluence qua mô tả idea hoặc trường Hyperlink; không coi liên kết là phê duyệt.
