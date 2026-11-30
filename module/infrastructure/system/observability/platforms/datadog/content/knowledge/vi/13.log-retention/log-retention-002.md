# Thiết kế index, thứ tự định tuyến và thời gian lưu giữ

Một log checkout lỗi có thể khớp cả quy tắc “logs checkout production” và “logs lỗi production”. Nếu index rộng nằm trước, record có thể được giữ theo thời gian ngắn hơn nhu cầu điều tra lỗi. Một index catch-all đặt đầu danh sách còn có thể nhận gần như mọi record và làm các quy tắc phía sau mất tác dụng.

Thiết kế index cần bắt đầu từ nhu cầu truy vấn và thời gian giữ bằng chứng, sau đó xác định filter, thứ tự routing và chính sách loại. Trong Datadog Logs, indexing là một phần của vòng đời dữ liệu, không đồng nghĩa toàn bộ ingestion hoặc archive.

Bài học dùng một tổ chức giả định để lập bảng chính sách và kiểm thử routing. Các số ngày là mục tiêu minh họa của bài toán, không phải danh sách lựa chọn hiện thời, mức mặc định hoặc khuyến nghị tuân thủ. Cần kiểm tra khả năng cùng điều khoản của organization thực tế trước khi chọn cấu hình.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Nhóm logs theo nhu cầu truy vấn và thời gian lưu.
- Giải thích cách thứ tự index ảnh hưởng record khớp nhiều filter.
- Đặt quy tắc cụ thể và catch-all theo thiết kế có chủ đích.
- Phân biệt routing vào index với exclusion trong index.
- Nhận diện việc giữ lỗi lâu nhưng mất ngữ cảnh liên quan.
- Kiểm tra tác động tới quyền, mức sử dụng và dữ liệu lịch sử.
- Tạo ma trận record mẫu để xác nhận chính sách.

Bạn nên biết pipeline có thể chuẩn hóa timestamp, service, status và thuộc tính trước bước index routing.

## 2. Index phục vụ nhu cầu nào?

Một index là phạm vi lưu và tìm kiếm logs theo những chính sách được cấu hình. Nó có thể giúp tổ chức dữ liệu có nhu cầu lưu giữ, truy vấn hoặc quản trị khác nhau.

Trước khi tạo index, trả lời:

```text
Ai cần tìm loại log này?
Họ thường tìm trong bao lâu sau sự kiện?
Những thuộc tính nào giúp xác định nhóm dữ liệu?
Cần giữ ngữ cảnh nào để điều tra?
Có điều kiện dữ liệu hoặc quyền nào phải đáp ứng?
Mức sử dụng được quản lý bởi ai?
```

Không tạo index chỉ vì một service mới xuất hiện. Nếu nhiều service có cùng chính sách, có thể dùng tag để phân biệt trong một nhóm index phù hợp.

Ngược lại, gom mọi dữ liệu vào một index với một retention duy nhất có thể không đáp ứng những nhu cầu khác nhau.

## 3. Nhóm dữ liệu theo hợp đồng sử dụng

Những chiều có thể dùng để thiết kế:

| Chiều | Câu hỏi |
| --- | --- |
| Môi trường | Production và lab có nhu cầu giữ giống nhau không? |
| Mục đích sự kiện | Điều tra sự cố, theo dõi hoạt động hay một loại bằng chứng nghiệp vụ? |
| Severity | Có cần giữ một số lỗi lâu hơn log thông thường không? |
| Tần suất truy vấn | Dữ liệu được tìm hàng ngày hay rất hiếm? |
| Chủ sở hữu | Nhóm nào hiểu nguồn và chịu trách nhiệm mức sử dụng? |
| Hạn chế dữ liệu | Có điều kiện tối thiểu, tối đa hoặc quyền cần xác nhận không? |

