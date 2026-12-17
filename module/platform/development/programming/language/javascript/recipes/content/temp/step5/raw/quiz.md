Với mảng [0, null, false, undefined, 3], cách chỉ bỏ null và undefined là gì?
A. items.filter(x => x != null)
B. items.filter(x => Boolean(x))
C. items.filter(x => x || false)
D. items.filter(x => x !== null)
Đáp án đúng: A

Với [2, 2, 5, 2], cách lấy giá trị duy nhất theo thứ tự xuất hiện là gì?
A. Dùng items.filter(Boolean) để lọc
B. Dùng items.sort() rồi lấy kết quả
C. Dùng Object.keys(items) làm giá trị
D. Dùng [...new Set(items)] để tạo mảng
Đáp án đúng: D

Có nhiều object cùng id nhưng khác reference, cách bỏ trùng theo id nào phù hợp?
A. Dùng Map lấy id làm khóa của từng bản ghi
B. Dùng Object.values trên mảng dữ liệu
C. Dùng Set trực tiếp chứa object đầu vào
D. Dùng indexOf tìm reference trùng nhau
Đáp án đúng: A

Mảng [10, 2, 30] cần sort tăng dần theo số; comparator nào đúng?
A. (a, b) => a > b trong Array.sort
B. (a, b) => a - b trong Array.sort
C. Không cần comparator trong Array.sort
D. (a, b) => b - a trong Array.sort
Đáp án đúng: B

Cần sắp xếp array mà không mutate nguồn, cách nào phù hợp?
A. Sort nguồn rồi gọi slice để sao chép
B. Sort nguồn rồi gọi reverse lần nữa
C. Tạo bản sao rồi sort trên array mới
D. Gán biến khác cùng reference rồi sort
Đáp án đúng: C

Với object a chứa info là object lồng nhau, sau b = {...a}, điều gì đúng?
A. a.info tự trở thành immutable object
B. b.info được clone sâu và tách khỏi a
C. Mọi nested property đều bị freeze
D. b.info và a.info vẫn chia sẻ reference
Đáp án đúng: D

Hai chuỗi Unicode nhìn như nhau nhưng khác cách tổ hợp dấu, nên so thế nào?
A. Chỉ dùng trim() xóa khoảng trắng giữa
B. Chuẩn hóa cả hai bằng normalize('NFC')
C. Dùng toString() rồi so mã thô
D. Đổi cả hai thành encoded URL trước so
Đáp án đúng: B

Khi tạo RegExp từ chuỗi tìm kiếm 'a.b', cách khớp dấu chấm literal là gì?
A. Chỉ thêm flag g cho RegExp mới tạo
B. Chỉ gọi toLowerCase cho đầu vào
C. Đổi mẫu thành biểu thức a.b nguyên bản
D. Escape metacharacters của từ khóa trước
Đáp án đúng: D

Với emoji nằm ngoài BMP, cách đếm code points thay cho UTF-16 units là gì?
A. Array.from(text).length đếm code points
B. text.charCodeAt(0) đếm mọi ký tự
C. text.length luôn đếm Unicode graphemes
D. text.split('').length đếm code points
Đáp án đúng: A

Khi ghép từ khóa có '&' vào query URL, cách nào xử lý encoding đúng?
A. Dùng URLSearchParams để tạo query
B. Chuyển query sang JSON rồi nối thẳng
C. Nối chuỗi trực tiếp với '&q=' vào URL
D. Dùng decodeURIComponent trước khi ghép
Đáp án đúng: A

Một RegExp có flag g được dùng test nhiều lần trên cùng chuỗi, điểm nào cần lưu ý?
A. Flag g bị xóa sau lần test đầu tiên
B. Chỉ lần test cuối mới trả về boolean
C. Mẫu tự chuyển thành sticky sau mỗi lần test
D. lastIndex có thể thay đổi sau mỗi lần test
Đáp án đúng: D

