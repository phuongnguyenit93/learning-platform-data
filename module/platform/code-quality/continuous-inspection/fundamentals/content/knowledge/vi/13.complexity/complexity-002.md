# Độ phức tạp nhận thức và khó khăn khi đọc hiểu mã

Một đoạn mã có thể chạy đúng, có ít dòng và vẫn rất khó hiểu. Người đọc phải lần theo nhiều điều kiện lồng nhau, ghi nhớ trạng thái qua nhiều bước, giải mã biểu thức boolean dài hoặc chuyển liên tục giữa các hàm để hiểu một quyết định nghiệp vụ. Khi đó, chi phí không chỉ nằm ở việc viết mã mà còn ở việc review, kiểm thử, sửa lỗi và thay đổi mã về sau.

**Độ phức tạp nhận thức (cognitive complexity)** là một cách ước lượng mức độ khó theo dõi luồng điều khiển và hiểu cấu trúc mã. Chỉ số này bổ sung cho cyclomatic complexity: cyclomatic complexity tập trung vào số đường đi độc lập cần cân nhắc khi kiểm thử, còn cognitive complexity cố gắng phản ánh những điểm làm gián đoạn luồng đọc tự nhiên, đặc biệt là cấu trúc lồng nhau.

Trong continuous inspection, cognitive complexity có thể giúp nhận diện hàm cần được review hoặc tái cấu trúc. Tuy nhiên, đây là tín hiệu hỗ trợ, không phải phép đo chính xác toàn bộ tải nhận thức của con người. Tên gọi, chất lượng abstraction, kiến thức miền nghiệp vụ, quy ước dự án và ngữ cảnh gọi hàm cũng ảnh hưởng lớn tới khả năng đọc hiểu.

## 1. Cognitive complexity đo điều gì?

Khi đọc mã tuyến tính, người đọc có thể theo dõi các câu lệnh từ trên xuống dưới. Mỗi khi gặp nhánh điều kiện, vòng lặp, xử lý ngoại lệ hoặc luồng điều khiển khác thường, người đọc phải dừng lại để xác định trường hợp nào đang được xử lý. Nếu các cấu trúc đó lồng nhau, người đọc còn phải ghi nhớ những điều kiện bao quanh để hiểu ý nghĩa của nhánh hiện tại.

Cognitive complexity cố gắng mô tả các gián đoạn này. Những yếu tố thường làm chỉ số tăng gồm:

- Điểm rẽ nhánh trong luồng điều khiển, chẳng hạn if, else, switch, vòng lặp và catch.
- Mức lồng nhau của các cấu trúc điều khiển; nhánh càng nằm sâu trong nhiều lớp điều kiện thì càng khó theo dõi.
- Các chuỗi toán tử logic có sự thay đổi giữa AND và OR, tùy cách công cụ nhận diện.
- Những lệnh làm thay đổi luồng đọc thông thường như break, continue, goto hoặc đệ quy trong một số mô hình đo.

Chi tiết và cách tính chính xác phụ thuộc công cụ. Một số công cụ công bố thuật toán riêng, ví dụ cách cộng điểm cho cấu trúc điều khiển và mức lồng. Vì vậy, cần đọc tài liệu của scanner đang dùng trước khi so sánh điểm số hoặc đặt ngưỡng.

### Cognitive complexity không phải là gì?

- Không phải số dòng mã.
- Không phải số lượng hàm hoặc class.
- Không phải xác suất xuất hiện bug.
- Không phải số test cần viết.
- Không phải đánh giá tuyệt đối rằng một hàm vượt ngưỡng là mã xấu.
- Không đo đầy đủ độ khó của thuật toán, kiến thức miền nghiệp vụ hay chất lượng tên gọi.

