# Chọn nơi lưu bản chính cho từng loại thông tin để tránh hai backlog lệch trạng thái

> **Trọng tâm bài học:** Chọn nơi có thẩm quyền cho từng loại bản ghi và từng ý nghĩa trạng thái để người đọc truy từ bằng chứng tới quyết định, công việc và kết quả. **Nguyên tắc cốt lõi:** Một trường thông tin chỉ được điều hành tại một bản chính; các nơi khác dùng mã, liên kết hoặc hiển thị dẫn xuất có quy tắc, không duy trì backlog nhập tay cạnh tranh.

## Mục tiêu học tập

- Phân biệt bản chính, góc nhìn cùng nguồn, bản sao độc lập và ảnh chụp lịch sử qua quyền sửa và danh tính bản ghi.
- Lập bản đồ ít nhất sáu loại thông tin với nguồn có thẩm quyền, người duy trì, quyền sửa và cách tham chiếu.
- Thiết kế thẻ điều hướng và quy tắc dẫn xuất trạng thái mà không tạo backlog giao việc thứ hai.
- Xử lý chênh lệch giữa Jira, Notion, bản mô phỏng Linear và phiên bản PRD bằng bằng chứng thay vì thời điểm sửa mới nhất.
- Kiểm chứng hồ sơ bàn giao Q01 về phiên bản được duyệt, phép đo, khả năng tiếp cận và giới hạn dữ liệu đưa vào AI.

Một việc có thể được nhắc đến trong nhiều công cụ, nhưng không nên được điều hành bởi nhiều backlog. Nếu kỹ sư chuyển việc sang “đang kiểm thử” trong Jira còn Product Manager sửa một hàng Notion thành “đã xong”, đội không chỉ có dữ liệu cũ. Đội đã có hai câu trả lời cạnh tranh cho cùng câu hỏi: **việc triển khai này đang ở đâu?**

Trong quản lý sản phẩm, việc chọn bản chính giúp nối liền vấn đề người dùng, giả thuyết, quyết định ưu tiên, phạm vi triển khai và kết quả sau ra mắt. Mục tiêu không phải gom mọi thứ vào một ứng dụng. Mục tiêu là biết **loại thông tin nào được sửa ở đâu, ai chịu trách nhiệm và nơi nào chỉ được tham chiếu**.

## 1. Bốn khái niệm cần tách biệt

### 1.1. Bản ghi và nơi lưu bản chính

**Bản ghi** là một đơn vị thông tin có danh tính ổn định: một câu phỏng vấn, một ý tưởng, một PRD, một việc triển khai hoặc một định nghĩa chỉ số. Tên gần giống nhau chưa đủ để kết luận đó là cùng một bản ghi.

**Nơi lưu bản chính** là nơi đội quy định có thẩm quyền đối với loại thông tin hoặc trường thông tin đó. Một bản chính tối thiểu cần có:

- Mã ổn định và đường dẫn để tìm lại.
- Người hoặc vai trò chịu trách nhiệm duy trì.
- Quyền sửa rõ ràng.
- Cách biết phiên bản hiện hành và lịch sử thay đổi.
- Quy tắc giải quyết khi nơi khác hiển thị thông tin khác.

“Bản chính” là một thỏa thuận vận hành, không phải bằng chứng rằng nội dung luôn đúng. Một nhận định sai được lưu rất ngăn nắp vẫn là nhận định sai. Phải kiểm tra nhận định bằng nguồn gốc của nó.

### 1.2. Nguồn bằng chứng không đồng nghĩa với bản tóm tắt

Câu gốc của người tham gia, diễn giải của nhà nghiên cứu và kết luận được duyệt là ba loại nội dung khác nhau. Không sửa câu gốc để làm nó khớp với kết luận mới. Lưu nhận định ở trường riêng và liên kết về bằng chứng.

Tương tự, dữ liệu sự kiện là đầu vào của phép đo; biểu đồ là kết quả áp dụng một định nghĩa và cấu hình. Biểu đồ đẹp không tự trở thành nguồn chuẩn cho định nghĩa chỉ số.

### 1.3. Góc nhìn, bản sao và ảnh chụp tại một thời điểm

| Hình thức | Đặc điểm | Cách sử dụng an toàn |
|---|---|---|
| Góc nhìn của cùng một tập bản ghi | Lọc, sắp xếp hoặc trình bày lại cùng dữ liệu | Giữ nguyên mã; hiểu rõ liệu sửa ở góc nhìn có sửa dữ liệu gốc hay không |
| Liên kết tới bản chính | Chỉ trỏ tới nơi có thẩm quyền | Ưu tiên cho phạm vi, trạng thái và thông tin thay đổi thường xuyên |
| Bản sao độc lập | Nội dung có thể được sửa tách khỏi nguồn | Không dùng làm backlog vận hành thứ hai; ghi mục đích và chủ sở hữu nếu buộc phải giữ |
| Ảnh chụp/bản xuất tại một thời điểm | Phản ánh một phiên bản quá khứ | Ghi nguồn, phiên bản, thời điểm chụp và nhãn “không phải trạng thái hiện tại” |

