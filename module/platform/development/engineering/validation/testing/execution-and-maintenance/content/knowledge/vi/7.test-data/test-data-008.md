# Đảm bảo dữ liệu đủ dùng khi test chạy song song hoặc chạy lại

Một test suite có thể chạy ổn định khi thực thi tuần tự trên máy cá nhân nhưng phát sinh lỗi khi CI chia test thành nhiều worker hoặc retry một job thất bại. Nguyên nhân thường không nằm ở assertion mà ở dữ liệu: hai test cùng sửa một bản ghi, dữ liệu đã bị lần chạy trước thay đổi, fixture tạo dữ liệu không đầy đủ, hoặc cleanup xóa tài nguyên mà worker khác đang sử dụng.

Đảm bảo dữ liệu đủ dùng nghĩa là mỗi test có đúng dữ liệu và trạng thái cần thiết để kiểm tra mục tiêu của nó, có thể thực thi đồng thời với test khác khi được phép, và có thể chạy lại trong điều kiện tương đương. Nhóm cần quản lý dữ liệu theo **quyền sở hữu, phạm vi sử dụng, vòng đời và khả năng tái tạo**. Dữ liệu phải được chuẩn bị có kiểm soát trước khi test bắt đầu và được dọn dẹp theo phạm vi mà test thực sự sở hữu.

## 1. Thế nào là dữ liệu đủ dùng?

Một bộ dữ liệu kiểm thử đủ dùng không chỉ có đủ số lượng bản ghi. Nó cần đáp ứng các điều kiện sau:

- **Đầy đủ:** có các thực thể, quan hệ, trạng thái và quyền cần thiết cho test case.
- **Đúng trạng thái:** dữ liệu ở trạng thái đầu vào mà test mong đợi, chẳng hạn đơn hàng `PENDING` hoặc tài khoản đã xác minh.
- **Độc lập:** test có thể tạo hoặc nhận dữ liệu riêng, không phụ thuộc vào test khác đã chạy trước.
- **Có thể tái tạo:** cùng một fixture hoặc seed version tạo ra trạng thái tương đương khi chạy lại.
- **An toàn khi chạy đồng thời:** các test không ghi đè, xóa hoặc khóa dữ liệu của nhau ngoài chủ đích.
- **Có thể truy vết:** biết dữ liệu do test run, worker hoặc test case nào tạo ra.
- **Có thể dọn dẹp:** xác định được tài nguyên nào cần giữ lại để điều tra và tài nguyên nào có thể xóa an toàn.

Ví dụ, test thanh toán cần một khách hàng hợp lệ, một đơn hàng có mặt hàng đang bán, số tiền có thể thanh toán và phương thức thanh toán được hỗ trợ. Nếu chỉ tạo một đơn hàng rỗng hoặc dùng lại đơn hàng mà test trước đã thanh toán, dữ liệu không đáp ứng tiền điều kiện. Nếu hai worker cùng thanh toán một đơn hàng, kết quả có thể phụ thuộc vào worker nào cập nhật trạng thái trước.

## 2. Phân loại dữ liệu theo phạm vi và quyền sở hữu

Trước khi thiết kế fixture, hãy phân biệt dữ liệu nền với dữ liệu có thể thay đổi. Phân loại này quyết định dữ liệu nào có thể dùng chung và dữ liệu nào cần được cấp riêng.

| Loại dữ liệu | Đặc điểm | Cách sử dụng phù hợp |
|---|---|---|
| Reference data | Danh mục hoặc mã chuẩn ít thay đổi, ví dụ quốc gia, loại tiền tệ, mã trạng thái | Có thể dùng chung nếu chỉ đọc và được version hóa |
| Seed data | Dữ liệu nền được nạp khi khởi tạo môi trường | Dùng cho nhiều test khi không bị thay đổi ngoài kế hoạch |
| Per-test fixture | Dữ liệu tạo riêng cho một test case | Phù hợp với dữ liệu mutable hoặc trạng thái nghiệp vụ cần kiểm soát |
| Per-worker dataset | Một tập dữ liệu dành cho một worker hoặc shard | Giảm tranh chấp khi nhiều test trong cùng worker dùng chung tài nguyên |
| Per-run namespace | Không gian dữ liệu gắn với một Test Run ID | Cô lập dữ liệu giữa các lần chạy song song |
| Snapshot | Bản sao trạng thái tại một thời điểm | Khởi tạo nhanh môi trường hoặc tái lập một lỗi đã biết |
| External test resource | Tài khoản sandbox, mailbox, bucket hoặc tài nguyên do hệ thống khác quản lý | Cần định danh, giới hạn quyền và quy trình dọn dẹp riêng |