Một hàm có cognitive complexity thấp vẫn có thể khó hiểu nếu tên biến mơ hồ, abstraction che giấu hành vi hoặc thuật toán dùng nhiều khái niệm chuyên môn không được giải thích. Ngược lại, một hàm có điểm cao có thể diễn đạt một quy tắc nghiệp vụ phức tạp nhưng được đặt tên và cấu trúc rất rõ. Hãy xem metric cùng code review.

## 2. Phân biệt cognitive complexity và cyclomatic complexity

Hai chỉ số có liên quan tới cấu trúc điều khiển nhưng trả lời những câu hỏi khác nhau.

| Khía cạnh | Cyclomatic complexity | Cognitive complexity |
| --- | --- | --- |
| Trọng tâm | Số đường đi độc lập trong đồ thị điều khiển. | Mức gián đoạn luồng đọc và độ khó theo dõi cấu trúc. |
| Mục đích sử dụng | Hỗ trợ ước lượng số đường đi cần kiểm thử và nhận diện hàm có nhiều nhánh. | Nhận diện mã có cấu trúc khó đọc, đặc biệt do lồng điều kiện và luồng điều khiển phức tạp. |
| Nhánh điều kiện | Thường làm tăng số đường đi. | Làm tăng điểm theo quy tắc của công cụ; lồng sâu thường tăng thêm tải nhận thức. |
| Cấu trúc lồng nhau | Có thể không thể hiện đầy đủ mức khó đọc do độ sâu lồng. | Độ sâu lồng thường được tính thêm. |
| Lời gọi hàm | Không tự động làm tăng số đường đi của hàm đang xét. | Thường không cộng điểm chỉ vì có lời gọi hàm; abstraction tốt có thể giúp người đọc hiểu ở mức cao hơn. |
| Cách diễn giải | Hữu ích cho cấu trúc kiểm thử. | Hữu ích cho review khả năng đọc hiểu và bảo trì. |

Ví dụ, một hàm có nhiều nhánh if đặt liên tiếp có thể có cyclomatic complexity cao nhưng người đọc vẫn theo dõi được vì mỗi điều kiện độc lập. Một hàm có ít nhánh nhưng lồng nhiều tầng có thể có cyclomatic complexity không quá cao mà vẫn khó đọc do phải ghi nhớ nhiều điều kiện bao quanh.

Không nên thay thế hoàn toàn một chỉ số bằng chỉ số còn lại. Có thể dùng cả hai để nhìn hai khía cạnh: độ phức tạp của đường kiểm thử và độ khó theo dõi mã.

## 3. Những yếu tố làm tăng tải nhận thức

### 3.1. Điều kiện lồng nhau

Mỗi tầng lồng buộc người đọc giữ thêm ngữ cảnh. Khi một nhánh nằm trong nhiều điều kiện, cần hiểu tất cả điều kiện phía trên trước khi biết đoạn mã hiện tại được chạy khi nào.

Ví dụ:

~~~java
if (customer != null) {
    if (customer.isActive()) {
        if (customer.hasCredit()) {
            if (order != null && order.isValid()) {
                approve(order);
            }
        }
    }
}
~~~

Để hiểu approve(order) được gọi khi nào, người đọc phải giữ nhiều điều kiện cùng lúc. Các guard clause có thể làm luồng chính phẳng hơn:

~~~java
if (customer == null) return;
if (!customer.isActive()) return;
if (!customer.hasCredit()) return;
if (order == null || !order.isValid()) return;

approve(order);
~~~

Hai đoạn mã minh họa cùng một hướng điều kiện, nhưng phiên bản thứ hai đưa các trường hợp không hợp lệ ra sớm. Người đọc có thể nhìn thấy điều kiện để tiếp tục xử lý ngay tại đầu hàm.

Guard clause không phải lúc nào cũng phù hợp. Nếu mỗi nhánh cần cleanup, logging hoặc chuyển trạng thái khác nhau, việc return sớm có thể làm phân tán logic. Hãy bảo đảm tài nguyên được giải phóng và mọi hậu điều kiện vẫn đúng.

### 3.2. Biểu thức boolean dài