Một record có thể thuộc nhiều nhu cầu. Không giải quyết xung đột bằng cách tự chọn số ngày lớn nhất cho mọi thứ. Cần xác nhận chính sách phù hợp cả nhu cầu giữ lẫn giới hạn dữ liệu.

### Severity không thay mọi loại phân loại

Một sự kiện nghiệp vụ quan trọng có thể được ghi ở mức info. Một debug record có thể chứa thông tin không nên giữ. Không dùng severity như tiêu chí duy nhất cho mọi quyết định lưu.

## 4. Routing dựa trên record sau xử lý

Pipeline có thể đổi service, chuẩn hóa status hoặc tạo thuộc tính được filter index sử dụng.

Ví dụ:

```text
Đầu vào có app=checkout.
Pipeline chuẩn hóa service=checkout-api.
Index filter dùng service:checkout-api.
```

Thiết kế phải dựa trên những giá trị có hiệu lực tại điểm routing. Một filter dùng tên cũ có thể không còn nhận dữ liệu mới sau thay đổi pipeline.

Nếu env chỉ nằm trong một custom field mà chưa là tag, cú pháp filter và schema phải được kiểm tra theo dữ liệu thực tế. Đừng suy ra từ namespace hoặc tên host rằng record chắc chắn có `env:production`.

## 5. Thứ tự index quyết định khi nhiều filter cùng khớp

Trong mô hình index routing logs thông thường của Datadog, record được định tuyến tới index đầu tiên khớp filter theo thứ tự cấu hình.

```mermaid
flowchart TD
    A[Record đã qua xử lý] --> B{Khớp index 1?}
    B -->|Có| I1[Index 1 và chính sách tương ứng]
    B -->|Không| C{Khớp index 2?}
    C -->|Có| I2[Index 2 và chính sách tương ứng]
    C -->|Không| D[Tiếp tục theo thứ tự đã thiết kế]
```

Một filter cụ thể thường cần được xem trước những filter rộng hơn nếu đó là ưu tiên chính sách. Nhưng “cụ thể” không thay cho quyết định nghiệp vụ: khi hai nhóm có điều kiện chồng, phải ghi rõ nhóm nào ưu tiên và vì sao.

Không mặc định một record được sao chép vào mọi index có filter khớp. Các đường khác như archive có thể có chính sách riêng, nhưng đó là cấu hình khác.

## 6. Bảng chính sách minh họa

Giả sử tổ chức đã xác nhận những mục tiêu nội bộ sau. Thời gian lưu chỉ là yêu cầu giả định để lập kế hoạch; phải đối chiếu lựa chọn thực tế được sản phẩm hỗ trợ.

| Thứ tự | Index minh họa | Filter ý định | Mục tiêu lưu giả định | Mục đích |
| --- | --- | --- | --- | --- |
| 1 | `business-audit` | `source:business-audit` | 30 ngày | Một nhóm sự kiện có yêu cầu điều tra riêng |
| 2 | `prod-errors` | Production và error/critical | 14 ngày | Điều tra lỗi production |
| 3 | `checkout-prod` | Checkout production còn lại | 7 ngày | Tra cứu hoạt động checkout |
| 4 | `lab-events` | Lab | 2 ngày | Kiểm thử có phạm vi |
| 5 | `unclassified` | Phần còn lại theo chính sách | 3 ngày | Nhận diện nguồn chưa phân loại |

Một cách viết filter cho các dòng giữa có thể là:

```text
env:production (status:error OR status:critical)

env:production service:checkout-api

env:lab
```

Filter cuối có thể là phạm vi rộng theo chức năng cấu hình. Chỉ dùng catch-all giữ dữ liệu nếu chính sách cho phép; nó không nên trở thành nơi chứa mọi nguồn chưa được đánh giá mà không có người phụ trách.

### Các số ngày cần được đưa thành cấu hình có thể đáp ứng