Mỗi bản ghi hoặc tài nguyên mutable nên có một chủ sở hữu rõ ràng. Chủ sở hữu có thể là test case, fixture, worker hoặc test run. Cleanup chỉ được xóa tài nguyên mà chủ sở hữu đó có quyền quản lý. Dữ liệu nền dùng chung nên được bảo vệ bằng quyền chỉ đọc nếu test không cần thay đổi.

### 2.1. Xác định hợp đồng dữ liệu cho test

Với mỗi test case, ghi rõ dữ liệu đầu vào tối thiểu và trạng thái cần thiết. Một hợp đồng dữ liệu có thể gồm:

- ID của thực thể và các quan hệ bắt buộc.
- Các trường bắt buộc, giá trị hợp lệ và ràng buộc nghiệp vụ.
- Trạng thái ban đầu và những chuyển đổi mà test sẽ thực hiện.
- Vai trò, quyền hoặc chủ thể sở hữu dữ liệu.
- Số lượng bản ghi hoặc kích thước dữ liệu cần thiết.
- Phạm vi duy nhất, chẳng hạn duy nhất toàn hệ thống, trong tenant hay trong một lần chạy.
- Nguồn dữ liệu, fixture/seed version và cách tạo lại.
- Điều kiện kết thúc và cách cleanup.

Ví dụ, test hủy đơn hàng cần một đơn hàng đang ở trạng thái có thể hủy, thuộc khách hàng mà test có quyền truy cập, chưa được thanh toán và chưa bị một test khác xử lý. Ghi các điều kiện này giúp fixture tạo đúng dữ liệu và giúp người điều tra phân biệt lỗi setup với lỗi chức năng.

### 2.2. Đủ dữ liệu theo mục tiêu kiểm thử

Không nên tạo một bộ dữ liệu quá lớn cho mọi test. Chỉ tạo số lượng và độ phức tạp cần thiết cho mục tiêu. Test kiểm tra một quy tắc tính giá có thể chỉ cần vài mặt hàng được chọn có chủ đích; test tải hoặc phân trang lại cần volume lớn và phân bố dữ liệu gần với tình huống thực tế.

Với test dữ liệu lớn, cần ghi số lượng bản ghi, kích thước payload, phân bố giá trị và cách sinh dữ liệu. Nếu test chỉ yêu cầu kiểm tra phân trang, cần đủ bản ghi để vượt qua ranh giới trang; nếu kiểm tra giới hạn dung lượng, cần dữ liệu đủ gần hoặc vượt ngưỡng đã xác định. Dữ liệu phải tạo ra đúng điều kiện mà test cần xác minh.

## 3. Cô lập dữ liệu khi chạy song song

Chạy song song giúp rút ngắn thời gian nhưng làm lộ các giả định về trạng thái dùng chung. Nếu nhiều test cùng ghi vào một tài nguyên, thứ tự hoàn tất có thể thay đổi và kết quả trở nên không ổn định.

### 3.1. Dùng namespace riêng cho mỗi lần chạy

Tạo một namespace từ Test Run ID hoặc một mã ngẫu nhiên duy nhất, sau đó dùng namespace đó trong khóa dữ liệu, tên file, queue, bucket prefix hoặc tenant thử nghiệm. Ví dụ:

```text
test_run_id = tr-6d5f9f72
namespace   = qa-tr-6d5f9f72
email       = user+qa-tr-6d5f9f72-<case-id>@example.test
object_key  = qa-tr-6d5f9f72/<worker-id>/<file-name>
queue       = qa-tr-6d5f9f72-orders
```

Các giá trị chỉ minh họa quy ước đặt tên. Không đưa email thật, tên khách hàng hoặc dữ liệu cá nhân vào namespace. Nếu hệ thống có giới hạn độ dài hoặc ký tự của khóa, cần chuẩn hóa ID trước khi sử dụng.