Một Uint8Array mã hóa UTF-8 có ký tự tiếng Việt, API nào giải mã đúng?
A. TextDecoder('utf-8').decode(bytes)
B. TextEncoder('utf-8').encode(bytes)
C. JSON.parse trực tiếp trên Uint8Array
D. String.fromCharCode trên mọi byte
Đáp án đúng: A

Timestamp ISO kết thúc bằng ký tự Z biểu thị thời gian nào?
A. Giờ hệ thống không có offset xác định
B. Giờ địa phương theo cấu hình của trình duyệt
C. Thời điểm ở UTC, không phải múi giờ máy
D. Giá trị ngày lịch không có thời điểm
Đáp án đúng: C

Date.toISOString() xuất timestamp với đặc điểm nào?
A. Chuỗi ISO theo múi giờ local mặc định
B. Chuỗi với offset do người dùng chỉ định
C. Chuỗi theo định dạng ngày của locale
D. Chuỗi ISO theo UTC và có hậu tố Z
Đáp án đúng: D

Vì sao cộng đúng 86.400.000 ms có thể không tương đương ngày lịch kế tiếp?
A. Date không cho cộng milliseconds vào timestamp
B. Mốc epoch không chứa thông tin ngày tháng
C. Giờ địa phương có thể đổi vì daylight saving
D. Mọi tháng luôn có cùng số ngày và giờ
Đáp án đúng: C

Khi chuỗi ngày nhập là '03/04/2026' nhưng không rõ nguồn, cần xử lý ra sao?
A. Dùng Date.parse vì luôn nhất quán mọi locale
B. Tin rằng mọi browser mặc định hiểu là ngày 3
C. Yêu cầu định dạng xác định trước khi parse
D. Đổi dấu slash thành dấu trừ rồi parse ngay
Đáp án đúng: C

Date.getTime() trả một đại lượng có đơn vị nào?
A. Milliseconds kể từ mốc Unix epoch
B. Số phút tính từ nửa đêm ở local
C. Microseconds kể từ khi process khởi động
D. Số giây tính từ lúc trang được mở
Đáp án đúng: A

Cách kiểm tra Date object mang giá trị Invalid Date là gì?
A. date === null trong mọi môi trường
B. date.toISOString() trả 'Invalid Date'
C. date instanceof Date trả về false
D. Number.isNaN(date.getTime())
Đáp án đúng: D

Một debounce dùng cho ô tìm kiếm và chỉ gọi sau khi ngừng gõ là kiểu nào?
A. Leading throttle gọi định kỳ khi đang nhập
B. Trailing debounce dựa trên lần nhập cuối
C. Cache kết quả theo khóa truy vấn đầu vào
D. Gọi callback ngay mỗi lần có ký tự mới
Đáp án đúng: B

Một throttle dùng cho scroll nhằm giới hạn điều gì?
A. Số promise đồng thời được chạy bởi browser
B. Tổng số element DOM được phép cuộn trong trang
C. Kích thước mọi event object được lưu
D. Tần suất handler chạy trong một khoảng thời gian
Đáp án đúng: D

Một wrapper once() nên làm gì khi callback đã chạy thành công lần đầu?
A. Chạy callback trong một Promise mới mỗi lần
B. Không gọi callback lại theo hợp đồng once
C. Gọi lại callback nếu tham số đầu vào đổi
D. Tự động tháo toàn bộ event listener trên trang
Đáp án đúng: B

Object.freeze(config) tác động đến cấu trúc config lồng nhau như thế nào?
A. Tự deep-freeze mọi object và array bên trong
B. Chỉ freeze mức trực tiếp của object ban đầu
C. Sao chép sâu tất cả cấu trúc trước khi freeze
D. Đổi toàn bộ giá trị nested thành readonly proxy
Đáp án đúng: B

Để giữ giá trị 0 mà chỉ fallback lúc null hay undefined, dùng toán tử nào?
A. Toán tử && thay vì toán tử ??
B. Toán tử || thay vì toán tử ??
C. Toán tử ! để ép boolean rồi fallback
D. Toán tử ?? thay vì toán tử ||
Đáp án đúng: D