Nếu organization không có lựa chọn đúng như mục tiêu, cần chọn phương án sản phẩm hoặc kiến trúc phù hợp với yêu cầu đã được xác nhận. Không sửa yêu cầu chỉ để nó trùng một giá trị tiện chọn, cũng không khẳng định mọi con số trong bảng đều có sẵn.

## 7. Chạy record mẫu qua bảng routing

| Record mẫu | Những nhóm có thể khớp | Index dự kiến theo thứ tự |
| --- | --- | --- |
| Business audit ở production, status error | Audit, lỗi production, catch-all | `business-audit` |
| Checkout production, status error | Lỗi production, checkout, catch-all | `prod-errors` |
| Checkout production, status info | Checkout, catch-all | `checkout-prod` |
| Payment production, status critical | Lỗi production, catch-all | `prod-errors` |
| Workload lab, status info | Lab, catch-all | `lab-events` |
| Nguồn chưa có env phù hợp | Có thể chỉ catch-all | `unclassified` theo thiết kế |

Bảng giúp phát hiện xung đột trước khi áp dụng. Nếu một record cần chính sách khác, sửa điều kiện hoặc ưu tiên dựa trên hợp đồng, không chờ tới khi dữ liệu hết lưu mới phát hiện.

### Hai lỗi thứ tự dễ gặp

Nếu `checkout-prod` đặt trước `prod-errors`, lỗi checkout có thể vào nhóm retention checkout thay vì nhóm lỗi theo mục tiêu.

Nếu catch-all đặt đầu, những index cụ thể phía sau có thể không nhận record nào thuộc phạm vi đó.

Một danh sách filter đúng riêng lẻ vẫn có thể tạo chính sách sai khi thứ tự không đúng.

## 8. Exclusion trong index không phải routing dự phòng

Sau khi record được định tuyến tới index, exclusion có thể làm record không được giữ trong index đó theo chính sách.

Ví dụ `checkout-prod` loại một số health-check info có:

```text
@http.route:"/health"
```

Điều kiện thực tế cần được thiết kế đủ chặt, chẳng hạn chỉ một loại log mà đội vận hành đã xác nhận không cần giữ trong index đó.

Không mặc định record bị exclusion sẽ đi tiếp tới `unclassified` ở phía sau. Routing index và loại khỏi index là hai quyết định cần kiểm tra riêng.

### Exclusion không xóa ingestion đã xảy ra

Record có thể đã được thu thập, tiếp nhận và xử lý trước khi loại khỏi index. Những đường khác có thể vẫn sử dụng record nếu đã được cấu hình.

Nếu mục tiêu là giảm dữ liệu gửi từ nguồn, cần xem một lựa chọn khác ở nguồn hoặc collector và đánh giá phần bằng chứng mất đi. Loại khỏi index không đồng nghĩa chưa từng ingest hoặc không phát sinh mọi loại mức sử dụng.

## 9. Retention cần giữ đủ ngữ cảnh, không chỉ record lỗi

Giữ error 14 ngày nhưng info liên quan chỉ còn 2 ngày có thể khiến một cuộc điều tra muộn chỉ thấy kết quả thất bại, thiếu chuỗi hoạt động trước đó.

Những ngữ cảnh có thể cần gồm:

- Bắt đầu và kết thúc công việc.
- Quyết định retry hoặc fallback.
- Phiên bản và mốc triển khai.
- Trạng thái nghiệp vụ liên quan.
- Request hoặc trace context phù hợp.

Không có nghĩa phải giữ mọi info cùng thời gian với error. Cần xác định tập ngữ cảnh thực sự quan trọng, phương án giữ và thời gian mà người điều tra cần sử dụng.

### Kiểm tra một cuộc điều tra giả định

Hãy hỏi: “Nếu lỗi được phát hiện sau một tuần, còn đủ dữ liệu nào để hiểu hành vi?”. Dùng một record mẫu và những phụ thuộc của nó để kiểm tra chính sách.