Namespace cấp test run giúp tách dữ liệu giữa hai chiến dịch. Khi nhiều worker trong cùng run vẫn có thể thay đổi cùng dữ liệu, cần thêm phạm vi worker hoặc test case.

### 3.2. Cấp dữ liệu riêng cho test hoặc worker

Có ba mức cô lập thường dùng:

1. **Per-test:** mỗi test nhận bản ghi hoặc tài nguyên riêng. Đây là lựa chọn tốt khi test thay đổi trạng thái nghiệp vụ.
2. **Per-worker:** một worker có dataset hoặc schema riêng, các test trong worker dùng lại theo quy ước tuần tự. Cách này giảm chi phí tạo dữ liệu nhưng không cho phép các test trong cùng worker sửa cùng tài nguyên đồng thời.
3. **Per-run:** toàn bộ worker trong một test run dùng chung một môi trường hoặc dataset nền chỉ đọc, còn dữ liệu mutable được phân vùng riêng.

Chọn mức cô lập dựa trên cách runner thực thi và bản chất dữ liệu. Nếu runner có thể chạy nhiều test đồng thời trong cùng worker, per-worker có thể chưa đủ; khi đó cần per-test hoặc cơ chế khóa cho tài nguyên độc quyền.

### 3.3. Tạo khóa duy nhất có thể truy vết

Không nên dựa vào tên cố định như `test-user-1` hoặc `order-001` trong môi trường dùng chung. Dùng UUID, Test Run ID kết hợp worker/test ID hoặc bộ cấp phát ID riêng. Khóa phải đáp ứng ràng buộc duy nhất của hệ thống, đồng thời không làm lộ dữ liệu nhạy cảm.

Ví dụ với Python:

```python
from uuid import uuid4

def unique_test_key(test_run_id: str, worker_id: str, case_id: str) -> str:
    suffix = uuid4().hex[:12]
    return f"{test_run_id}-{worker_id}-{case_id}-{suffix}"
```

UUID giúp tránh va chạm, còn các thành phần run/worker/case giúp truy vết. Nếu cần tái tạo chính xác cùng một ID trong một lần retry, hãy lưu ID hoặc dùng khóa idempotency ổn định theo attempt policy; không tạo lại ngẫu nhiên rồi kỳ vọng hệ thống nhận diện đó là cùng một tài nguyên.

### 3.4. Dữ liệu chỉ đọc và tài nguyên độc quyền

Dữ liệu reference có thể được nhiều test đọc đồng thời nếu được bảo vệ khỏi thay đổi. Nếu một test cần thay đổi dữ liệu nền, hãy tạo bản sao riêng hoặc dùng fixture mutable.

Một số tài nguyên không dễ nhân bản, ví dụ thiết bị vật lý, mailbox có giới hạn, tài khoản sandbox bị giới hạn số phiên hoặc một tenant có quota thấp. Với các tài nguyên đó, dùng pool hoặc lease có thời hạn, lock có phạm vi rõ ràng và giải phóng khi test kết thúc. Lock cần có timeout và cơ chế thu hồi khi worker chết để tránh giữ tài nguyên vô hạn.

Chỉ tuần tự hóa những test thật sự tranh chấp tài nguyên. Không nên tuần tự hóa toàn bộ suite để che giấu dữ liệu dùng chung chưa được thiết kế đúng.

## 4. Thiết kế setup có thể chạy lại an toàn

Setup được gọi lặp lại khi CI retry, người vận hành chạy lại test hoặc job bị khởi động lại sau sự cố. Vì vậy, setup nên idempotent: thực hiện lại không tạo trạng thái sai, bản ghi trùng hoặc tác dụng phụ không mong muốn.

### 4.1. Idempotency trong tạo dữ liệu

Một thao tác tạo dữ liệu idempotent có thể nhận diện tài nguyên thuộc lần chạy và xử lý trạng thái đã tồn tại theo quy ước. Có thể dùng idempotency key hoặc khóa nghiệp vụ duy nhất. Tuy nhiên, không nên dùng `upsert` một cách máy móc: cập nhật bản ghi đã tồn tại có thể ghi đè trạng thái mà test khác đang dùng.

Ví dụ về nguyên tắc:

- Nếu dữ liệu thuộc một attempt mới, tạo tài nguyên mới với khóa mới.
- Nếu đang khôi phục cùng attempt sau lỗi hạ tầng, tra cứu bằng idempotency key đã lưu để tránh tạo bản ghi trùng.
- Nếu tài nguyên đã tồn tại nhưng trạng thái không đúng, kiểm tra quyền sở hữu và quyết định reset có kiểm soát hoặc đánh dấu setup thất bại.
- Không sửa dữ liệu reference dùng chung để làm setup của một test thuận tiện hơn.

### 4.2. Tách setup khỏi hành vi đang được kiểm tra

Fixture nên tạo điều kiện đầu vào mà test cần, nhưng không được thực hiện luôn hành vi mà test có nhiệm vụ xác minh. Ví dụ, test xác minh đăng ký tài khoản phải đi qua luồng đăng ký; test kiểm tra thanh toán có thể tạo sẵn khách hàng và đơn hàng bằng API hỗ trợ hoặc factory.

Nếu setup gọi trực tiếp database để tạo dữ liệu, cần bảo đảm cách đó không bỏ qua điều kiện mà test muốn kiểm tra. Test xác minh migration không nên dùng fixture tự tạo schema đích bằng một đường khác; test xác minh phân quyền không nên setup bằng tài khoản có quyền cao hơn rồi kết luận luồng người dùng thường hoạt động.

### 4.3. Tách trạng thái lần chạy và trạng thái lần thử

Test Run ID đại diện cho chiến dịch điều phối. Attempt ID đại diện cho một lần thực thi cụ thể. Khi retry, nhóm cần quyết định dữ liệu nào được giữ, dữ liệu nào được tạo mới và dữ liệu nào phải reset.

| Tình huống retry | Cách xử lý dữ liệu |
|---|---|
| Setup chưa tạo tài nguyên nào | Chạy lại setup và ghi attempt mới |
| Setup tạo một phần dữ liệu rồi bị gián đoạn | Tìm tài nguyên theo namespace/idempotency key, hoàn tất hoặc dọn phần dở dang |
| Test đã thay đổi trạng thái nghiệp vụ | Tạo dữ liệu mới cho attempt mới hoặc reset bằng quy trình có kiểm soát |
| Test gọi dịch vụ bên ngoài có side effect | Dùng idempotency key hoặc sandbox reset; tránh gửi lại thao tác không an toàn một cách mù quáng |
| Test chỉ đọc dữ liệu immutable | Có thể dùng lại cùng dataset nếu xác minh dataset chưa thay đổi |

Không retry bằng cách dùng lại một đơn hàng đã thanh toán, một token đã bị thu hồi hoặc một tài khoản đã bị khóa nếu test yêu cầu trạng thái ban đầu. Tạo lại trạng thái đầu vào hoặc phục hồi từ snapshot có version rõ ràng.

## 5. Quản lý vòng đời fixture và cleanup

Fixture là một trong những cơ chế quan trọng để chuẩn bị và thu hồi dữ liệu. Cần chọn scope phù hợp với mức cô lập và thời gian sống của dữ liệu.

### 5.1. Chọn scope

| Scope | Vòng đời thường gặp | Dùng khi |
|---|---|---|
| Function/test | Tạo và dọn cho mỗi test case | Dữ liệu mutable hoặc test cần trạng thái độc lập |
| Class/suite | Dùng trong một nhóm test liên quan | Dữ liệu tốn chi phí tạo nhưng được kiểm soát và không bị thay đổi xung đột |
| Module/package | Dùng trong một module test | Tài nguyên dùng chung có thể đọc hoặc được điều phối tuần tự |
| Session/worker | Dùng trong một tiến trình hoặc worker | Seed lớn, service tạm hoặc fixture nền có thể chia sẻ an toàn |
| Run/environment | Tồn tại trong toàn test run | Database, namespace, sandbox hoặc môi trường tích hợp |

Scope càng rộng thì chi phí setup có thể thấp hơn, nhưng nguy cơ rò rỉ trạng thái càng cao. Dữ liệu mutable thường nên có scope hẹp. Dữ liệu nền chỉ đọc có thể có scope rộng nếu được bảo vệ và version hóa.

### 5.2. Cleanup theo quyền sở hữu

Cleanup cần biết chính xác tài nguyên nào do fixture hiện tại tạo ra. Dùng danh sách ID đã tạo, namespace hoặc owner tag để xóa có chọn lọc. Tránh lệnh `DELETE` không có điều kiện, xóa toàn bộ bucket hoặc flush toàn bộ cache khi nhiều worker cùng dùng môi trường.