Một tiện ích sort được yêu cầu là pure function, hành vi nào đúng?
A. Chỉ đổi tên biến để trỏ cùng array đã sort
B. Sort trực tiếp trên array nguồn rồi trả lại nó
C. Trả array mới và không mutate array đầu vào
D. Sort tại chỗ rồi khôi phục độ dài nguồn
Đáp án đúng: C

Promise.all nhận ba promise, một cái reject; kết quả promise tổng là gì?
A. Resolve với array chỉ có promise đã thành công
B. Chờ tất cả rồi luôn trả array có status
C. Tự gọi abort trên toàn bộ promise còn lại
D. Reject sớm mà không tự hủy promise còn lại
Đáp án đúng: D

Muốn nhận kết quả thành công và lỗi riêng của từng task async, dùng gì?
A. Promise.all trả status theo từng phần tử
B. Promise.any trả đầy đủ mọi kết quả
C. Promise.race luôn chờ tất cả settle
D. Promise.allSettled trả status từng task
Đáp án đúng: D

Promise.any với một promise resolve và hai reject sẽ cho kết quả gì?
A. Trả array chứa đủ ba settlement status
B. Resolve với giá trị fulfilled đầu tiên
C. Reject ngay khi một promise đầu tiên reject
D. Chờ toàn bộ rồi trả promise cuối cùng
Đáp án đúng: B

Promise.race với timeout có tự cancel fetch khi timeout thắng không?
A. Không; cần AbortController để hủy fetch riêng
B. Có; timeout tự làm fetch trả response 408
C. Có; Promise.race tự abort mọi promise thua
D. Không; vì timeout luôn settle sau fetch
Đáp án đúng: A

items.map(async x => work(x)) trả về thứ gì trước khi await?
A. Một Promise duy nhất của toàn bộ array
B. Một iterator đồng bộ của các result
C. Một array chứa các promise từ callback
D. Một array toàn giá trị đã await tự động
Đáp án đúng: C

Vì sao await items.forEach(async x => work(x)) không chờ đủ mọi task?
A. await chỉ hỗ trợ callback có tên cụ thể
B. forEach luôn tự chặn thread cho từng item
C. forEach bắt buộc callback là hàm đồng bộ
D. forEach không tổng hợp promise của callback
Đáp án đúng: D

fetch('/missing') trả response HTTP 404, promise fetch thường xử lý ra sao?
A. Resolve Response và caller kiểm tra status
B. Trả null vì response không thành công
C. Reject TypeError chỉ vì status bằng 404
D. Tự retry request bằng method HEAD
Đáp án đúng: A

Trong Fetch API, response.ok được dùng để kiểm tra điều gì?
A. Response luôn là một JSON object hợp lệ
B. Server không cần CORS với request khác origin
C. Trạng thái HTTP nằm trong khoảng 200–299
D. Body đã được tải và parse thành công
Đáp án đúng: C

API trả 204 No Content thì xử lý response.json() thế nào?
A. json() luôn trả object rỗng từ 204
B. Bỏ parse JSON nếu body không có nội dung
C. json() được phép gọi hai lần liên tiếp
D. text() luôn chuyển thành JSON tự động
Đáp án đúng: B

Sau response.json(), việc gọi response.text() trên cùng body thường dẫn đến gì?
A. text() chỉ đọc headers nên vẫn dùng được
B. Response tự clone body trước lần đọc thứ hai
C. Fetch tự mở request mới để đọc text
D. Body đã bị tiêu thụ và không đọc lại được
Đáp án đúng: D