Một điều kiện chứa nhiều toán tử AND/OR, phủ định và lời gọi hàm có thể khó đọc, đặc biệt khi thiếu dấu ngoặc hoặc tên biến mô tả ý nghĩa.

~~~java
if (user != null && user.isEnabled() && (isAdmin(user) || (hasRole(user, "EDITOR") && !isSuspended(user)))) {
    publish();
}
~~~

Có thể đặt tên cho quy tắc nghiệp vụ:

~~~java
boolean canPublish =
    user != null
    && user.isEnabled()
    && (isAdmin(user) || hasEditorRole(user))
    && !isSuspended(user);

if (canPublish) {
    publish();
}
~~~

Việc tách điều kiện chỉ có ích khi tên mới diễn đạt đúng ý nghĩa và không che giấu side effect. Nếu isAdmin, hasEditorRole hoặc isSuspended có thể thay đổi trạng thái, gọi mạng hay truy cập dữ liệu, người đọc vẫn cần biết điều đó. Predicate nên có hành vi dễ dự đoán và tên rõ ràng.

### 3.3. Nhiều nhánh và nhiều trường hợp ngoại lệ

Một hàm xử lý nhiều trạng thái có thể chứa nhiều if/else, switch, catch hoặc các trường hợp đặc biệt. Nếu các nhánh đó tương tác với nhau, người đọc phải ghi nhớ điều kiện trước đó và tác động của từng nhánh lên trạng thái.

Thay vì để một hàm vừa xác thực đầu vào, vừa tính toán, vừa ghi dữ liệu, vừa gửi thông báo, hãy xem có thể chia theo trách nhiệm nghiệp vụ rõ ràng không. Mỗi hàm nhỏ nên có tên mô tả một hành động hoặc quyết định có ý nghĩa.

### 3.4. Thay đổi luồng điều khiển đột ngột

break, continue, return giữa vòng lặp, nhãn nhảy hoặc đệ quy có thể làm người đọc phải tìm điểm tiếp tục và điều kiện dừng. Các cấu trúc này không mặc nhiên sai; chúng trở nên khó hiểu khi được dùng nhiều hoặc không có tên và cấu trúc giúp người đọc dự đoán hành vi.

Ví dụ, nhiều continue trong một vòng lặp có thể che giấu các điều kiện loại bỏ bản ghi. Có thể cải thiện bằng cách tách predicate lọc hoặc dùng cấu trúc xử lý rõ ràng hơn, miễn là thứ tự xử lý và side effect được giữ nguyên.

### 3.5. Trạng thái thay đổi qua nhiều bước

Một hàm có thể có ít nhánh nhưng vẫn khó hiểu nếu biến trạng thái bị cập nhật nhiều lần, giá trị phụ thuộc thứ tự gọi hoặc một cờ boolean đại diện cho nhiều ý nghĩa. Người đọc phải ghi nhớ lịch sử thay đổi để biết trạng thái hiện tại.

Hãy ưu tiên biến bất biến khi phù hợp, biểu diễn trạng thái bằng kiểu rõ ràng và giảm số nơi có thể cập nhật cùng một giá trị. Với quy trình nhiều trạng thái, mô hình hóa các trạng thái và chuyển tiếp có thể dễ hiểu hơn một nhóm boolean rời rạc.

## 4. Ví dụ đối chiếu: cùng hành vi, khác độ dễ đọc

Giả sử hệ thống tính phí giao hàng theo trạng thái khách hàng, khu vực và trọng lượng đơn hàng.

### Phiên bản lồng nhiều điều kiện

~~~java
Money shippingFee(Order order, Customer customer) {
    if (order != null) {
        if (customer != null) {
            if (customer.isActive()) {
                if (order.getWeight() <= 5) {
                    if (customer.isPremium()) {
                        return Money.zero();
                    } else {
                        if (order.isRemoteArea()) {
                            return Money.of(8);
                        } else {
                            return Money.of(4);
                        }
                    }
                } else {
                    if (order.isRemoteArea()) {
                        return Money.of(15);
                    } else {
                        return Money.of(10);
                    }
                }
            }
        }
    }
    return Money.of(20);
}
~~~