Cleanup nên idempotent: nếu tài nguyên đã bị xóa hoặc chưa từng được tạo, thao tác vẫn kết thúc an toàn theo quy ước. Cần ghi log những tài nguyên không thể dọn để một tác vụ thu hồi độc lập xử lý sau.

### 5.3. Xử lý teardown khi test bị dừng

Teardown có thể không chạy khi tiến trình bị kill, máy runner mất kết nối hoặc pipeline bị hủy. Do đó, không nên chỉ dựa vào hook cuối test để thu hồi mọi tài nguyên. Kết hợp:

- TTL hoặc lease cho tài nguyên tạm thời.
- Tag sở hữu chứa Test Run ID và thời điểm tạo.
- Tác vụ janitor quét tài nguyên hết hạn theo quy tắc an toàn.
- Manifest ghi tài nguyên đã tạo và trạng thái cleanup.
- Quy trình giữ lại dữ liệu khi cần điều tra defect.

Tác vụ janitor cần kiểm tra trạng thái và quyền sở hữu trước khi xóa. Không xóa tài nguyên chỉ vì tên có tiền tố test; phải xác nhận nó thuộc môi trường kiểm thử và đã hết hạn.

## 6. Bảo đảm tính xác định và khả năng tái lập

Một lần chạy lại cần bắt đầu từ dữ liệu có thể dự đoán. Dữ liệu ngẫu nhiên, thời gian hiện tại, thứ tự truy vấn không xác định hoặc dữ liệu bên ngoài thay đổi có thể khiến kết quả khác nhau dù mã nguồn không đổi.

### 6.1. Seed cho dữ liệu ngẫu nhiên

Nếu test sinh dữ liệu ngẫu nhiên, lưu seed và thuật toán sinh dữ liệu trong metadata. Khi thất bại, dùng lại seed để tái hiện. Không dùng một seed cố định cho mọi worker nếu điều đó làm chúng tạo cùng khóa hoặc cùng dữ liệu mutable; có thể dẫn xuất seed riêng từ Test Run ID và worker ID.

### 6.2. Kiểm soát thời gian

Test liên quan ngày hết hạn, kỳ thanh toán, lịch hoặc timezone nên dùng clock giả lập hoặc thời điểm cố định khi phù hợp. Tránh phụ thuộc trực tiếp vào thời gian chạy thực tế nếu mục tiêu không phải kiểm tra đồng hồ hệ thống. Ghi timezone và locale trong manifest.

### 6.3. Kiểm soát thứ tự và tính nhất quán

Nếu test cần dữ liệu theo thứ tự, truy vấn phải chỉ định thứ tự rõ ràng. Không dựa vào thứ tự tự nhiên của database hoặc thứ tự file. Với dữ liệu được cập nhật bất đồng bộ, cần chờ điều kiện hoàn tất có timeout thay vì sleep cố định.

### 6.4. Giữ dữ liệu đầu vào có version

Seed, fixture file, snapshot, schema và generator cần có version hoặc commit reference. Khi test fail, lưu version đã dùng cùng Test Run ID. Nếu dataset được cập nhật, các lần chạy sau phải ghi revision mới để tránh so sánh nhầm giữa hai trạng thái đầu vào khác nhau.

## 7. Chuẩn bị dữ liệu đủ tải cho CI và nhiều worker

Khi số worker tăng, nhu cầu dữ liệu và tài nguyên cũng tăng. Cần tính trước số lượng bản ghi, namespace, tài khoản và dịch vụ cần cấp để không xảy ra thiếu hụt giữa chừng.

### 7.1. Ước lượng nhu cầu dữ liệu

Với mỗi nhóm test, ước lượng:

- Số test có thể chạy đồng thời.
- Số fixture mỗi test tạo và thời gian tồn tại.
- Số tài khoản, tenant, đơn hàng hoặc tài nguyên độc quyền cần cấp.
- Dung lượng database, object storage, queue và log.
- Giới hạn quota của sandbox hoặc dịch vụ bên ngoài.
- Thời gian setup và cleanup so với thời gian thực thi test.