Nếu fetch khác origin bị chặn bởi CORS, giải pháp đúng là gì?
A. Chuyển header Accept thành */* để tắt CORS
B. Đặt mode: no-cors rồi đọc JSON như bình thường
C. Cấu hình server cho phép origin được hỗ trợ
D. Gọi response.json() trước khi kiểm tra status
Đáp án đúng: C

Khi gửi FormData có file bằng fetch, nên khai báo Content-Type thế nào?
A. Để browser tự gắn multipart boundary
B. Ghi multipart/form-data không kèm boundary
C. Ghi application/json cho mọi tệp gửi
D. Ghi text/plain để server tự giải mã
Đáp án đúng: A

Các nút được tạo động dưới một container, cách bắt click nào phù hợp?
A. Gắn một handler onload trên từng button
B. Delegation trên cha kết hợp closest(selector)
C. Chỉ bắt sự kiện DOMContentLoaded ở container
D. Gắn listener mới cho mọi nút ở mỗi render
Đáp án đúng: B

Trong event handler của container, target và currentTarget khác nhau thế nào?
A. target là nguồn sự kiện, currentTarget là nơi xử lý
B. Hai thuộc tính luôn giống nhau khi có bubbling
C. currentTarget luôn là document của trang
D. target luôn là cha, currentTarget luôn là con
Đáp án đúng: A

Dữ liệu text không tin cậy từ API cần được hiển thị ra DOM, dùng gì an toàn hơn?
A. eval rồi mới tạo text node trong DOM
B. textContent thay vì gán thẳng innerHTML
C. outerHTML vì thuộc tính này đã sanitize
D. innerHTML vì browser tự escape toàn bộ
Đáp án đúng: B

Khi thêm nhiều dòng DOM, DocumentFragment giúp ích thế nào?
A. Tự sắp xếp tất cả phần tử trong fragment
B. Gom node tạm trước khi append vào DOM thật
C. Tự cài click handler cho mọi node được thêm
D. Tự chuyển nội dung DOM thành array JSON
Đáp án đúng: B

removeEventListener có thể tháo listener đã đăng ký khi nào?
A. Có callback khác trùng tên và trùng tham số
B. Chỉ cần chỉ định event type để xóa mọi handler
C. Có function mới nhưng phần source giống hệt
D. Có cùng reference callback và cờ capture phù hợp
Đáp án đúng: D

Muốn click handler tự ngừng sau một lần gọi, nên đặt option nào?
A. capture: true khi gọi addEventListener
B. signal: null khi gọi addEventListener
C. once: true khi gọi addEventListener
D. passive: true khi gọi addEventListener
Đáp án đúng: C

Form tự xử lý submit bằng fetch cần ngăn hành vi submit mặc định ra sao?
A. Gọi form.checkValidity để tự chặn navigation
B. Gọi event.preventDefault ở submit handler
C. Gọi form.reset ngay trước khi lấy dữ liệu
D. Gọi event.stopPropagation ở click handler
Đáp án đúng: B

Khi tạo FormData(form), input disabled được xử lý thế nào?
A. Thường không được đưa vào dữ liệu gửi
B. Tự đổi thành field name có dấu gạch
C. Luôn có field với giá trị null
D. Luôn có field với giá trị 'disabled'
Đáp án đúng: A

Checkbox chưa tick khi gọi new FormData(form) thường có entry không?
A. Có; giá trị mặc định là boolean false
B. Không; unchecked checkbox thường bị bỏ qua
C. Có; giá trị mặc định là empty string
D. Có; giá trị mặc định là chuỗi 'false'
Đáp án đúng: B

Với input type=number chứa 42, thuộc tính input.value có kiểu gì?
A. Boolean báo rằng giá trị đã đúng constraint
B. String; valueAsNumber mới cung cấp số
C. BigInt với tất cả giá trị không dấu thập phân
D. Number do browser chuyển từ input value
Đáp án đúng: B

Để kiểm tra form đạt constraint validation, API nào trả boolean?
A. form.elements trả kết quả hợp lệ
B. form.submit() trả kết quả hợp lệ
C. form.checkValidity() trả kết quả hợp lệ
D. form.reset() trả kết quả hợp lệ
Đáp án đúng: C

Username được kiểm tra async khi người dùng đang gõ, rủi ro nào xuất hiện?
A. Kết quả request cũ có thể ghi đè trạng thái mới
B. Server tự chuyển input thành thuộc tính readonly
C. Response mới luôn đến trước response cũ
D. Browser tự xóa username khi promise resolve
Đáp án đúng: A

Vì sao thường JSON.stringify một object trước khi lưu localStorage?
A. Storage tự mã hóa object để bảo mật
B. Storage chỉ chấp nhận ArrayBuffer
C. Storage lưu giá trị dưới dạng chuỗi
D. Storage giữ nguyên reference của object
Đáp án đúng: C

Nhược điểm khi ghi nhiều dữ liệu localStorage trên main thread là gì?
A. API đồng bộ có thể làm chậm phản hồi giao diện
B. Storage tự dừng các tác vụ UI đang chạy
C. getItem luôn trả về Promise chờ đọc dữ liệu
D. setItem luôn chạy trong một background worker
Đáp án đúng: A

Tab B cùng origin có thể nhận thông báo gì khi tab A đổi localStorage?
A. change event trên input của document B
B. click event trên body của chính tab B
C. submit event từ form bất kỳ của tab A
D. storage event trên document khác đang mở
Đáp án đúng: D

Dữ liệu có nhiều record và index cần truy vấn trong browser nên dùng gì?
A. sessionStorage với object reference gốc
B. document.cookie chứa toàn bộ binary data
C. IndexedDB với transaction bất đồng bộ
D. localStorage chứa JSON duy nhất thật lớn
Đáp án đúng: C

Khi đổi schema object store của IndexedDB, thực hiện ở giai đoạn nào?
A. Trong callback requestAnimationFrame sau render
B. Version upgrade lúc mở database phiên bản mới
C. Trong lời gọi localStorage.setItem đầu
D. Mỗi lần gọi get() của transaction readonly
Đáp án đúng: B

Muốn đăng ký service worker ở browser, môi trường nào thường bắt buộc?
A. Secure context như HTTPS hoặc localhost
B. Chỉ cần người dùng đã cấp quyền vị trí
C. Mọi trang mở từ file:// đều đăng ký được
D. HTTP công khai ở mọi hostname không TLS
Đáp án đúng: A

Để đọc một File thành toàn bộ chuỗi text bằng API hiện đại, dùng gì?
A. file.size trả các ký tự của text
B. URL.createObjectURL trả nội dung text
C. await file.text() trả nội dung chuỗi
D. file.name trả toàn bộ nội dung text
Đáp án đúng: C

Khi dùng FileReader.readAsText, nên lấy kết quả khi nào?
A. Khi gọi form.submit chứa input file
B. Khi FileReader tự dispatch DOMContentLoaded
C. Khi sự kiện load báo rằng đã đọc xong
D. Ngay trong giá trị trả về của readAsText
Đáp án đúng: C

Sau khi dùng URL.createObjectURL(blob), cần cleanup điều gì?
A. URL.revokeObjectURL khi không còn cần URL tạm
B. fetch(url) để xóa URL khỏi browser cache
C. localStorage.removeItem với đường dẫn tệp
D. blob.close() trước khi truy cập bất kỳ URL tạm
Đáp án đúng: A

Khi tạo Blob từ nội dung JSON, việc đặt MIME type giúp điều gì?
A. Tự tạo chữ ký số và mã hóa JSON trong Blob
B. Tự chuyển mọi trường chuỗi thành Base64
C. Tự xác minh schema của object JSON trước tải
D. Mô tả loại nội dung cho bên tiêu thụ dữ liệu
Đáp án đúng: D

Với file quá lớn, mẫu xử lý nào hạn chế peak RAM?
A. Gọi FileReader nhiều lần để nhân bản tệp
B. Gọi file.text() rồi giữ toàn bộ string suốt quá trình
C. Đọc theo stream hoặc chunk thay vì gom hết vào RAM
D. Ghi tất cả bytes vào localStorage trước khi parse
Đáp án đúng: C

File.size của một tệp được người dùng chọn đo đại lượng nào?
A. Thời gian cần để upload trên mạng
B. Dung lượng tệp dưới dạng số byte
C. Số code points sau khi giải mã UTF-8
D. Số hàng văn bản sau khi split lines
Đáp án đúng: B

Kiểm tra object có chính thuộc tính key, không tính prototype, mẫu nào đúng?
A. Dùng Object.hasOwn(obj, key) cho own property
B. Dùng Object.values(obj).includes(key)
C. Dùng key in obj kể cả thuộc tính prototype
D. Dùng obj[key] !== undefined cho mọi own key
Đáp án đúng: A

Với mảng rỗng, reduce(callback) không truyền initialValue có hành vi nào?
A. Trả undefined mà không gọi callback reduce
B. Trả một mảng rỗng làm accumulator mặc định
C. Ném TypeError vì không có accumulator ban đầu
D. Trả giá trị 0 được tự dùng làm initialValue
Đáp án đúng: C

Muốn so tên người dùng theo thứ tự ngôn ngữ Việt, cách nào phù hợp?
A. Dùng Array.sort() mặc định cho mọi locale
B. Dùng a.charCodeAt(0) - b.charCodeAt(0)
C. Dùng Intl.Collator('vi').compare(a, b)
D. Dùng encodeURIComponent rồi so từng byte
Đáp án đúng: C

Với text 'a-a-a', dùng replace thay vì replaceAll khác ở đâu?
A. replace luôn đổi toàn bộ ký tự phù hợp
B. replace thường chỉ đổi lần khớp đầu tiên
C. replaceAll chỉ đổi lần khớp cuối cùng
D. replaceAll không thể thay một chuỗi cố định
Đáp án đúng: B

Muốn hiển thị cùng một Date theo múi giờ Asia/Ho_Chi_Minh, nên làm gì?
A. Dùng Date.getTime rồi thêm chuỗi GMT+7
B. Xóa ký tự Z của kết quả toISOString
C. Đổi trực tiếp tên múi giờ ở chuỗi UTC
D. Cấu hình timeZone trong Intl.DateTimeFormat
Đáp án đúng: D

Khi đo độ dài thời gian chạy một hàm trong browser, API nào nên dùng?
A. Date.getDate() để đo thời gian thực thi
B. Math.random() để đo số millisecond
C. performance.now() để đo chênh lệch thời gian
D. Date.toString() để tính thời lượng
Đáp án đúng: C

Memoization có thể lưu cả kết quả false hoặc 0; kiểm tra cache thế nào?
A. Dùng Boolean(cache.get(key)) kiểm tra cache
B. Dùng if (cache.get(key)) trước khi tính lại
C. Dùng toán tử || để giữ nguyên mọi giá trị
D. Dùng cache.has(key) kiểm tra key đã được lưu
Đáp án đúng: D

Khi tiện ích giữ callback để chạy sau, hợp đồng API nào quan trọng nhất?
A. Bảo đảm callback không thể ném exception
B. Bắt buộc mọi callback là function không tên
C. Quy định thời điểm gọi và cách hủy đăng ký
D. Luôn gọi callback ngay lúc đăng ký xong
Đáp án đúng: C

Muốn tải 300 URL nhưng chỉ chạy tối đa 5 request cùng lúc, nên thiết kế gì?
A. Worker pool có concurrency limit bằng 5
B. Promise.all của cả 300 request cùng lúc
C. Promise.race để tự dừng tất cả request
D. Vòng forEach async không quản lý promise
Đáp án đúng: A

Retry POST tạo đơn hàng sau timeout nên bổ sung điều gì để tránh trùng?
A. Chuyển POST thành GET rồi thử lại vô hạn
B. Delay ngẫu nhiên nhưng không cần nhận diện request
C. Gửi lại cho tới khi tạo được ít nhất hai đơn
D. Idempotency key cùng chính sách retry phù hợp
Đáp án đúng: D

Khi API trả HTTP 429 kèm Retry-After, cách retry nào phù hợp?
A. Retry ngay mọi request đang chờ mà không giới hạn
B. Tôn trọng thời gian chỉ dẫn và giới hạn số lần thử
C. Bỏ Retry-After và đợi luôn đúng một mili giây
D. Coi 429 thành công để cache nội dung lỗi
Đáp án đúng: B

Khi cần gửi cookie cross-origin bằng fetch, điều kiện nào phù hợp?
A. Dùng credentials: 'include' với CORS và cookie hợp lệ
B. Dùng redirect: 'manual' để bỏ yêu cầu SameSite
C. Dùng cache: 'force-cache' để tự gửi cookie phía client
D. Dùng mode: 'no-cors' để đọc mọi response và cookie
Đáp án đúng: A

Trong listener khai báo passive: true, gọi preventDefault() có tác động gì?
A. Luôn hủy hành vi mặc định mà không phát warning
B. Làm sự kiện ngừng bubbling qua container cha
C. Không thể dùng nó để hủy hành vi mặc định của event
D. Tự động gỡ listener sau khi chạy callback xong
Đáp án đúng: C

Sau khi component bị tháo, cách cleanup MutationObserver nào phù hợp?
A. Chỉ gán observer = null là đủ giải phóng
B. Gọi observer.disconnect() để ngừng theo dõi
C. Gọi node.stopPropagation() ở component cũ
D. Gọi observer.preventDefault() khi cleanup DOM
Đáp án đúng: B

Muốn browser hiển thị lỗi validation chuẩn của form, nên gọi API nào?
A. form.submit() để tự bật giao diện constraint
B. form.reset() để tự liệt kê field không hợp lệ
C. form.checkValidity() luôn hiển thị popup lỗi
D. form.reportValidity() kiểm tra và hiện thông báo
Đáp án đúng: D

Sau khi input hợp lệ, cách xóa lỗi đã đặt bằng setCustomValidity là gì?
A. Gọi input.reportValidity() để tự reset lỗi
B. Gọi input.setCustomValidity('') để xóa lỗi
C. Đổi input.required thành false là đủ
D. Gọi input.checkValidity() để tự xóa thông báo
Đáp án đúng: B

Khi localStorage.setItem gặp lỗi do quota, ứng dụng nên xử lý thế nào?
A. Xóa cookie để localStorage tự mở rộng ngay
B. Bắt exception rồi chọn phương án lưu dự phòng
C. Gọi setItem lại liên tục tới khi quota tăng
D. Chờ browser tự chuyển tất cả sang IndexedDB
Đáp án đúng: B

Khi service worker dùng cache phiên bản mới, xử lý cache cũ thế nào?
A. Xóa tất cả IndexedDB ngay khi activate service worker
B. Đổi tên worker script để browser tự xóa mọi cache
C. Giữ toàn bộ phiên bản cache vô hạn để tránh mất dữ liệu
D. Dọn cache phiên bản lỗi thời theo chính sách cập nhật
Đáp án đúng: D

Thuộc tính accept='.png' ở file input có phải kiểm tra bảo mật tệp không?
A. Không; chỉ gợi ý chọn file và server vẫn phải xác minh
B. Không; accept chỉ được phép dùng cho input văn bản
C. Có; server được phép tin hoàn toàn phần extension
D. Có; browser kiểm tra nội dung file ở mức chữ ký byte
Đáp án đúng: A

Khi UTF-8 multibyte sequence bị chia giữa hai chunk, nên giải mã thế nào?
A. Dùng TextDecoder với stream: true để giữ bytes dở dang
B. Dùng TextEncoder.decode cho từng chunk độc lập
C. Gọi JSON.parse trên mỗi chunk trước khi ghép kết quả
D. Gọi String.fromCharCode với từng byte rồi ghép chuỗi
Đáp án đúng: A