Ví dụ về khác biệt này: Notion có cơ chế linked data source. Tài liệu chính thức nêu rằng thay đổi nội dung của nguồn liên kết phản ánh vào nguồn gốc, còn quyền truy cập vẫn phụ thuộc nguồn gốc. Vì vậy, “xuất hiện ở hai trang” không nhất thiết là hai bản sao độc lập; cần kiểm tra cơ chế thực tế trước khi đặt quy tắc sửa. [Tài liệu Notion về nguồn dữ liệu và cơ sở dữ liệu liên kết](https://www.notion.com/help/data-sources-and-linked-databases).

### 1.4. Một nơi có thẩm quyền cho mỗi ý nghĩa trạng thái

Không dùng một từ “status” để trộn nhiều câu hỏi:

| Câu hỏi | Ý nghĩa trạng thái | Nơi có thẩm quyền trong phương án của bài |
|---|---|---|
| Ý tưởng có đủ cơ sở để đầu tư tiếp không? | Trạng thái khám phá | Bản ghi ý tưởng trong Jira Product Discovery |
| Phạm vi nào đã được duyệt? | Trạng thái phê duyệt PRD | Hồ sơ duyệt trên Confluence |
| Đội phát triển đang làm đến bước nào? | Trạng thái giao việc | Việc triển khai trong Jira |
| Người dùng nào đã nhận bản phát hành? | Trạng thái phát hành/triển khai | Hồ sơ phát hành được chỉ định riêng |
| Giả thuyết đã được kiểm chứng chưa? | Kết luận đánh giá kết quả | Hồ sơ đánh giá có liên kết dữ liệu và định nghĩa chỉ số |

Các trạng thái này có thể khác nhau mà không mâu thuẫn. Một ý tưởng “được chọn” không có nghĩa việc đã hoàn thành; việc “hoàn thành” cũng không chứng minh sản phẩm cải thiện kết quả người dùng. **Riêng trạng thái giao việc chỉ có một nơi có thẩm quyền: Jira.** Những chỗ khác chỉ dẫn lại hoặc hiển thị từ nguồn này.

## 2. Chọn bản chính theo công việc, không theo sở thích công cụ

Trước khi tạo một bảng mới, hỏi theo thứ tự:

1. **Đội đã có bản chính được sử dụng thật chưa?** Nếu đã có, ưu tiên cải thiện quyền truy cập hoặc cách tìm, thay vì dựng thêm một bản cạnh tranh.
2. **Ai tạo và sửa loại thông tin này thường xuyên nhất?** Đặt bản chính gần quy trình của người chịu trách nhiệm, nhưng phải cho người cần đọc tiếp cận được.
3. **Có cần phiên bản, người duyệt hoặc dấu vết thay đổi không?** Một ghi chú cá nhân không thay thế hồ sơ phạm vi đã cam kết.
4. **Người đọc có thể truy từ quyết định về bằng chứng không?** Kiểm tra liên kết và quyền đọc, không chỉ nhìn thấy tên công cụ.
5. **Nếu tích hợp dừng, có biết đâu là nguồn đúng không?** Nếu câu trả lời là “tùy bên nào cập nhật sau”, quy tắc chưa đủ rõ.
6. **Duy trì nơi này tốn thêm bao nhiêu thao tác?** Mỗi trường phải nhập lại ở hai nơi là một cơ hội phát sinh lệch.
7. **Dữ liệu có được phép xuất hiện ở đây không?** Công cụ tiện hơn không phải lý do để mở rộng người xem hoặc đưa dữ liệu hạn chế vào AI.

Một công cụ có thể giữ nhiều loại bản ghi, miễn là từng loại có địa chỉ và trách nhiệm rõ ràng. Ngược lại, một trang tổng hợp không nên sở hữu lại toàn bộ nội dung của các công cụ mà nó dẫn tới.

## 3. Bản đồ bản chính cho tình huống Q01

### 3.1. Dữ kiện dùng trong bài

Tình huống thực hành có mã `nghien-cuu-va-do-luong-q01`, thuộc sản phẩm giả lập **Hành Trình Sao**. Trong mùa **M01**, mỗi tài khoản đủ điều kiện chỉ nhận **Q01 một lần**, trị giá **100 vàng**. Đội đang thử cách hiển thị trạng thái sau khi mất phản hồi.

| Mã | Bằng chứng phỏng vấn được dùng trong bài |
|---|---|
| PV01 | Kết nối bị ngắt: “Tôi thấy nút vẫn sáng nên tưởng mình chưa nhận được.” |
| PV02 | Vừa thắng trận: “Tôi muốn xem số vàng đã cộng trước khi thoát màn.” |
| PV03 | Chơi các trận liên tiếp: “Tôi muốn vào trận kế tiếp ngay, đừng bắt tôi đóng thêm một hộp thoại.” |
| PV04 | Mở lại ứng dụng sau khi mất mạng: “Tôi cần chỗ xem lại lần nhận gần nhất.” |
| PV05 | Dùng trình đọc màn hình: “Tôi nghe thấy chữ đang chờ, sau đó chẳng nghe gì nữa.” |

Người rà soát còn giữ riêng **GD01**: dữ liệu thử của **P01** có hai yêu cầu cho cùng Q01 trỏ tới **một bút toán cộng 100 vàng**. Không có khóa nối người trả lời phỏng vấn với P01. Không được biến GD01 thành bằng chứng “PV01 được cộng hai lần”.

Chỉ các câu đã ẩn danh và mã PV được phép dùng để thử AI. Loại bỏ tên, địa chỉ liên hệ, bản ghi âm và mã tài khoản khi soạn đầu vào; không gửi GD01 hoặc dữ liệu tài khoản sang AI. Quy tắc chia sẻ này áp dụng cả khi dán nội dung vào công cụ tổng hợp hoặc công cụ có tính năng AI.

### 3.2. Phương án phân nơi lưu

Bảng dưới là **đề xuất tổ chức cho bài thực hành**, không phải thông báo rằng đã tạo dữ liệu hay được cấp quyền trong các ứng dụng. Vai trò được nêu để đội phân công thành người cụ thể khi áp dụng.

| Loại bản ghi | Bản chính đề xuất | Người duy trì | Nơi khác được giữ gì? |
|---|---|---|---|
| Bằng chứng phỏng vấn đã ẩn danh | Một bảng nghiên cứu trên Notion, mỗi mã PV một bản ghi | Người phụ trách nghiên cứu | Mã PV, trích dẫn đúng phạm vi được phép, liên kết về bản ghi |
| Bằng chứng GD01 hạn chế truy cập | Hồ sơ kiểm tra riêng do người rà soát giữ | Người rà soát | Tham chiếu có kiểm soát theo quyền được cấp, không sao chép nội dung sang bảng chia sẻ rộng |
| Nhóm nhu cầu | Một bảng tổng hợp nhóm nhu cầu trên Miro | Người phụ trách tổng hợp nghiên cứu | Liên kết về nhóm; các thẻ dẫn mã PV, không thay câu gốc trong Notion |
| Ý tưởng và giả thuyết ưu tiên | Một ý tưởng trong Jira Product Discovery | Product Manager | Mã ý tưởng, liên kết, tóm tắt có nguồn |
| PRD, phạm vi được duyệt và lý do thay đổi | Một trang PRD trên Confluence, có nhật ký quyết định | Product Manager | Liên kết đến đúng phần/phiên bản, không chép thành một PRD mới trong mô tả việc |
| Thiết kế thử nghiệm | Tệp/luồng được chỉ định trên Figma | Người phụ trách thiết kế | Liên kết đến luồng và mốc thiết kế dùng để bàn giao |
| Công việc, người thực hiện và trạng thái giao việc | Một backlog triển khai trong Jira | Người điều phối giao việc của đội | Liên kết tới việc; trường trạng thái dẫn xuất nếu có cấu hình và kiểm tra được |
| Định nghĩa phép đo Q01 | Một mục có phiên bản trong PRD trên Confluence | Người phụ trách phân tích xác nhận, PM duyệt phạm vi | Mã định nghĩa, phiên bản và liên kết trong báo cáo |
| Kết quả kiểm tra phép đo | Một hồ sơ đối chiếu do người phụ trách phân tích quản lý | Người phụ trách phân tích | Liên kết tới kết quả; ghi nguồn dữ liệu, thời điểm chốt và phiên bản định nghĩa |
| Việc thử cách mô tả trong Linear | Bản mô phỏng độc lập, không phải backlog vận hành | Người học/người điều phối bài tập | Nhãn mô phỏng và tham chiếu việc Jira; không cấp thẩm quyền điều hành |

Điểm quan trọng là **không có hàng “backlog triển khai trong Notion” bên cạnh “backlog triển khai trong Jira”**. Notion là bản chính của bằng chứng trong phương án này, không phải bản chính của tiến độ kỹ thuật.

Miro giữ cách nhóm nhu cầu, không thay thế lời người tham gia. Cần đặt PV03 cạnh PV02 để thấy nhu cầu xem kết quả không đồng nghĩa với yêu cầu hộp thoại bắt buộc. Đánh dấu PV05 để kiểm tra khả năng tiếp cận, không gạt đi vì chỉ có một ý kiến nhắc tới.

### 3.3. Chuỗi liên kết tối thiểu

```mermaid
flowchart TD
    E["PV01–PV05: bằng chứng gốc đã ẩn danh"] --> N["Miro: nhóm nhu cầu dẫn mã PV"]
    N --> I["Jira Product Discovery: ý tưởng và giả thuyết"]
    I --> P["Confluence: PRD, phiên bản và hồ sơ duyệt"]
    P --> J["Jira: công việc và trạng thái giao việc"]
    J --> T["Bằng chứng kiểm thử trên ứng dụng"]
    T --> R["Hồ sơ đánh giá theo định nghĩa chỉ số"]
    F["Figma: luồng và mốc thiết kế áp dụng"] --> P
    F --> J
    G["GD01: hồ sơ kiểm tra hạn chế truy cập"] -->|"kiểm tra riêng theo quyền"| R
    L["Linear: mô phỏng độc lập"] -.->|"chỉ tham chiếu mã; không ghi ngược"| J
```

Mũi tên thể hiện quan hệ truy vết, **không khẳng định có tích hợp tự động hay quyền sao chép dữ liệu**. Riêng hồ sơ GD01 chỉ được người có quyền kiểm tra; sơ đồ không cấp quyền mở rộng cho người đọc báo cáo.

Không cần người đọc mở mọi công cụ để tìm một việc. Từ việc Jira, họ phải tìm được phạm vi đã duyệt và thiết kế áp dụng. Từ quyết định PRD, họ phải tìm được ý tưởng và bằng chứng cho quyết định đó. Trang chỉ mục nên giữ các liên kết này, không chép lại toàn bộ dữ liệu.

Jira Product Discovery hỗ trợ tạo hoặc liên kết work item Jira từ ý tưởng qua khu vực Delivery. Cách này cho phép tách hồ sơ khám phá khỏi công việc triển khai mà vẫn có liên kết truy vết. Cần kiểm tra quyền và cấu hình của môi trường đang dùng trước khi thực hiện. [Hướng dẫn chính thức của Atlassian](https://support.atlassian.com/jira-product-discovery/docs/link-an-idea-to-a-jira-issue/).

## 4. Thiết kế hợp đồng thông tin giữa các công cụ

### 4.1. Mỗi bản ghi có một danh tính

Không dùng tiêu đề “Sửa nhận thưởng” làm khóa nối. Tiêu đề có thể thay đổi, còn mã bản ghi phải ổn định.

Quy ước minh họa trong bài, **không phải mã việc thật**:

```text
research:PV03              Bằng chứng phỏng vấn
idea:Q01-STATUS            Ý tưởng cải thiện phản hồi nhận Q01
prd:Q01-STATUS             PRD duy nhất, gồm các phiên bản và hồ sơ duyệt
work:JIRA-Q01-01           Việc triển khai có thẩm quyền
simulation:LINEAR-Q01-01   Bản mô phỏng, không được điều hành delivery
```

Ở môi trường thật, dùng mã và URL chính xác do công cụ cung cấp. Nếu hai bản ghi khác mã nhưng mô tả cùng công việc, đó là nghi vấn trùng lặp cần xử lý, không phải lý do tự động ghép chúng.

### 4.2. Quy định quyền theo trường

“Mỗi loại thông tin có một bản chính” vẫn chưa đủ nếu một dòng chứa các trường thuộc nhiều nơi. Hãy ghi rõ:

| Thông tin | Sửa ở đâu? | Cách hiển thị bên ngoài |
|---|---|---|
| Câu gốc PV02 | Bản ghi nghiên cứu | Trích dẫn kèm PV02; không chỉnh lời cho vừa bố cục |
| Lý do chọn giải pháp | Nhật ký quyết định trong PRD | Tóm tắt ngắn và dẫn đúng quyết định |
| Phạm vi và điều kiện chấp nhận | PRD đã duyệt | Việc Jira dẫn đến mục tương ứng; thay đổi phải đi qua quy trình duyệt |
| Người thực hiện, trạng thái công việc | Jira | Liên kết hoặc dữ liệu chỉ đọc từ Jira |
| Thiết kế được dùng để kiểm thử | Figma tại mốc đã chỉ định | Liên kết đúng luồng/mốc; không ngầm hiểu mọi chỉnh sửa sau đó đã được duyệt |
| Định nghĩa chỉ số | Mục định nghĩa trong PRD | Cấu hình công cụ phân tích phải nêu phiên bản định nghĩa được áp dụng |

Nếu cần tách điều kiện chấp nhận thành các việc nhỏ, PRD vẫn giữ chuẩn phạm vi. Checklist ở Jira dùng để đánh dấu thực thi và dẫn mã điều kiện tương ứng, không trở thành một bộ yêu cầu cạnh tranh.

### 4.3. Mẫu thẻ tham chiếu, không phải thẻ công việc thứ hai

```text
Tên: Cải thiện phản hồi nhận Q01
Bản chính giao việc: [URL việc Jira thật]
Bản chính phạm vi: [URL PRD thật, mục và phiên bản được duyệt]
Thiết kế áp dụng: [URL luồng Figma và mốc bàn giao]
Trạng thái giao việc: xem Jira, không chỉnh tại đây
Mục đích thẻ: điều hướng trong buổi rà soát sản phẩm
Chủ sở hữu liên kết: [người được phân công]
```

Nếu không có tích hợp đáng tin cậy, **bỏ trường trạng thái khỏi thẻ tham chiếu** thường an toàn hơn việc nhập tay rồi quên sửa. Nếu phải trình bày trạng thái trong báo cáo tại một thời điểm, ghi rõ nguồn Jira, ngày giờ chụp kèm múi giờ và giới hạn “không phải trạng thái hiện tại”.

### 4.4. Hiển thị dẫn xuất phải có quy tắc

Jira Product Discovery có trường Delivery progress dựa trên các việc Jira được liên kết; kết quả phụ thuộc kiểu ước lượng và cách cấu hình tính toán. Do đó, phần trăm hiển thị không tự chứng minh rằng toàn bộ phạm vi đã được nghiệm thu. [Tài liệu cấu hình Delivery progress](https://support.atlassian.com/jira-product-discovery/docs/configure-the-delivery-progress-field/).

Với mọi phần hiển thị dẫn xuất, cần xác định:

- Nguồn của trường là bản ghi nào.
- Trường nào được đọc, trường nào tuyệt đối không được ghi ngược.
- Cách ánh xạ trạng thái và cách xử lý trạng thái chưa ánh xạ.
- Dấu hiệu dữ liệu lỗi/cũ và người chịu trách nhiệm kiểm tra.
- Khi lỗi, người đọc quay về liên kết bản chính nào.

Không tự mặc định rằng một ứng dụng đồng bộ được hai chiều, đồng bộ tức thì hoặc giữ nguyên mọi trường. Những khả năng đó phải được kiểm tra trong tài liệu chính thức và cấu hình thực tế. Bài này không yêu cầu xây tích hợp; một tập liên kết được quản lý tốt đã đủ để thực hành nguyên tắc bản chính.

## 5. Vận hành từ nghiên cứu đến bàn giao

### 5.1. Ghi nhận và diễn giải

Với PV02, lưu câu gốc về việc muốn xem số vàng trước khi thoát màn. Ở trường nhận định riêng có thể ghi: “Cần phản hồi kết quả nhận thưởng có thể kiểm tra được”. Đây là diễn giải cần kiểm chứng, không phải lời trích nguyên văn.

Với PV03, ghi nhu cầu tiếp tục chơi mà không phải đóng thêm hộp thoại. Hai bằng chứng có thể cùng dẫn tới ý tưởng phản hồi ngay trong màn chơi; chúng không cho phép kết luận “tất cả muốn hộp thoại bắt buộc”. Bản tóm tắt AI phải dẫn mã cho từng ý và chỉ là bản nháp cho tới khi được người rà soát kiểm tra.

### 5.2. Chốt phạm vi và phiên bản

PRD cần có ít nhất:

- Vấn đề, giả thuyết và bằng chứng liên quan.
- Phạm vi đang đề nghị và phần chưa làm.
- Điều kiện chấp nhận cho nhấn lại, thoát ứng dụng và thông báo bằng trình đọc màn hình.
- Liên kết thiết kế và kế hoạch kiểm thử trên ứng dụng thực tế.
- Định nghĩa chỉ số, dữ liệu cần thu và các điều kiện chưa thể kết luận.
- Người duyệt, phiên bản được duyệt và lý do thay đổi.

Confluence Cloud phân biệt pages với live docs; pages phù hợp với nội dung cần xuất bản và theo dõi phiên bản. Trong phương án này, chọn **page** cho PRD cần đối chiếu phiên bản. Lịch sử phiên bản không tự thay thế việc ghi ai đã duyệt phạm vi nào. [Tài liệu Confluence Cloud về tạo, cập nhật và quản lý nội dung](https://support.atlassian.com/confluence-cloud/docs/create-edit-and-publish-a-page/).

Ví dụ nhật ký ở trạng thái đề xuất:

| Mục | Giá trị minh họa |
|---|---|
| Phiên bản đề nghị | v0.2, chưa coi là đã được duyệt |
| Nội dung thay đổi | Bổ sung phản hồi có thể nhận biết bằng trình đọc màn hình |
| Lý do | PV05 cho thấy người dùng không nhận được thông tin sau trạng thái chờ |
| Ảnh hưởng | Cần điều kiện chấp nhận và kiểm thử thực tế trên bản ứng dụng |
| Người duyệt phạm vi | Product Manager, chờ xác nhận |
| Người xác nhận phép đo | Người phụ trách phân tích, chờ xác nhận |
| Việc chịu ảnh hưởng | Liên kết tới việc Jira có thẩm quyền |

Không ghi “đã duyệt” chỉ vì người soạn đã cập nhật trang. Cần có bằng chứng duyệt và chỉ rõ phiên bản. Trong lúc chờ duyệt, việc Jira phải cho biết đang triển khai theo phiên bản nào, không ngầm chạy theo mọi sửa đổi mới nhất.

### 5.3. Giao việc và cập nhật

Từ ý tưởng, liên kết tới việc triển khai Jira thay vì tạo một hàng delivery mới trên mỗi công cụ. Người thực hiện cập nhật trạng thái tại Jira. PM đọc từ đó để theo dõi; nếu thấy trạng thái sai, yêu cầu người chịu trách nhiệm sửa bản chính hoặc sửa tại bản chính theo quyền được giao.

Khi phạm vi đổi, PM ghi quyết định tại PRD, chỉ rõ phiên bản và lý do, rồi cập nhật liên kết/phạm vi áp dụng của việc Jira. Cần kiểm tra xem việc đang làm, thiết kế, kiểm thử và kế hoạch ra mắt có cùng hiểu một phiên bản hay không.

### 5.4. Đo kết quả mà không tạo hai định nghĩa

Với Q01, định nghĩa phép đo cần giữ các quy ước từ tình huống: giờ địa phương **UTC+7**; đơn vị đếm là **tài khoản đủ điều kiện**; `confirmed` phải xuất hiện **sau `eligible` và tối đa 60 giây** tính từ mốc đó. Chỉ số chính không bắt buộc có `tap`, vì ứng dụng có thể hiển thị lại kết quả cũ.

Lưu quy ước này ở một mục có phiên bản. Amplitude hoặc Mixpanel là nơi dựng và đối chiếu báo cáo theo định nghĩa đó, không phải hai nơi tự quyết định lại chỉ số. Nếu hai báo cáo lệch, kiểm tra sự kiện gốc, thứ tự, biên thời gian, múi giờ, đơn vị đếm và phiên bản cấu hình trước khi kết luận sản phẩm tốt hơn hay kém hơn.

Đây là vai trò của quản trị thông tin đối với quyết định sản phẩm: tránh ra quyết định ưu tiên hoặc ra mắt dựa trên hai số cùng tên nhưng khác nghĩa. Bài này không thay thế bài thực hành tính phễu và không cộng mẫu năm tài khoản vào các đợt thử nghiệm ra mắt độc lập.

## 6. Xử lý khi đã có hai backlog lệch nhau

Không chọn nguồn đúng bằng thời điểm sửa gần nhất. Người sửa sau có thể chỉ đang sao chép một thông tin cũ. Cũng không coi “có nhiều thẻ hơn” hoặc “công cụ của quản lý” là bằng chứng có thẩm quyền.

Quy trình xử lý:

1. **Ngừng tạo thêm bản sao vận hành.** Ghi nhận các nơi đang có cùng việc và người đang dùng chúng.
2. **Xác nhận nơi có thẩm quyền theo thỏa thuận hiện hành.** Trong tình huống bài học là Jira cho trạng thái giao việc. Nếu chưa từng có thỏa thuận, PM và người chịu trách nhiệm delivery phải chốt trước khi hợp nhất.
3. **Đối chiếu danh tính và phạm vi.** Cùng tiêu đề nhưng khác mùa, khác phần việc hoặc khác phiên bản PRD có thể là hai việc khác nhau.
4. **Lập bảng chênh lệch.** Ghi trạng thái, người thực hiện, phiên bản phạm vi, nguồn bằng chứng và người cần xác nhận.
5. **Kiểm tra thực tế qua người chịu trách nhiệm và bằng chứng.** Đối chiếu kiểm thử, phạm vi đã duyệt, phần còn thiếu; không nâng trạng thái chỉ để hai bảng giống nhau.
6. **Sửa tại bản chính theo quyền.** Lưu lý do và người xác nhận. Chênh lệch có thể cho thấy Jira đang thiếu cập nhật, nhưng vẫn phải sửa Jira chứ không trao quyền cho bản sao.
7. **Rút vai trò vận hành của bản trùng.** Chuyển thành liên kết/chỉ đọc hoặc lưu trữ sau khi giữ lại thông tin riêng còn cần thiết. Không xóa mất quyết định hay bằng chứng.
8. **Kiểm tra lại đường đi của người dùng nội bộ.** Người lập báo cáo, người họp sản phẩm và người phát triển có đang mở đúng backlog không?

Mẫu bảng xử lý:

| Bản ghi | Chênh lệch | Cần xác minh | Hành động đúng |
|---|---|---|---|
| Cùng việc Jira được nhắc trong Notion | Jira “đang kiểm thử”, Notion “hoàn thành” | Điều kiện chấp nhận đã đạt chưa, ai xác nhận? | Cập nhật Jira nếu có căn cứ; thay trạng thái nhập tay ở Notion bằng liên kết |
| PRD và mô tả việc | Hai điều kiện chấp nhận khác nhau | Phiên bản nào đã được PM duyệt? | Chốt phạm vi ở PRD, dẫn đúng phiên bản tại Jira, ghi lại chênh lệch |
| Figma và ứng dụng | Thiết kế có phản hồi nhưng ứng dụng chưa đọc trạng thái | Kết quả kiểm thử trình đọc màn hình trên bản ứng dụng | Giữ việc chưa đạt theo quy trình đội; không lấy prototype làm bằng chứng đã xong |
| Linear và Jira | Bản mô phỏng đã đổi trạng thái | Có ai hiểu nhầm mô phỏng là giao việc thật không? | Giữ Jira có thẩm quyền, gắn nhãn mô phỏng; không đồng bộ ngược |

## 7. Duy trì thỏa thuận để lỗi không tái diễn

Một trang “Nơi tìm thông tin” ngắn nên trả lời được:

```text
Loại bản ghi:
Bản chính và mã/đường dẫn:
Người duy trì, người thay thế khi vắng:
Ai được đọc, ai được sửa:
Những trường có thẩm quyền tại đây:
Những trường chỉ tham chiếu từ nơi khác:
Phiên bản hiện hành hoặc cách xác định phiên bản:
Quy tắc khi có chênh lệch:
Các bản hiển thị phụ và chủ sở hữu liên kết:
```

Rà soát thỏa thuận khi đổi đội, đổi công cụ, đổi quyền truy cập hoặc trước đợt bàn giao quan trọng. Có thể theo dõi các tín hiệu như số việc có trạng thái nhập tay ở hai nơi, số liên kết hỏng và số phiên bản phạm vi không được ghi rõ. Đây là chỉ dấu chất lượng quy trình, không phải chỉ số giá trị người dùng.

Nếu sau này chuyển hẳn từ Jira sang Linear, đó là **một cuộc chuyển nơi có thẩm quyền**, không phải việc thử thêm một bảng. Cần thống nhất phạm vi di chuyển, thời điểm ngừng ghi nguồn cũ, ánh xạ danh tính và trạng thái, đối chiếu kết quả, rồi công bố nơi mới. Tại mọi thời điểm phải biết bên nào đang điều hành. Không áp dụng việc chuyển đổi này cho bài Q01: Linear trong bài chỉ là môi trường mô phỏng độc lập.

## 8. Sản phẩm mẫu: hồ sơ bản chính Q01 từ nghiên cứu tới cổng bàn giao

### 8.1. Bối cảnh và đầu vào

Đội cần sửa phản hồi nhận Q01 trong M01 mà không tạo hai backlog. Dữ kiện thật **trong tình huống giả lập** là PV02 muốn xem số vàng, PV03 không muốn đóng hộp thoại, PV05 không nghe được kết quả sau trạng thái chờ; GD01 được giữ riêng. Chưa có bằng chứng PRD đã được duyệt hay ứng dụng đã qua kiểm thử. Vì thế sản phẩm đầu ra hoàn chỉnh ở đây là **hồ sơ sẵn sàng trình duyệt**, không phải tuyên bố đã bàn giao phát triển hoặc đã ra mắt.

Các mã bên dưới là mã quy ước của mục 4.1, không phải ID trên dịch vụ thật. v0.2 là **nhãn đề nghị**, không mặc định trùng số phiên bản do Confluence cấp. Khi áp dụng cần ghi cả nhãn phạm vi và định danh phiên bản trang chính xác. Không tạo URL giả; trong bài dùng quan hệ giữa mã để tự đối chiếu trên giấy.

### 8.2. Bộ hồ sơ đầu ra đã điền

**A. Thẻ điều hướng duy nhất cho buổi rà soát**

| Trường | Giá trị trong hồ sơ mẫu |
|---|---|
| Tên | Phản hồi trạng thái nhận Q01, mùa M01 |
| Ý tưởng | idea:Q01-STATUS, nơi quản lý trạng thái khám phá là Jira Product Discovery |
| Phạm vi | prd:Q01-STATUS, đề nghị v0.2; chưa có bằng chứng duyệt, phải tra hồ sơ duyệt trước khi áp dụng |
| Giao việc | work:JIRA-Q01-01; chỉ xem và sửa trạng thái giao việc tại Jira theo quyền |
| Thiết kế | Hai luồng Figma: xác nhận trong màn chơi và tra cứu sau gián đoạn; mốc bàn giao phải được PM và thiết kế xác định trong PRD trước khi dùng |
| Bằng chứng | PV02, PV03, PV05 dẫn về bảng nghiên cứu; GD01 không được sao chép vào thẻ |
| Chủ sở hữu thẻ | PM chịu trách nhiệm kiểm tra quan hệ mã và đường dẫn khi điền bản thật |
| Bản mô phỏng | simulation:LINEAR-Q01-01, không có quyền điều hành việc thật |

Thẻ đã chỉ rõ nơi tìm từng câu trả lời, không giữ một giá trị trạng thái delivery nhập tay. Trạng thái phạm vi “chưa có bằng chứng duyệt” không được hiểu thành trạng thái việc Jira.

**B. Nhật ký thay đổi và kiểm chứng nhận định**

| Trường | Giá trị đề nghị |
|---|---|
| Hồ sơ | prd:Q01-STATUS, nhãn phạm vi v0.2; trạng thái đề nghị, chưa được duyệt |
| Vấn đề | Người dùng không chắc kết quả sau khi mất phản hồi; phản hồi còn cần nhận biết bằng trình đọc màn hình |
| Nhận định đã đối chiếu | PV02 cần thấy số vàng; PV03 cần tiếp tục chơi không thêm bước đóng hộp thoại; PV05 cần nghe kết quả sau chờ |
| Nhận định bị loại | “Cả năm muốn hộp thoại”, “PV02 bị trừ vàng”, “PV01 được cộng hai lần”; không có nguồn hợp lệ cho các khẳng định này |
| Phạm vi đề nghị | Xác nhận trong màn chơi, tra cứu lại sau gián đoạn, xử lý nhấn lại và thông báo trạng thái có thể tiếp cận |
| Ràng buộc không đổi | M01, một tài khoản đủ điều kiện nhận Q01 một lần, 100 vàng; không suy ra cộng hai lần từ hai yêu cầu |
| Quyền duyệt | PM duyệt phạm vi; người phụ trách phân tích xác nhận phép đo trước khi chuyển đội phát triển |
| Việc ảnh hưởng | work:JIRA-Q01-01; cập nhật tham chiếu phạm vi sau khi có bằng chứng duyệt |
| AI và người rà soát | AI chỉ nhận câu đã ẩn danh và mã PV; người rà soát loại khẳng định không có nguồn, giữ GD01 riêng và ghi lý do sửa |

**C. Bảng quyết định điều hành và nghiệm thu hồ sơ**

| Khi nào / đầu vào kiểm tra | Nơi quyết định | Đầu ra phải lưu | Chưa đủ điều kiện thì làm gì? |
|---|---|---|---|
| Có nhận định mới về nhu cầu | Bằng chứng gốc ở Notion, nhận định ở trường riêng | Mã PV, câu gốc và diễn giải phân biệt rõ | Không có mã nguồn thì gắn nhãn chưa kiểm chứng, không biến thành kết luận |
| Chọn hướng giải pháp để trình duyệt | Ý tưởng Jira Product Discovery và PRD Confluence theo vai trò | Liên kết ý tưởng, lý do chọn và bản đề nghị v0.2 | Giữ là đề nghị; không coi ưu tiên ý tưởng là lệnh giao việc |
| Chuẩn bị chuyển đội phát triển | Hồ sơ duyệt tại PRD | PM duyệt đúng phạm vi/phiên bản, phân tích xác nhận định nghĩa, mốc thiết kế được chỉ rõ | Thiếu một xác nhận thì hồ sơ ở cổng chờ, không tuyên bố được phép triển khai |
| Người thực hiện đổi tiến độ | Việc Jira có thẩm quyền | Trạng thái và bằng chứng thực hiện trong Jira | Không sửa trạng thái phụ cho “đẹp”; tra bản chính và người chịu trách nhiệm |
| Nhấn nhận lại hoặc mở lại ứng dụng sau gián đoạn | Điều kiện chấp nhận trong PRD; kết quả kiểm thử gắn với Jira | Bằng chứng kiểm thử cấp Q01 một lần, 100 vàng và tra lại được kết quả; không suy từ prototype | Thiếu bằng chứng thì ghi chưa xác nhận đạt; không nâng thành hoàn thành |
| Trình đọc màn hình đi từ chờ sang kết quả | Điều kiện chấp nhận trong PRD và kiểm thử ứng dụng | Kết quả nghe được trạng thái trên bản ứng dụng, chỉ rõ bản kiểm thử | Hình Figma không đủ; giữ khoảng trống kiểm thử và người xử lý |
| Đối chiếu báo cáo Q01 | Định nghĩa có phiên bản trong PRD; hồ sơ kết quả do phân tích quản lý | UTC+7, đếm tài khoản đủ điều kiện, eligible trước confirmed không quá 60 giây, không buộc tap | Khác định nghĩa thì chưa so sánh; mẫu năm tài khoản không gộp với thử nghiệm ra mắt |
| Một thẻ phụ báo trạng thái khác | Thỏa thuận nguồn Jira và bằng chứng thực tế | Bảng chênh lệch, người xác minh, lý do cập nhật Jira nếu có | Chưa xác minh thì không chọn giá trị mới nhất; Linear vẫn là mô phỏng |

Dòng xử lý nhấn lại, mở lại và trình đọc màn hình là **tiêu chí đề nghị cần kiểm thử**, không phải kết quả đã quan sát. Bảng này đủ để người nhận hồ sơ biết nguồn nào phải sửa, bằng chứng nào còn thiếu và cổng nào chưa được đi qua.

### 8.3. Vì sao chọn thiết kế này và cách đi hết quy trình

1. **Tách lời gốc khỏi diễn giải:** Người rà soát có thể lần từ thay đổi v0.2 về PV05, đồng thời phát hiện AI đã xuyên tạc PV02. Sửa bản tổng hợp không được làm mất câu gốc.
2. **Tách quyền theo trường:** JPD giữ trạng thái ý tưởng, Confluence giữ hồ sơ duyệt, Jira giữ delivery. Nhờ vậy ý tưởng “được chọn” không làm việc triển khai tự chuyển thành “hoàn thành”.
3. **Một thẻ chỉ điều hướng:** Thẻ giúp người họp tìm bản chính nhưng không cần một người nhớ cập nhật cùng trạng thái ở nhiều ứng dụng. Mã và mốc phiên bản quan trọng hơn tiêu đề đẹp.
4. **Cổng bàn giao dựa trên bằng chứng:** Từ nghiên cứu, đội tạo đề nghị, xác định người duyệt, rồi dừng đúng tại phần còn thiếu. Khi PM duyệt và phân tích xác nhận, lưu bằng chứng trong PRD, dẫn đúng phiên bản vào Jira; người thực hiện cập nhật tiến độ tại Jira và gắn kiểm thử ứng dụng trước khi đánh giá kết quả. Đây là trình tự có điều kiện, không phải các hành động đã thực hiện.

**Nhánh ngoại lệ:** Nếu người lập báo cáo không có quyền đọc GD01, họ ghi “người rà soát kiểm tra riêng theo quyền” và giữ liên hệ người phụ trách, không chép GD01 sang trang công khai hơn. Nếu thẻ không mở được Jira hoặc trạng thái dẫn xuất chưa ánh xạ, hiển thị “chưa xác minh”, nhờ chủ sở hữu sửa liên kết/quyền; không lấy trạng thái Linear thay thế. Hồ sơ vẫn có thể được rà soát phần không hạn chế, nhưng các kết luận phụ thuộc bằng chứng thiếu phải chờ.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Nhập “đã xong” riêng trong Notion khi Jira còn đang kiểm thử | Hai bản ghi cùng điều hành một trường, tạo báo cáo và giao việc trái nhau | Bỏ trạng thái nhập tay ở thẻ phụ, dẫn Jira; chỉ đổi Jira khi người có quyền xác nhận bằng chứng |
| Lấy trạng thái có giờ sửa mới nhất làm chuẩn | Giờ sửa chỉ cho biết có thao tác, không cho biết ai có thẩm quyền; sao chép muộn vẫn có thể sai | Xác nhận nguồn và danh tính việc trước; lập bảng chênh lệch rồi kiểm chứng với người chịu trách nhiệm |
| Ghép hai việc chỉ vì cùng tên “nhận Q01” | Khác mùa hoặc phạm vi có thể là hai việc riêng, hợp nhất làm mất truy vết | So mã ổn định, M01 và phạm vi/phiên bản trước khi xác nhận cùng bản ghi |
| Xem PRD vừa xuất bản là phạm vi đã duyệt | Phiên bản nội dung không chứng minh quyết định duyệt, khiến đội thực hiện một thay đổi chưa cam kết | Ghi người duyệt, bằng chứng và phiên bản áp dụng; v0.2 còn chờ thì chỉ là đề nghị |
| Gửi toàn bộ GD01 cùng mã PV cho AI để “đủ ngữ cảnh” | Vượt phạm vi dữ liệu được phép và gợi nối nhầm PV01 với P01 | Chỉ gửi câu đã ẩn danh và mã PV; giữ GD01 ở người rà soát, không liên kết người phỏng vấn với tài khoản |
| Coi Delivery progress 100% hoặc ảnh Figma là nghiệm thu | Giá trị dẫn xuất phụ thuộc cấu hình, prototype không chứng minh hành vi ứng dụng | Đối chiếu việc liên kết và điều kiện PRD, cần kết quả kiểm thử thực tế, nhất là trình đọc màn hình |
| Sửa linked data source trong Notion vì tưởng là bản sao thử | Một góc nhìn có thể sửa cùng dữ liệu gốc; chỉnh thử gây thay đổi bản chính | Kiểm tra nguồn và quyền trước; dùng dữ liệu giả tách biệt cho thử nghiệm thay vì mặc định linked view là bản sao |

## Bài thực hành

Bốn bài độc lập dưới đây chỉ yêu cầu bảng/văn bản; không đăng nhập hoặc tạo dữ liệu trong dịch vụ bên ngoài. Giả định bổ sung thuộc từng bài, không cộng dồn thành dữ kiện dự án thật.

### Bài 1. Phân quyền cho sáu loại bản ghi

**Đầu vào:** Đội dùng phương án ở mục 3.2. Có sáu loại bản ghi: câu gốc PV02, nhóm nhu cầu, ý tưởng cải thiện trạng thái nhận thưởng, PRD và hồ sơ duyệt, công việc triển khai, định nghĩa chỉ số. Jira là nguồn duy nhất cho trạng thái giao việc. PM giữ phạm vi, người nghiên cứu giữ câu gốc, người phân tích xác nhận phép đo.

**Đầu ra:** Lập sáu dòng, mỗi dòng có bản chính, vai trò được sửa, nội dung nơi khác được tham chiếu và một trường không được sửa ở nơi phụ. Phân biệt rõ định nghĩa chỉ số với kết quả báo cáo; không dùng một trường “status” chung cho ý tưởng và công việc.

### Bài 2. Phát hiện chênh lệch mà không tin giờ sửa

**Đầu vào giả định riêng:** Cả ba bản ghi đều đã được xác nhận cùng work:JIRA-Q01-01, M01 và cùng phạm vi. Jira ghi “đang kiểm thử” lúc 09:00; bản sao Notion ghi “hoàn thành” lúc 10:00; Linear mô phỏng ghi “đã hủy” lúc 10:05 cùng ngày. Không có kết quả kiểm thử mới, không có quyết định hủy. Jira vẫn có thẩm quyền.

**Đầu ra:** Viết kết luận trạng thái có thẩm quyền, hai điều chưa thể kết luận và bảng ba hành động gồm nơi sửa, người xác minh, bằng chứng cần có. Không tự chuyển trạng thái Jira hoặc coi thời gian mới hơn là chứng cứ.

### Bài 3. Báo cáo khi dữ liệu cũ và quyền bị giới hạn

**Đầu vào giả định riêng:** Quy tắc đội chỉ cho hiển thị trạng thái dẫn xuất khi đọc thành công trong 15 phút gần nhất và đã ánh xạ được trạng thái. Lúc lập báo cáo 09:15 UTC+7 cùng ngày, lần đọc Jira thành công cuối là 08:45; hiện đọc nguồn bị lỗi. Thẻ phụ còn một giá trị cũ; người lập báo cáo không có quyền xem GD01. Linear vẫn chỉ là mô phỏng.

**Đầu ra:** Tính độ cũ của dữ liệu, viết một dòng trạng thái an toàn cho báo cáo và một quy trình bốn bước khôi phục. Nêu nội dung không được sao chép và nơi người đọc quay về. Không giả định công cụ tự làm mới hay yêu cầu mở rộng quyền cho mọi người.

### Bài 4. Thiết kế lại đường đi thông tin Q01

Đầu vào là các bằng chứng PV01–PV05 và quy tắc bảo mật tại mục 3.1. Giả định riêng cho bài tập tổng hợp này:

- Jira đang là nơi có thẩm quyền cho delivery. Một việc Q01 ở trạng thái “đang kiểm thử”.
- Có một hàng Notion mô tả cùng việc, ghi “hoàn thành”. Đây là bản sao backlog cũ, không phải bản ghi bằng chứng PV.
- Một bản mô phỏng Linear ghi “đã hủy”. Không có quyết định hủy phạm vi thật được cung cấp.
- PRD mới có bản nháp bổ sung điều kiện cho trình đọc màn hình; chưa có xác nhận duyệt phiên bản đó.
- Một ảnh chụp thiết kế cho thấy phản hồi thành công, nhưng chưa có kết quả kiểm thử trình đọc màn hình trên ứng dụng.

Đây là giả định luyện tập về quản trị bản ghi, không phải dữ kiện đã quan sát được trong một đội thật.

Hãy tạo bộ kết quả ở dạng bảng/văn bản; không cần đăng nhập hay tạo dữ liệu trong dịch vụ bên ngoài:

1. Bản đồ ít nhất sáu loại bản ghi, có bản chính, người duy trì, quyền sửa và cách tham chiếu.
2. Một thẻ điều hướng việc Q01 không chứa trạng thái delivery nhập tay.
3. Một quy tắc riêng cho Jira Product Discovery, Jira và Linear, làm rõ trạng thái nào được quản lý ở đâu.
4. Bảng xử lý ba chênh lệch: trạng thái Notion, trạng thái Linear và phiên bản PRD.
5. Một mục nhật ký thay đổi PRD ghi rõ phần đề nghị, nguồn PV05, người cần duyệt và việc chịu ảnh hưởng.
6. Một quy tắc dữ liệu nêu rõ nội dung nào được đưa vào AI và nội dung nào giữ riêng.

Trước khi xem phần đối chiếu, tự trả lời: một người chỉ mở thẻ tham chiếu có thể biết phải đi đâu để xác định trạng thái công việc và phạm vi đang có hiệu lực không?

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành</summary>

**Bài 1.** Một phương án đủ sáu dòng:

| Loại bản ghi | Bản chính và người sửa | Nơi khác được giữ | Không sửa ở nơi phụ |
|---|---|---|---|
| Câu gốc PV02 | Notion; người nghiên cứu | Mã PV02, câu trích được phép và liên kết | Lời người tham gia |
| Nhóm nhu cầu | Miro; người tổng hợp nghiên cứu | Mã nhóm và liên kết về PV | Không chỉnh câu gốc trong nhóm |
| Ý tưởng | Jira Product Discovery; PM | Mã ý tưởng, liên kết và trạng thái khám phá có nguồn | Không tự đặt trạng thái giao việc |
| PRD và duyệt | Confluence; PM theo quyền, duyệt phải có bằng chứng | Phần/phiên bản áp dụng và quyết định | Không ghi phạm vi cạnh tranh trong thẻ phụ |
| Công việc triển khai | Jira; người thực hiện/người điều phối theo quyền | Mã việc, liên kết, hiển thị dẫn xuất hợp lệ | Trạng thái giao việc |
| Định nghĩa chỉ số | Mục có phiên bản trong PRD; người phân tích soạn/xác nhận, PM duyệt phạm vi | Mã định nghĩa và phiên bản trong báo cáo | Không đổi cửa sổ đo ở biểu đồ rồi coi là cùng định nghĩa |

Kết quả báo cáo là bản ghi khác với định nghĩa: kết quả cần nguồn sự kiện, thời điểm chốt và cấu hình áp dụng. Cách phân này tránh một nhóm tự đổi nghĩa chỉ số khi dựng báo cáo.

**Bài 2.** Trạng thái có thẩm quyền hiện đọc được là “đang kiểm thử” tại Jira. Chưa thể kết luận việc đã hoàn thành hay phạm vi thật đã bị hủy vì hai giá trị kia không có thẩm quyền và thiếu bằng chứng.

| Hành động | Nơi sửa | Người xác minh và căn cứ |
|---|---|---|
| Kiểm tra thực tế trước khi xem xét đổi tiến độ | Jira nếu có bằng chứng cần sửa | Người điều phối và người thực hiện đối chiếu điều kiện chấp nhận/kết quả kiểm thử |
| Rút trạng thái nhập tay khỏi bản sao | Thẻ Notion chuyển thành điều hướng, giữ lại thông tin riêng có giá trị | PM/chủ sở hữu thẻ xác nhận mã việc và nguồn Jira |
| Ngăn hiểu nhầm quyết định hủy | Gắn nhãn mô phỏng trong Linear, không ghi ngược Jira | Người phụ trách bài tập xác nhận đây là mô phỏng; hủy thật cần quyết định phạm vi tại hồ sơ có thẩm quyền |

Không cần làm ba trạng thái giống nhau: cần chỉ một nơi điều hành và các nơi phụ đúng vai trò.

**Bài 3.** Dữ liệu cũ 30 phút, vượt ngưỡng 15 phút của giả định bài tập. Dòng an toàn: “Trạng thái hiện tại chưa xác minh; lần đọc Jira thành công cuối 08:45 UTC+7, báo cáo lập 09:15 UTC+7 cùng ngày; tra việc Jira có thẩm quyền khi truy cập được.” Không trình bày giá trị cũ như trạng thái hiện tại.

Bốn bước: (1) ẩn/đánh dấu phần dẫn xuất không còn hợp lệ và giữ thông tin thời điểm; (2) dẫn về mã/liên kết Jira, báo người phụ trách tích hợp kiểm tra lỗi trong phạm vi quyền; (3) đọc lại nguồn, kiểm tra ánh xạ trạng thái và thời điểm trước khi cho hiển thị lại; (4) lưu kết quả kiểm tra rồi rà thẻ phụ để không còn giá trị nhập tay cạnh tranh. GD01 không được sao chép sang báo cáo hay AI; người rà soát kiểm tra riêng theo quyền. Linear không phải nguồn thay thế khi Jira lỗi.

**Bài 4.** Bộ nộp mẫu gồm sáu thành phần:

| Thành phần | Đầu ra gợi ý và lý do |
|---|---|
| Bản đồ sáu loại thông tin | Câu gốc → Notion/nghiên cứu; nhóm nhu cầu → Miro/người tổng hợp; ý tưởng → Jira Product Discovery/PM; PRD và duyệt → Confluence/PM; delivery → Jira/người thực hiện theo quyền; định nghĩa đo → PRD/người phân tích xác nhận. Nơi khác giữ mã và liên kết, không sửa lại các trường có thẩm quyền này. |
| Thẻ điều hướng | Ghi work:JIRA-Q01-01 là nơi xem delivery, prd:Q01-STATUS là nơi tìm phạm vi, hai luồng Figma là nơi tìm thiết kế, PM duy trì liên kết; không nhập giá trị trạng thái. |
| Quy tắc trạng thái | JPD quyết định trạng thái khám phá, Jira quyết định delivery, Linear chỉ ghi kết quả mô phỏng. Các trạng thái không có cùng ý nghĩa nên không đồng bộ ngược. |
| Xử lý ba chênh lệch | Notion “hoàn thành” → bỏ giá trị nhập tay sau khi giữ thông tin riêng; Linear “đã hủy” → gắn nhãn mô phỏng, không hủy Jira; PRD nháp → chờ PM duyệt. Đầu vào chưa cho phiên bản đang được duyệt nên phải xác minh, không tự gán số phiên bản áp dụng. |
| Nhật ký PRD | Đề nghị v0.2 bổ sung phản hồi trình đọc màn hình, nguồn PV05, PM cần duyệt phạm vi và phân tích cần xác nhận phép đo, ảnh hưởng work:JIRA-Q01-01. Chưa kiểm thử ứng dụng thì ghi khoảng trống bằng chứng. |
| Giới hạn AI | Chỉ câu đã ẩn danh và mã PV; không có tên/liên hệ/bản ghi âm/mã tài khoản, không đưa GD01 vào AI. GD01 ở người rà soát, không suy nối PV01 với P01. |

Các điểm kiểm tra chất lượng cho bộ nộp này:


- Bằng chứng PV có bản chính riêng, không bị thay bằng nhận định AI. Miro dẫn mã và giữ nhu cầu PV03 bên cạnh PV02; PV05 được đưa vào kiểm tra khả năng tiếp cận.
- Jira Product Discovery quản lý ý tưởng; Jira quản lý trạng thái việc triển khai. Có liên kết giữa hai bản ghi, không yêu cầu nhập lại cùng trạng thái tại cả hai.
- Thẻ Notion trùng backlog được chuyển thành thẻ điều hướng hoặc lưu trữ có nhãn sau khi giữ lại thông tin cần thiết. Chưa có bằng chứng để chuyển Jira thành “hoàn thành”.
- Linear được ghi rõ là mô phỏng. “Đã hủy” trong mô phỏng không hủy việc thật, không kích hoạt cập nhật ngược vào Jira và không xuất hiện như quyết định chính thức.
- PRD giữ cả phiên bản đang được áp dụng và bản nháp thay đổi, có người duyệt, lý do và liên kết tới việc chịu ảnh hưởng. Không gọi bản nháp là phạm vi đã duyệt.
- Ảnh Figma không thay thế kiểm thử ứng dụng. Chưa có kết quả kiểm thử thì không tuyên bố điều kiện về trình đọc màn hình đã đạt.
- Chỉ câu đã ẩn danh và mã PV được dùng thử AI. GD01 được người rà soát giữ riêng; không có suy luận nối PV01 với P01 và không có kết luận cộng hai lần.
- Không tạo thêm trang “PRD mới nhất” cạnh PRD cũ mà thiếu quy tắc có thẩm quyền. Các bản lịch sử được giữ để truy vết, không được dùng cạnh tranh với bản hiện hành.

Nếu phương án vẫn yêu cầu một người nhớ đổi cùng trạng thái trong Jira, Notion và Linear mỗi ngày, phương án đó chưa giải quyết nguyên nhân. Hãy bỏ quyền điều hành ở các bản phụ, thay vì chỉ thêm lời nhắc cập nhật.

</details>

## Câu hỏi tự kiểm tra

1. Hai trang cùng hiển thị một việc có luôn là hai backlog không? Cần kiểm tra điều gì?
2. Vì sao ý tưởng “được chọn” trong Jira Product Discovery và việc “đang kiểm thử” trong Jira có thể cùng đúng?
3. Lịch sử phiên bản PRD cung cấp điều gì, và còn thiếu gì để xác nhận phạm vi được phép triển khai?
4. Nếu một trạng thái Jira mới chưa có trong bảng ánh xạ của báo cáo, có nên ánh xạ mặc định thành “hoàn thành” không? Vì sao?
5. Một người không mở được GD01 có được nhờ người khác chép vào trang tổng hợp dùng chung không?
6. Nếu số liệu Amplitude và Mixpanel cùng tên nhưng khác kết quả, đâu là điểm bắt đầu kiểm tra để không tạo hai định nghĩa chỉ số?

<details>
<summary>Đáp án gợi ý cho sáu câu hỏi tự kiểm tra</summary>

1. **Không.** Cần kiểm tra mã bản ghi, nguồn dữ liệu và hành vi quyền sửa. Hai góc nhìn của cùng nguồn vẫn có thể điều hành một tập bản ghi; hai bản sao độc lập tự nhập trạng thái mới tạo rủi ro cạnh tranh.
2. **Vì chúng trả lời hai câu hỏi khác nhau.** Trạng thái khám phá thể hiện quyết định đầu tư, trạng thái delivery thể hiện tiến độ thực thi. Jira tiếp tục là nguồn duy nhất cho câu hỏi thứ hai.
3. **Lịch sử cho biết nội dung thay đổi và phiên bản để đối chiếu.** Còn cần bằng chứng ai duyệt phạm vi nào, phiên bản áp dụng và xác nhận phép đo theo quy trình Q01; xuất bản trang không đủ.
4. **Không.** Trạng thái chưa ánh xạ phải được đánh dấu chưa xác minh và dẫn về Jira; ánh xạ mặc định có thể che công việc chưa đạt. Chủ sở hữu phải kiểm tra ý nghĩa, ánh xạ và thử lại hiển thị.
5. **Không tự mở rộng chia sẻ.** Thiếu quyền không phải lỗi cần chữa bằng sao chép. Người rà soát kiểm tra riêng, người làm báo cáo nêu giới hạn kết luận; chỉ câu đã ẩn danh và mã PV được phép dùng thử AI trong tình huống này.
6. **Bắt đầu từ định nghĩa có phiên bản trong PRD và sự kiện gốc.** So đơn vị tài khoản, UTC+7, thứ tự eligible trước confirmed, biên tối đa 60 giây và không bắt buộc tap; sau đó đối chiếu cấu hình báo cáo. Không sửa định nghĩa ở từng công cụ chỉ để hai số bằng nhau.

</details>

## Checklist nghiệm thu

- [ ] Mỗi loại bản ghi có đúng một bản chính và người duy trì; tách ý tưởng, phạm vi, delivery và kết quả.
- [ ] Cùng công việc được nhận diện bằng mã ổn định, mùa/phạm vi; không hợp nhất chỉ theo tên.
- [ ] Jira là nơi duy nhất quyết định trạng thái giao việc; Linear có nhãn mô phỏng và không ghi ngược.
- [ ] Thẻ phụ chỉ dẫn nguồn hoặc hiển thị dẫn xuất hợp lệ, không có trạng thái delivery nhập tay.
- [ ] Hiển thị dẫn xuất có nguồn, thời điểm đọc, quy tắc dữ liệu cũ/chưa ánh xạ và cách quay về bản chính.
- [ ] PRD ghi đúng phiên bản áp dụng, phần đề nghị, người duyệt và bằng chứng duyệt; chưa duyệt không gọi là đã duyệt.
- [ ] PV02 giữ câu gốc, PV03 không bị bỏ khỏi nhóm nhu cầu; mọi nhận định tóm tắt đều truy được mã PV hoặc được đánh dấu chưa kiểm chứng.
- [ ] GD01 được giữ riêng, không nối PV01 với P01; đầu vào AI chỉ chứa câu đã ẩn danh và mã PV được phép.
- [ ] Có điều kiện chấp nhận và chỗ lưu kiểm thử nhấn lại, mở lại ứng dụng, trình đọc màn hình; chưa kiểm thử không tuyên bố đã đạt.
- [ ] Định nghĩa Q01 giữ UTC+7, đơn vị tài khoản, thứ tự và biên 60 giây; không ép tap hoặc gộp mẫu năm tài khoản với đợt ra mắt.
- [ ] Chênh lệch được xác minh bằng phạm vi và bằng chứng; sửa tại bản chính theo quyền, không lấy giờ sửa mới nhất làm chuẩn.
- [ ] Người nhận hồ sơ thử mở được nguồn cần dùng theo quyền; đường dẫn lỗi có người xử lý, không giải quyết bằng sao chép dữ liệu hạn chế.

## Kết luận

Bản chính tốt không phải nơi chứa nhiều thông tin nhất. Đó là nơi đội biết phải sửa, phải kiểm tra và phải chịu trách nhiệm. Với mỗi loại bản ghi, chọn một nơi có thẩm quyền; với mỗi ý nghĩa trạng thái, chọn một nơi quyết định; ở các nơi còn lại, ưu tiên mã ổn định, liên kết và phiên bản rõ ràng.

Trong Q01, điều này có nghĩa: bằng chứng không bị hòa lẫn với suy diễn, PRD không bị sao chép thành nhiều phạm vi, Jira là nguồn duy nhất cho trạng thái giao việc và Linear chỉ là mô phỏng. Nhờ vậy, quyết định phát triển và ra mắt dựa trên cùng một chuỗi thông tin có thể truy vết, thay vì dựa vào backlog mà người nói tình cờ mở trước.

## Tài liệu tham khảo

1. [Notion Help — Data sources & linked databases](https://www.notion.com/help/data-sources-and-linked-databases). Tra cách linked data source dùng cùng dữ liệu, ảnh hưởng khi sửa và quyền truy cập theo nguồn gốc; phân biệt góc nhìn với bản sao độc lập.
2. [Atlassian — Link an idea to a Jira work item](https://support.atlassian.com/jira-product-discovery/docs/link-an-idea-to-a-jira-issue/). Tra quan hệ ý tưởng–delivery, cách tạo/liên kết việc và các điều kiện quyền trước khi thao tác.
3. [Atlassian — Configure the delivery progress field](https://support.atlassian.com/jira-product-discovery/docs/configure-the-delivery-progress-field/). Tra nguồn việc liên kết, kiểu ước lượng và cấu hình ảnh hưởng số tiến độ; không nhầm giá trị dẫn xuất với bằng chứng nghiệm thu.
4. [Atlassian — Create, update, and manage written content in Confluence Cloud](https://support.atlassian.com/confluence-cloud/docs/create-edit-and-publish-a-page/). Tra page, live doc, xuất bản và lịch sử phiên bản để tổ chức PRD cần duyệt và truy vết thay đổi.

Các quy tắc phân quyền bản chính trong bài là phương án quản trị đề nghị cho Q01, không phải cấu hình mặc định do các ứng dụng tự áp đặt. Cần kiểm tra quyền và cấu hình thực tế trước khi áp dụng.