Nếu mỗi test tạo trung bình `d` bản ghi và tối đa `w` test chạy đồng thời, lượng dữ liệu tạm tối thiểu có thể ước lượng ban đầu là `d × w`, sau đó cộng phần dữ liệu nền, retry overlap và tài nguyên còn tồn tại do cleanup chậm. Đây chỉ là ước lượng sơ bộ; cần đo bằng số liệu thực tế và tính cả quan hệ giữa các bản ghi.

### 7.2. Chuẩn bị dữ liệu trước khi mở worker

Pipeline có thể tạo namespace, database hoặc tài khoản trước khi chạy suite. Readiness check cần xác nhận không chỉ service đã sẵn sàng mà cả quota dữ liệu đã đủ. Nếu chưa cấp đủ dữ liệu, nên chặn nhóm test phụ thuộc và báo nguyên nhân; không để từng test tự fail vì thiếu fixture.

### 7.3. Phân phối dữ liệu theo shard

Khi chia test thành shard, có thể phân vùng dữ liệu theo worker hoặc tạo dữ liệu theo nhu cầu ở từng test. Tránh chia bằng khoảng ID cố định nếu dữ liệu có thể bị thêm/xóa giữa các lần chạy. Dùng namespace ổn định cho shard trong một run hoặc mapping do orchestrator tạo và lưu lại.

Nếu một dataset lớn được dùng chung chỉ đọc, có thể chuẩn bị một lần và mount hoặc clone theo cơ chế hỗ trợ. Nếu worker cần ghi, hãy cấp bản sao, schema riêng hoặc vùng ghi tách biệt. Snapshot hoặc clone cần có revision và phải được xác minh đã sẵn sàng trước khi test bắt đầu.

## 8. Quản lý dữ liệu bên ngoài và dữ liệu nhạy cảm

Test có thể tạo tài khoản sandbox, gửi email, tạo payment intent hoặc ghi object vào dịch vụ ngoài database. Các side effect này cần có quy ước riêng vì transaction rollback trong database không thể hoàn tác chúng.

- Dùng sandbox hoặc fake endpoint được phê duyệt.
- Tạo recipient, customer hoặc resource riêng theo test run khi nhà cung cấp cho phép.
- Dùng idempotency key cho thao tác tạo hoặc thanh toán có thể bị gửi lại.
- Ghi external resource ID vào manifest để truy vết và cleanup.
- Không retry thao tác có side effect nếu chưa biết lần trước đã được xử lý hay chưa.
- Thiết lập giới hạn gửi, quota và cleanup theo chính sách của nhà cung cấp.

Không sử dụng dữ liệu production trực tiếp nếu chưa được phê duyệt và bảo vệ. Nếu cần dữ liệu có nguồn từ production, hãy giảm thiểu trường dữ liệu, ẩn danh hoặc giả danh theo chính sách, kiểm tra khả năng tái nhận diện và giới hạn quyền truy cập. Không đưa thông tin cá nhân hoặc bí mật vào test log, tên tài nguyên hay ID.

## 9. Phát hiện và xử lý lỗi do tranh chấp dữ liệu

Các lỗi chỉ xuất hiện khi chạy song song thường có dấu hiệu như duplicate key, deadlock, stale state, bản ghi biến mất, assertion nhận dữ liệu của test khác hoặc cleanup xóa nhầm tài nguyên.

Khi điều tra:

1. Thu thập Test Run ID, Execution/Worker ID, Test Case ID và Attempt ID.
2. Xác định khóa hoặc tài nguyên bị tranh chấp và các test cùng truy cập.
3. Kiểm tra owner tag, namespace, transaction boundary và thời điểm setup/cleanup.
4. So sánh dữ liệu trước và sau test; giữ snapshot hoặc audit log khi cần.
5. Chạy lại từng test độc lập để kiểm tra xem lỗi có phụ thuộc concurrency hay không.
6. Chạy đồng thời một tập nhỏ có kiểm soát để tái hiện race condition.
7. Sửa quyền sở hữu hoặc cơ chế đồng bộ, sau đó chạy lại cả test độc lập và test song song.

Không nên khắc phục ngay bằng cách tăng sleep hoặc retry assertion. Nếu nguyên nhân là hai test dùng chung bản ghi, thời gian chờ chỉ làm thay đổi xác suất va chạm chứ không loại bỏ lỗi thiết kế.

### 9.1. Phân biệt thiếu dữ liệu với defect sản phẩm