Nếu traces hoặc dữ liệu phụ thuộc có thời gian sẵn khác logs, ghi rõ giới hạn correlation. Cùng một ID không làm mọi tín hiệu tự còn dữ liệu trong cùng khoảng.

## 10. Retention trong index khác archive

Index phục vụ tập dữ liệu có thể tìm theo cơ chế và thời gian lưu tương ứng. Archive là một đích hoặc chính sách khác cần được cấu hình riêng.

Trước khi dùng archive làm phương án cho dữ liệu cũ, xác nhận:

- Phạm vi logs nào được đưa vào archive?
- Có bao gồm loại bị index exclusion theo cấu hình không?
- Dữ liệu đã qua những xử lý nào?
- Đích lưu, quyền và vòng đời dữ liệu là gì?
- Cơ chế đưa trở lại khả năng tìm kiếm có phù hợp thời gian cần dùng không?
- Mức sử dụng và công việc vận hành liên quan là gì?

Không mặc định archive là raw backup của mọi log. Record bị loại tại nguồn hoặc chưa tới đường archive không thể được khôi phục từ một archive không có nó.

Một saved view cũng không lưu bản sao dữ liệu chỉ vì nó có query cho khoảng cũ.

## 11. Dữ liệu muộn và timestamp cần được tính trong thiết kế

Một log mới ingest có thể mang timestamp cũ. Nếu đang thiết kế nhu cầu tìm theo tuổi dữ liệu, cần hiểu cách sản phẩm xác định thời gian và khả năng tiếp nhận dữ liệu muộn.

Không chỉ lấy “đã gửi hôm nay” làm bảo đảm record sẽ tìm được trong một khoảng ngày tương ứng. Date remapper hoặc đồng hồ nguồn có thể đặt record vào một mốc khác.

Kiểm tra bằng fixture:

- Timestamp hiện tại đúng múi giờ.
- Timestamp có offset.
- Record đến muộn trong phạm vi được hỗ trợ.
- Giá trị thời gian không hợp lệ.

Đối chiếu kết quả thực tế theo phiên bản và sản phẩm. Không dùng một số ngày retention để suy mọi giới hạn timestamp hoặc hành vi xử lý.

## 12. Quyền đọc và việc đổi index

Một thay đổi routing có thể làm record nằm trong phạm vi quyền khác. Người trước đây thấy log có thể không còn thấy nếu dữ liệu mới đi sang index khác.

Khi thiết kế, kiểm tra:

- Nhóm nào cần đọc dữ liệu nào?
- Cơ chế quyền của sản phẩm có áp dụng theo phạm vi mong muốn không?
- View, dashboard và monitor đang tìm những tập dữ liệu nào?
- Các vai trò quản lý index và quyền đọc logs có phù hợp không?

Index không tự là một hàng rào cách ly hoàn chỉnh cho mọi yêu cầu. Nếu nhu cầu có điều kiện truy cập đặc thù, dùng mô hình quyền cùng kiến trúc được hỗ trợ và xác nhận phạm vi.

Không thêm quyền rộng chỉ để một query cũ hết trống. Trước tiên xác định record đã đổi index hay người xem đang ở phạm vi khác.

## 13. Mức sử dụng cần được tính theo dữ liệu thực tế

Những yếu tố cần ước lượng:

```text
Số record và khối lượng mỗi ngày theo nhóm.
Tỷ lệ khớp từng index theo thứ tự.
Tỷ lệ bị exclusion theo chính sách.
Retention và lựa chọn sản phẩm.
Lưu lượng đỉnh, debug tạm thời và số replica.
Archive hoặc hoạt động tìm dữ liệu cũ nếu dùng.
```

Các yếu tố có thể ảnh hưởng mức sử dụng theo những cách khác nhau. Không coi một phép nhân khối lượng với số ngày là hóa đơn Datadog cho mọi trường hợp.