Người đọc phải theo dõi nhiều tầng điều kiện để biết trường hợp nào trả về mức phí nào. Mã cũng lặp lại điều kiện khu vực xa và có nhiều điểm return nằm sâu.

### Phiên bản làm rõ luồng chính

~~~java
Money shippingFee(Order order, Customer customer) {
    if (order == null || customer == null || !customer.isActive()) {
        return Money.of(20);
    }

    if (customer.isPremium() && order.getWeight() <= 5) {
        return Money.zero();
    }

    return standardShippingFee(order);
}

Money standardShippingFee(Order order) {
    if (order.isRemoteArea()) {
        return order.getWeight() <= 5
            ? Money.of(8)
            : Money.of(15);
    }

    return order.getWeight() <= 5
        ? Money.of(4)
        : Money.of(10);
}
~~~

Phiên bản thứ hai đưa điều kiện không hợp lệ lên đầu, đặt tên cho phần tính phí tiêu chuẩn và làm rõ trường hợp miễn phí. Nó giảm độ sâu lồng nhau và gom logic theo ý nghĩa nghiệp vụ.

Đây là ví dụ minh họa cấu trúc. Trước khi áp dụng refactor trong dự án, cần xác nhận các trường hợp null, khách hàng không hoạt động, trọng lượng biên và khu vực xa có đúng chính sách hiện hành hay không. Không dùng việc giảm điểm complexity làm lý do thay đổi kết quả nghiệp vụ.

## 5. Cách đọc một finding cognitive complexity

Scanner thường gắn finding với hàm hoặc method có điểm cognitive complexity vượt ngưỡng cấu hình. Khi nhận cảnh báo, đừng chỉ nhìn con số. Hãy xem cấu trúc nào đóng góp nhiều nhất và vì sao người đọc phải giữ nhiều ngữ cảnh.

Một quy trình xem xét:

1. Mở đúng revision và method được đánh dấu.
2. Xem định nghĩa metric và ngưỡng của scanner đang sử dụng.
3. Xác định các điểm làm tăng điểm: nhánh, vòng lặp, catch, chuỗi logic hoặc độ sâu lồng.
4. Đọc tên hàm, tên biến, cấu trúc dữ liệu và lời gọi liên quan để hiểu ý nghĩa nghiệp vụ.
5. Xác định liệu độ phức tạp đến từ logic thật sự cần thiết hay từ cách tổ chức mã.
6. Chọn thay đổi nhỏ giúp luồng đọc rõ hơn và giữ hành vi.
7. Chạy test hồi quy và phân tích lại để xác nhận cả hành vi lẫn metric.

Nếu method có nhiều nhánh nghiệp vụ hợp lệ, việc tách theo các khái niệm tên rõ ràng có thể giúp. Nếu method chỉ dài do một biểu thức boolean, đặt tên cho predicate có thể đủ. Nếu cấu trúc lặp và nhánh biểu diễn một quy trình nhiều trạng thái, có thể cân nhắc mô hình hóa state transition.

### Không nên chỉ nhìn ngưỡng

Ngưỡng cognitive complexity là quy ước của dự án hoặc rule mặc định của công cụ, không phải ranh giới phổ quát giữa mã tốt và mã xấu. Một method ở dưới ngưỡng vẫn có thể khó hiểu; một method vượt ngưỡng đôi chút có thể là cách biểu diễn rõ nhất cho một quy tắc nghiệp vụ.

Hãy ưu tiên finding có độ sâu lồng lớn, nhiều trạng thái tương tác, nhiều side effect hoặc nằm trong khu vực thường xuyên thay đổi. Chỉ số hỗ trợ lựa chọn nơi review, còn quyết định refactor dựa trên ngữ cảnh.