Nếu fixture không tạo được dữ liệu vì môi trường hết quota hoặc dịch vụ seed chưa sẵn sàng, test chưa đủ điều kiện để kết luận chức năng. Ghi nhận blocked hoặc lỗi setup theo quy ước. Nếu dữ liệu đầu vào đáp ứng hợp đồng nhưng ứng dụng xử lý sai, đó là kết quả failed và có thể mở defect.

Nếu dữ liệu bị thay đổi bởi test khác, cần xác định test nào sở hữu tài nguyên và thao tác nào gây thay đổi. Không tự động đánh dấu cả suite flaky; ghi rõ quan hệ và bằng chứng để sửa đúng nguồn tranh chấp.

## 10. Ví dụ fixture an toàn cho chạy song song và retry

Ví dụ dưới đây dùng pytest và một API test client. Fixture tạo khách hàng có khóa riêng cho test, ghi nhận ID để cleanup và không sử dụng một bản ghi chung giữa các worker.

```python
import os
from uuid import uuid4
import pytest

@pytest.fixture
def test_customer(api_client, request):
    run_id = os.environ["TEST_RUN_ID"]
    worker_id = os.getenv("PYTEST_XDIST_WORKER", "worker-0")
    case_key = request.node.nodeid.replace("/", "_").replace("::", "_")
    unique_key = f"{run_id}-{worker_id}-{case_key}-{uuid4().hex[:10]}"

    customer = api_client.create_customer(
        external_key=unique_key,
        email=f"{unique_key}@example.test",
        status="ACTIVE",
    )

    try:
        yield customer
    finally:
        api_client.delete_customer_if_owned(
            customer_id=customer.id,
            external_key=unique_key,
        )

def test_customer_can_view_own_profile(api_client, test_customer):
    response = api_client.get_customer(test_customer.id)
    assert response.status_code == 200
    assert response.json["id"] == test_customer.id
```

Ví dụ minh họa một fixture có dữ liệu riêng. API `delete_customer_if_owned` là tên giả định cho thao tác cleanup có kiểm tra quyền sở hữu; dự án cần triển khai cơ chế tương đương. Nếu runner retry cùng test và cần giữ đúng tài nguyên của attempt trước, lưu external key trong execution metadata thay vì sinh UUID mới mà không lưu dấu vết. Nếu retry cần trạng thái sạch, tạo key mới và dọn tài nguyên cũ theo quy tắc an toàn.

### 10.1. Ví dụ tạo dữ liệu idempotent theo attempt

Với thao tác setup có thể bị gián đoạn, lưu một idempotency key ổn định cho attempt. Dịch vụ tạo dữ liệu có thể trả lại tài nguyên đã tạo cho cùng key thay vì tạo bản ghi thứ hai. Pseudocode:

```python
def ensure_test_order(api_client, idempotency_key, customer_id):
    existing = api_client.find_by_idempotency_key(idempotency_key)
    if existing is not None:
        if existing.customer_id != customer_id:
            raise ValueError("Idempotency key belongs to another customer")
        return existing

    return api_client.create_order(
        customer_id=customer_id,
        status="PENDING",
        idempotency_key=idempotency_key,
    )
```

Đây là ví dụ về hợp đồng cần có ở API hoặc lớp dữ liệu. Việc kiểm tra và tạo phải được bảo vệ bằng unique constraint hoặc thao tác nguyên tử ở phía server; chỉ gọi `find` rồi `create` từ client có thể vẫn gặp race nếu hai worker dùng cùng key đồng thời.

## 11. Theo dõi sức khỏe dữ liệu kiểm thử

Để biết dữ liệu có đáp ứng nhu cầu của suite hay không, nên theo dõi các chỉ số vận hành:

- Tỷ lệ test bị blocked hoặc lỗi setup do thiếu dữ liệu.
- Số lần duplicate key, deadlock, timeout hoặc collision theo worker.
- Thời gian tạo fixture và thời gian cleanup.
- Số tài nguyên tạm còn tồn tại sau khi test run kết thúc.
- Dung lượng database, bucket, queue và số lượng bản ghi theo namespace.
- Tỷ lệ retry thành công sau khi reset dữ liệu.
- Số test dùng dữ liệu chung mutable hoặc phụ thuộc vào test khác.
- Tuổi và revision của seed, fixture, snapshot và generator.