Ví dụ 2% record là error không có nghĩa giữ error lâu sẽ tạo đúng 2% tổng chi phí. Ingestion, loại dữ liệu, index, retention cùng những đường sử dụng khác còn có vai trò.

Đánh giá bằng số liệu đại diện và mô hình của organization. Đọc chi phí cùng độ bao phủ; một con số giảm do mất thu thập không phải thành công tối ưu.

## 14. Tránh chia index theo chiều thay đổi liên tục

Không nên thiết kế một index cho mỗi request, pod hoặc ID động. Những chiều đó phù hợp hơn với thuộc tính dữ liệu được quản lý, nếu thực sự cần và được phép.

Một số dấu hiệu thiết kế cần xem lại:

- Danh mục index tăng theo mỗi rollout.
- Nhiều index có cùng retention và quyền nhưng khác một tag nhỏ.
- Không ai biết nguồn nào thuộc catch-all.
- Filter trùng hoặc chồng mà không có thứ tự ưu tiên được ghi.
- Dashboard phải chọn một danh sách index thay đổi liên tục.

Chọn nhóm chính sách ổn định, dùng tags cùng field để điều tra chi tiết. Giới hạn và khả năng tổ chức index cần được kiểm tra theo sản phẩm thực tế.

## 15. Quy trình kiểm chứng trước triển khai

### Bước 1: lập hợp đồng

Ghi mục đích, filter, thứ tự, retention, exclusion, owner và những ngữ cảnh cần giữ.

### Bước 2: kiểm tra dữ liệu sau pipeline

Chọn record đại diện và xác nhận service, env, status, source cùng những field routing thực tế.

### Bước 3: lập ma trận khớp

Với mỗi record, liệt kê mọi filter có thể khớp rồi chọn index đầu tiên theo thứ tự. Thử cả giao giữa audit, error, service và lab.

### Bước 4: kiểm tra chính sách trong index

Xác định record có bị exclusion hoặc giới hạn liên quan không. Không mặc định catch-all nhận lại phần bị loại.

### Bước 5: thử dữ liệu mới ở phạm vi nhỏ

Dùng probe theo chính sách được phép. Xác nhận index đích, khả năng tìm kiếm cùng quyền và query thực tế.

### Bước 6: kiểm tra downstream

Mở các view, dashboard và monitor quan trọng. Xác nhận chúng tìm đúng dữ liệu mới, không chỉ còn record lịch sử ở index cũ.

Không thay nhiều lớp collector, parser và routing cùng lúc nếu điều đó làm bạn không xác định được nguyên nhân khác biệt.

## 16. Thay retention hoặc thứ tự cần kế hoạch dữ liệu

Trước khi thay, xác định ảnh hưởng đến dữ liệu mới và dữ liệu đã có theo hành vi sản phẩm. Không mặc định mọi thay đổi chỉ tác động tương lai.

### Giảm retention

Có thể làm dữ liệu cũ không còn trong phạm vi tìm như trước theo cơ chế áp dụng. Cần kiểm tra hành vi cụ thể và nhu cầu điều tra còn mở trước thay đổi.

### Tăng retention

Không tự khôi phục record đã hết lưu hoặc chưa từng được index. Nếu còn một nguồn khác được giữ, việc tìm lại cần cơ chế phù hợp, không phải chỉ sửa một giá trị.

### Đổi thứ tự routing

Có thể thay index của dữ liệu mới, kéo theo retention, quyền và các query phụ thuộc. Dữ liệu lịch sử không tự chuyển sang nhóm mới chỉ vì thứ tự hiện tại thay đổi.

Ghi mốc triển khai và phạm vi. Khi cần so trước/sau, biết hai bên đang thuộc chính sách nào.

## 17. Theo dõi sau triển khai

Theo dõi:

- Tỷ lệ và khối lượng record vào từng index so với dự kiến.
- Nguồn mới hoặc thiếu field rơi vào catch-all.
- Exclusion có loại đúng tập cần giảm không.
- Người dùng có thể tìm những record được kỳ vọng.
- Monitor và dashboard vẫn có dữ liệu phù hợp.
- Mức sử dụng và khối lượng đỉnh theo cùng phạm vi đo.

Catch-all cần owner cùng cách xử lý dữ liệu chưa phân loại. Nếu nó nhận nhiều production errors, có thể routing hoặc schema đã lệch.

Một index ít dữ liệu hơn chưa chắc là tín hiệu tốt. Kiểm tra đầu vào, field chuẩn và độ bao phủ để tránh nhầm mất logs với tối ưu.

## 18. Mẫu chính sách index

```text
Tên và mục đích index:
Người hoặc nhóm phụ trách:
Nhu cầu truy vấn:
Mục tiêu retention và căn cứ nội bộ:
Lựa chọn sản phẩm đã xác nhận:

Filter trên dữ liệu sau pipeline:
Vị trí trong thứ tự:
Những filter chồng và lý do ưu tiên:
Exclusion nếu có:
Hành vi với record chưa phân loại:

Quyền đọc và quản lý:
Ngữ cảnh cần giữ để điều tra:
Archive hoặc đường khác đã cấu hình:
Ước lượng mức sử dụng:

Record mẫu và index mong đợi:
Bằng chứng dữ liệu mới:
View / monitor cần cập nhật:
Mốc thay đổi và điều kiện đánh giá lại:
```

Mẫu là tài liệu thiết kế, không phải schema API. Không đưa secret hoặc payload nhạy cảm vào record mẫu.

## 19. Bài tập thực hành tư duy

Một cấu hình đặt index `all-logs` ở đầu với filter rộng. Sau nó là `prod-errors` và `checkout-prod`. Đội vận hành muốn giữ errors lâu hơn nhưng thấy phần lớn logs vẫn theo chính sách chung. Trong `checkout-prod`, một exclusion được cho là sẽ đưa health-check logs xuống index cuối.

Hãy trả lời:

1. Vì sao các index cụ thể có thể không nhận dữ liệu dự kiến?
2. Cần thiết kế lại thứ tự và giao giữa filter như thế nào?
3. Vì sao exclusion không phải routing dự phòng?
4. Những record mẫu nào cần thử để xác nhận chính sách?
5. Giữ error lâu nhưng info ngắn có thể làm thiếu ngữ cảnh gì?
6. Nếu đổi thứ tự hôm nay, dữ liệu cũ có tự chuyển index không?
7. View, quyền và monitor cần được kiểm tra ra sao?
8. Vì sao không thể suy chi phí chỉ từ tỷ lệ error records?

Bài làm đạt yêu cầu khi xác định index đầu tiên khớp, tách exclusion và kiểm tra dữ liệu mới cùng lịch sử theo đúng phạm vi.

## 20. Tự kiểm tra

1. Nhu cầu nào nên quyết định việc nhóm dữ liệu thành index?
2. Vì sao filter phải dựa trên record sau xử lý?
3. Một record khớp nhiều index được xử lý theo ý nghĩa thứ tự nào trong mô hình thông thường?
4. Catch-all có ích và có rủi ro gì nếu đặt sai vị trí?
5. Routing, exclusion và retention khác nhau thế nào?
6. Vì sao cần giữ ngữ cảnh liên quan chứ không chỉ record lỗi?
7. Index retention khác archive ở những điều kiện sử dụng nào?
8. Giảm hoặc tăng retention có thể tác động lịch sử ra sao?
9. Những bằng chứng nào xác nhận một chính sách mới đáp ứng cả truy vấn và mức sử dụng?

Hãy trả lời bằng filter, thứ tự, một record mẫu và nhu cầu lưu cụ thể. Thiết kế index có giá trị khi người vận hành biết dữ liệu đi đâu, còn trong bao lâu và có đủ để trả lời câu hỏi điều tra khi cần.