## 6. Kỹ thuật giảm tải nhận thức khi refactor

### 6.1. Dùng guard clause cho điều kiện loại trừ

Đưa trường hợp không hợp lệ hoặc không cần xử lý ra đầu hàm giúp phần luồng chính ít bị lồng. Điều này đặc biệt hữu ích khi nhiều điều kiện chỉ nhằm dừng sớm.

Trước khi dùng, kiểm tra thứ tự đánh giá và side effect. Nếu điều kiện sau phụ thuộc vào điều kiện trước để tránh null hoặc tránh gọi dịch vụ, hãy giữ thứ tự đó.

### 6.2. Tách hàm theo ý nghĩa, không theo số dòng

Một hàm nhỏ có tên tốt có thể che giấu chi tiết triển khai không cần thiết ở cấp gọi. Hãy tách theo một quyết định, quy tắc hoặc hành động có ý nghĩa nghiệp vụ.

Tên hàm nên trả lời “đang quyết định điều gì?” hoặc “đang thực hiện hành động nào?”. Tránh tên chung như processPart, handleData hoặc doCheck nếu không cho biết mục đích.

Không tách hàm chỉ để giảm điểm. Nếu người đọc phải nhảy qua quá nhiều hàm một dòng có tên mơ hồ, tổng tải nhận thức có thể tăng.

### 6.3. Đặt tên cho điều kiện và khái niệm

Biểu thức dài có thể được đặt thành predicate hoặc biến boolean với tên mô tả quy tắc. Tên nên dùng ngôn ngữ của miền nghiệp vụ, ví dụ canRefund, isEligibleForDiscount hoặc requiresManualReview.

Không đặt tên chỉ lặp lại cú pháp như condition1 hay checkResult. Một tên tốt giúp người đọc hiểu ý nghĩa mà không phải giải mã lại biểu thức.

### 6.4. Giảm trạng thái có thể thay đổi

Hạn chế biến bị cập nhật ở nhiều nhánh. Dùng giá trị trả về rõ ràng, kiểu dữ liệu biểu diễn trạng thái và các hàm ít side effect khi phù hợp. Nếu trạng thái là một phần của quy trình nghiệp vụ, hãy thể hiện các trạng thái hợp lệ và chuyển tiếp thay vì dùng nhiều cờ không liên hệ rõ ràng.

### 6.5. Làm rõ điều kiện và thứ tự xử lý

Tách biểu thức phức tạp thành các bước có tên. Sử dụng ngoặc khi kết hợp AND/OR để thể hiện ý định. Với switch hoặc chuỗi if/else dài, nhóm các trường hợp theo quy tắc chung và xử lý trường hợp mặc định rõ ràng.

### 6.6. Dùng abstraction đúng mức

Abstraction tốt giúp người đọc hiểu ở cấp cao trước khi cần xem chi tiết. Tuy nhiên, abstraction quá mức có thể tạo ra nhiều lớp gián tiếp, interface không cần thiết hoặc tên gọi không phản ánh hành vi.

Trước khi trích xuất abstraction, hãy hỏi:

- Có một khái niệm nghiệp vụ hoặc trách nhiệm độc lập không?
- Các phần được gom có cùng lý do thay đổi không?
- Tên abstraction có diễn đạt được hành vi không?
- Người đọc có phải lần qua quá nhiều tầng để hiểu luồng không?
- Abstraction có che side effect hoặc lỗi có thể xảy ra không?

## 7. Cognitive complexity trong review và continuous inspection

Trong quy trình continuous inspection, cognitive complexity thường được tính cho method hoặc function và hiển thị như một code smell hoặc metric. Nhóm có thể dùng nó để:

- Phát hiện hàm mới có cấu trúc khó theo dõi.
- Ưu tiên review những đoạn mã lồng sâu hoặc nhiều luồng xử lý.
- Theo dõi xu hướng complexity theo module.
- Đưa điều kiện cho mã mới vào quality gate.
- Xác định khu vực legacy cần cải thiện theo kế hoạch.