Các chỉ số nên được phân tích theo suite, môi trường và loại dữ liệu. Ví dụ, cleanup chậm có thể làm namespace cũ tích tụ, dẫn đến quota cạn và các test sau bị block. Tỷ lệ duplicate key cao có thể chỉ ra khóa dữ liệu đang dùng chung giữa worker.

## 12. Sai sót thường gặp và cách phòng tránh

| Sai sót | Hệ quả | Cách phòng tránh |
|---|---|---|
| Nhiều test dùng chung một bản ghi mutable | Kết quả phụ thuộc thứ tự và concurrency | Cấp dữ liệu riêng cho test hoặc dùng lock có phạm vi rõ |
| Dùng ID cố định trong môi trường chung | Duplicate key hoặc test ghi đè dữ liệu | Dùng namespace theo run/worker/case và khóa duy nhất |
| Retry trên dữ liệu đã bị thay đổi | Test không bắt đầu từ trạng thái mong đợi | Tạo dữ liệu mới hoặc reset có kiểm soát theo attempt policy |
| Setup không idempotent | Retry tạo bản ghi trùng hoặc side effect lặp | Dùng idempotency key, unique constraint và kiểm tra quyền sở hữu |
| Cleanup xóa theo điều kiện quá rộng | Xóa dữ liệu của worker khác | Cleanup theo ID và owner tag của fixture hiện tại |
| Chỉ cleanup trong teardown | Tài nguyên rò rỉ khi runner bị kill | Dùng TTL, lease và janitor có xác minh ownership |
| Dùng fixture scope quá rộng cho dữ liệu mutable | Trạng thái rò rỉ giữa các test | Chọn scope hẹp hoặc tách dữ liệu riêng |
| Dùng dữ liệu production chưa ẩn danh | Lộ dữ liệu nhạy cảm trong môi trường và artifact | Dùng synthetic data hoặc dữ liệu đã được bảo vệ |
| Chỉ tăng sleep khi gặp race | Lỗi vẫn tồn tại và khó tái lập | Xác định quyền sở hữu, transaction và điểm đồng bộ |
| Không lưu dataset version hoặc random seed | Không tái hiện được lỗi | Ghi revision, seed và manifest của lần chạy |

## 13. Checklist trước khi chạy song song hoặc retry

- [ ] Mỗi test có hợp đồng dữ liệu và trạng thái đầu vào rõ ràng.
- [ ] Dữ liệu nền dùng chung được bảo vệ chỉ đọc và có version.
- [ ] Dữ liệu mutable có owner và scope cụ thể.
- [ ] Namespace dữ liệu được tạo từ Test Run ID hoặc khóa duy nhất phù hợp.
- [ ] Worker/test có tài nguyên riêng khi cần chạy đồng thời.
- [ ] Tài nguyên độc quyền được cấp bằng pool/lease/lock có timeout.
- [ ] Setup có thể chạy lại an toàn và dùng idempotency key khi cần.
- [ ] Retry có chính sách giữ, reset hoặc tạo mới dữ liệu rõ ràng.
- [ ] Fixture scope phù hợp với vòng đời dữ liệu.
- [ ] Cleanup chỉ xóa tài nguyên thuộc test hiện tại.
- [ ] Có TTL hoặc tác vụ thu hồi cho tài nguyên bị bỏ lại khi runner dừng đột ngột.
- [ ] Random seed, clock, timezone và dataset revision được lưu khi có ảnh hưởng.
- [ ] Đã ước lượng dung lượng và quota theo số worker đồng thời.
- [ ] Dữ liệu bên ngoài dùng sandbox và có idempotency/cleanup phù hợp.
- [ ] Dữ liệu nhạy cảm được giả lập, ẩn danh hoặc kiểm soát truy cập.
- [ ] Báo cáo phân biệt lỗi setup/blocked với failed do hành vi sản phẩm.

Khi dữ liệu có quyền sở hữu rõ ràng, được cô lập theo phạm vi phù hợp và có thể tạo lại từ fixture hoặc seed đã version hóa, test suite sẽ ổn định hơn khi chạy song song và retry. Việc lưu namespace, attempt, dataset revision và trạng thái cleanup giúp nhóm tái lập lỗi, giảm tranh chấp dữ liệu và duy trì kết quả kiểm thử có thể truy vết trong CI/CD.