### 7.1. Dùng trên mã mới

Đối với pull request, nên tập trung vào function mới hoặc phần thay đổi theo cách công cụ hỗ trợ. Nếu một hàm mới vượt ngưỡng, reviewer có thể yêu cầu làm rõ điều kiện, tách trách nhiệm hoặc bổ sung test cho các nhánh.

Không nên chặn pull request chỉ vì một con số nếu nhóm chưa thống nhất cách tính, ngưỡng và ngoại lệ. Chạy thử trên mã đại diện, xem false positive và xác định mức ngưỡng phù hợp trước khi biến thành required check.

### 7.2. Dùng trên mã cũ

Codebase lâu năm có thể có nhiều hàm phức tạp. Không nhất thiết sửa toàn bộ trước khi tiếp tục phát triển. Hãy lập backlog theo module, mức độ ảnh hưởng, tần suất thay đổi và khả năng kiểm thử. Khi chạm tới một hàm cũ, cân nhắc cải thiện phần liên quan nếu phạm vi an toàn.

### 7.3. Theo dõi xu hướng

Để so sánh theo thời gian, cần giữ cùng định nghĩa metric, scanner version, source scope và baseline. Có thể theo dõi:

- Số hàm vượt ngưỡng.
- Phân vị cao của cognitive complexity theo module.
- Finding mới trong pull request.
- Số finding được xử lý.
- Các module có tần suất thay đổi và bug cao.

Nếu nâng scanner hoặc thay đổi rule, số liệu có thể thay đổi dù source không đổi. Ghi nhận điểm chuyển đổi và tránh diễn giải chênh lệch đó như tiến bộ hoặc suy giảm chất lượng thuần túy.

## 8. Mối liên hệ với kiểm thử

Cognitive complexity không trực tiếp cho biết số test cần viết. Tuy nhiên, cấu trúc điều khiển phức tạp thường tạo ra nhiều tình huống cần xác minh và làm test khó tổ chức.

Cyclomatic complexity thường liên quan trực tiếp hơn tới số đường đi độc lập cần cân nhắc khi kiểm thử. Cognitive complexity giúp nhận diện việc các đường đi đó có khó theo dõi và hiểu hay không.

Khi refactor một hàm phức tạp:

1. Đọc test hiện có và xác định các hành vi được bảo vệ.
2. Bổ sung test cho trường hợp biên hoặc nhánh quan trọng còn thiếu.
3. Refactor theo bước nhỏ, không đổi kết quả quan sát được.
4. Chạy lại test sau mỗi thay đổi có ý nghĩa.
5. Kiểm tra coverage và complexity trên cùng phạm vi.

Coverage cao không chứng minh logic đã được xác minh đúng. Test cần có assertion phản ánh kết quả nghiệp vụ, lỗi và side effect quan trọng.

## 9. Ví dụ: xử lý trạng thái đơn hàng

Một hàm xử lý đơn hàng có thể phải kiểm tra trạng thái hiện tại, quyền người gọi, tình trạng thanh toán, hàng tồn kho và yêu cầu giao hàng. Nếu tất cả được đặt trong một method với nhiều tầng if/else, người đọc phải nhớ nhiều điều kiện cùng lúc.

Một hướng tổ chức có thể là:

~~~text
processOrder(order, actor)
    |
    +--> validateRequest(order)
    |
    +--> authorize(actor, order)
    |
    +--> evaluateOrderState(order)
    |
    +--> reserveInventory(order)
    |
    +--> confirmPayment(order)
    |
    +--> scheduleDelivery(order)
~~~

Mỗi bước đại diện cho một trách nhiệm có tên. Hàm điều phối cho thấy trình tự nghiệp vụ; các hàm con chứa chi tiết điều kiện của từng phần.

Tuy nhiên, cần xác định rõ các bước có được phép chạy lại không, thao tác nào có side effect, cách rollback khi thanh toán thất bại và trạng thái đơn hàng sau mỗi lỗi. Tách hàm không tự giải quyết tính nhất quán giao dịch. Nếu quy trình có nhiều trạng thái và chuyển tiếp, có thể mô hình hóa bằng state machine để làm rõ trạng thái hợp lệ và sự kiện chuyển trạng thái.

## 10. Những sai lầm khi giảm cognitive complexity

**Chia nhỏ hàm chỉ để giảm điểm:** nhiều hàm nhỏ nhưng tên không rõ làm người đọc phải chuyển ngữ cảnh liên tục. Hãy tách theo ý nghĩa và trách nhiệm.

**Đổi cấu trúc mà không giữ hành vi:** guard clause hoặc thay đổi thứ tự điều kiện có thể làm side effect chạy khác. Hãy kiểm tra thứ tự đánh giá và test hồi quy.

**Dồn mọi điều kiện vào một boolean dài:** điểm lồng có thể giảm nhưng biểu thức vẫn khó hiểu. Hãy đặt tên predicate và chia theo khái niệm nghiệp vụ.

**Dùng polymorphism hoặc abstraction quá mức:** nhiều lớp gián tiếp có thể khiến luồng thực thi khó lần theo. Chỉ tạo abstraction khi có ranh giới trách nhiệm thực sự.

**Tối ưu theo ngưỡng của scanner:** một hàm ngay dưới ngưỡng không tự động dễ đọc. Hãy xem cấu trúc, tên gọi, side effect và người bảo trì.

**Nhầm cognitive complexity với cyclomatic complexity:** hai chỉ số có mục tiêu khác nhau. Dùng đúng metric cho câu hỏi cần trả lời.

**Bỏ qua trạng thái và side effect:** một hàm ít nhánh vẫn có thể khó hiểu nếu thay đổi nhiều trạng thái. Xem toàn bộ vòng đời dữ liệu và tương tác.

**Không có test trước khi refactor:** thay đổi cấu trúc có thể vô tình thay đổi hành vi. Tạo bằng chứng kiểm thử trước và trong quá trình sửa.

## 11. Checklist review độ phức tạp nhận thức

- [ ] Có thể hiểu mục đích hàm từ tên và chữ ký không?
- [ ] Các điều kiện lồng nhau có thể được làm phẳng bằng guard clause an toàn không?
- [ ] Biểu thức boolean có thể đặt tên hoặc chia thành predicate rõ nghĩa không?
- [ ] Có nhiều trách nhiệm nghiệp vụ không liên quan trong cùng một hàm không?
- [ ] Người đọc có phải ghi nhớ quá nhiều trạng thái thay đổi không?
- [ ] Các break, continue, return hoặc nhánh ngoại lệ có làm luồng khó theo dõi không?
- [ ] Lời gọi hàm và abstraction có tên rõ, side effect dễ dự đoán không?
- [ ] Có thể nhóm các trường hợp theo quy tắc nghiệp vụ mà không tạo thêm tầng gián tiếp không?
- [ ] Test hiện tại có bảo vệ hành vi và các trường hợp biên trước khi refactor không?
- [ ] Cognitive complexity và cyclomatic complexity có được diễn giải đúng mục đích không?
- [ ] Ngưỡng và phiên bản rule của scanner có được ghi nhận khi dùng trong CI không?
- [ ] Finding được xử lý dựa trên ngữ cảnh thay vì chỉ tối ưu điểm số không?

Độ phức tạp nhận thức giúp nhóm nhìn thấy những cấu trúc có thể làm người đọc mất nhiều công sức để hiểu luồng xử lý. Khi kết hợp metric với review, tên gọi có ý nghĩa, test hồi quy và hiểu biết nghiệp vụ, nhóm có thể chọn đúng nơi cần refactor, giữ mã mới dễ đọc và giảm dần chi phí bảo trì của codebase.
