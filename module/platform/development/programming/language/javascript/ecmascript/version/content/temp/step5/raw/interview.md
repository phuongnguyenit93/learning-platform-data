Khi duy trì một ứng dụng tương thích ES1 (1997), bạn sẽ chọn ví dụ nào để đối chiếu khả năng diễn đạt mã trước các cải tiến cú pháp của ES3 (1999) và ES5 (2009)?
ES2 (1998) chủ yếu đồng bộ hóa biên tập với tiêu chuẩn quốc tế; bạn sẽ giải thích thế nào để đội không gán nhầm một cú pháp hiện đại cho lần phát hành này?
ES3 (1999) bổ sung regular expressions; bạn sẽ so sánh cách tìm và thay thế chuỗi theo mẫu trước ES3 với cú pháp RegExp mới ra sao?
Khi chuyển mã bắt lỗi thủ công sang try/catch/finally của ES3 (1999), bạn sẽ thiết kế ví dụ trước và sau để kiểm tra đường chạy khi một thao tác thất bại thế nào?
ES3 (1999) bổ sung xử lý chuỗi và ngoại lệ; khi kiểm thử ứng dụng trên engine cổ, bạn sẽ phân biệt thiếu tính năng với hành vi khác của host bằng cách nào?
ES4 chưa từng được phát hành chính thức; bạn sẽ xử lý tài liệu cũ ghi ES4 là một phiên bản đã triển khai khi lập bảng so sánh ES3 (1999), ES5 (2009) và ES2015 như thế nào?
Với ES5 (2009), bạn sẽ chuyển một hàm phụ thuộc this ngầm sang strict mode và dự đoán thay đổi hành vi khi gọi hàm không có receiver ra sao?
ES5 (2009) tiêu chuẩn hóa JSON.parse và JSON.stringify; bạn sẽ thay cách parse dữ liệu bằng eval trước đây như thế nào để không biến input thành mã thực thi?
Khi chuyển từ gán thuộc tính trực tiếp sang Object.defineProperty của ES5 (2009), bạn sẽ minh họa khác biệt writable, enumerable và configurable bằng ví dụ nào?
ES5 (2009) bổ sung Object.create; bạn sẽ viết ví dụ trước và sau về tạo object kế thừa prototype mà không cần gọi constructor có tác dụng phụ ra sao?
Khi thay vòng for cũ bằng Array.prototype.map, filter hoặc forEach của ES5 (2009), bạn kiểm tra cách xử lý phần tử khuyết và side effect để giữ hành vi thế nào?
ES5 (2009) bổ sung Function.prototype.bind; bạn sẽ so sánh bind với wrapper closure cũ về this và partial arguments qua một ví dụ gọi callback ra sao?
Object.keys và Array.isArray từ ES5 (2009) giúp thay các cách kiểm tra thủ công trước đó thế nào, và bạn sẽ thử khả năng tương thích trên engine cũ ra sao?
ES5.1 (2011) chủ yếu là bản chỉnh lý; bạn sẽ phân biệt sửa đổi đặc tả với việc giới thiệu API mới khi so sánh các bản ES5, ES5.1 và ES2015 thế nào?
ES6 hay ES2015 (2015) đưa let và const vào block scope; bạn sẽ chuyển một vòng lặp dùng var có callback giữ biến và dự đoán giá trị log trước và sau ra sao?
Khi thay var bằng let hoặc const theo ES2015 (2015), bạn sẽ kiểm thử thời điểm truy cập biến trước khởi tạo và khác biệt temporal dead zone như thế nào?
Arrow function của ES2015 (2015) giữ lexical this; bạn sẽ so sánh callback viết bằng function và arrow trong method để tránh thay đổi this không chủ ý ra sao?
Template literals của ES2015 (2015) thay phép nối chuỗi dài thế nào, và bạn kiểm tra khác biệt khi nội suy giá trị hoặc xuống dòng trong chuỗi ra sao?
Khi chuyển gán từng trường sang destructuring của ES2015 (2015), bạn sẽ xử lý default value và dữ liệu lồng nhau bị undefined để giữ cùng kết quả như thế nào?
Default parameters trong ES2015 (2015) khác cách viết x = x || fallback trước đó ra sao khi đối số có giá trị 0, false hoặc chuỗi rỗng?
Rest parameters của ES2015 (2015) thay cách xử lý arguments trong hàm biến số lượng tham số thế nào, và khi nào bạn vẫn cần phân biệt chúng?
Khi thay apply và concat bằng spread syntax của ES2015 (2015), bạn sẽ kiểm tra trường hợp mảng lớn hoặc iterable đặc biệt làm hành vi lời gọi thay đổi ra sao?
Class syntax của ES2015 (2015) giúp viết kế thừa khác constructor/prototype thủ công trước đó như thế nào, và điều gì không tự biến thành cơ chế class-based của Java?
Khi chuyển mã kế thừa sang extends và super của ES2015 (2015), bạn sẽ kiểm tra thời điểm khởi tạo this trong derived constructor để tránh lỗi mới ra sao?
ES modules trong ES2015 (2015) mang import/export; bạn sẽ lập kế hoạch chuyển một ứng dụng dùng script globals sang modules để kiểm tra strict mode và cách liên kết phụ thuộc thế nào?
Live bindings của import/export trong ES2015 (2015) khác việc chép giá trị vào biến local thế nào khi module nguồn cập nhật một export đang được dùng?
Promise được chuẩn hóa ở ES2015 (2015); bạn sẽ chuyển một API callback nhiều tầng sang Promise và đối chiếu việc truyền lỗi trước và sau như thế nào?
Generators và yield của ES2015 (2015) cho phép tạo dữ liệu theo yêu cầu; bạn sẽ so sánh với việc xây dựng sẵn toàn bộ array trong một tác vụ lớn như thế nào?
for...of và iterator protocol từ ES2015 (2015) khác for...in khi duyệt array thế nào, và bạn sẽ sửa đoạn mã cũ có thuộc tính thêm vào prototype ra sao?
Map và Set của ES2015 (2015) thay các mẫu lưu khóa trong object hoặc khử trùng lặp bằng array thế nào, và bạn kiểm tra kiểu khóa đặc biệt ra sao?
WeakMap và WeakSet của ES2015 (2015) tác động tới vòng đời object key thế nào so với Map, và bạn sẽ chọn trường hợp chuyển đổi cụ thể nào?
Symbol được thêm trong ES2015 (2015); bạn sẽ đối chiếu khóa string và Symbol để tránh xung đột tên thuộc tính trong thư viện nhúng vào code bên thứ ba ra sao?
Khi thay getter/setter bọc thủ công bằng Proxy và Reflect của ES2015 (2015), bạn sẽ kiểm tra invariants để tránh làm thay đổi hành vi object thế nào?
TypedArray và ArrayBuffer ở ES2015 (2015) giúp chuyển mảng số thường sang dữ liệu nhị phân ra sao, và bạn xác định endian cùng quyền sở hữu buffer thế nào?
Unicode code point và cờ RegExp /u trong ES2015 (2015) ảnh hưởng cách xử lý ký tự ngoài BMP so với thao tác theo UTF-16 code unit trước đó thế nào?
ES2015 (2015) bổ sung property shorthand và computed property names; bạn sẽ biến đổi literal object cũ sang cú pháp mới mà vẫn kiểm soát tên khóa động ra sao?
ES2016 (2016) đưa toán tử lũy thừa ** vào ngôn ngữ; bạn so sánh biểu thức dùng Math.pow trước đó với ** về associativity và giá trị âm như thế nào?
Array.prototype.includes của ES2016 (2016) khác kiểm tra indexOf(...) !== -1 trước đó thế nào với NaN và giá trị không tìm thấy?
Khi chuyển chuỗi Promise.then sang async/await của ES2017 (2017), bạn sẽ minh họa thay đổi đường lan truyền rejection và thứ tự chạy bằng ví dụ nào?
Object.values và Object.entries của ES2017 (2017) cho phép duyệt object khác vòng for...in thế nào, và bạn kiểm tra thuộc tính inherited cùng enumerable ra sao?
String.prototype.padStart và padEnd của ES2017 (2017) thay hàm đệm chuỗi thủ công ra sao, và bạn sẽ so sánh giá trị hiển thị trước sau với chuỗi Unicode thế nào?
Object.getOwnPropertyDescriptors từ ES2017 (2017) giúp sao chép object có getter/setter khác Object.assign trước đó ra sao?
SharedArrayBuffer và Atomics được đưa vào ES2017 (2017); bạn sẽ phân biệt phần ngôn ngữ với các hạn chế triển khai của trình duyệt khi xây tính năng bộ nhớ chia sẻ ra sao?
Async iterators và for await...of của ES2018 (2018) thay vòng lặp đợi Promise theo cách thủ công như thế nào khi đọc dữ liệu từng phần?
Object rest/spread được chuẩn hóa ở ES2018 (2018); bạn sẽ chuyển một đoạn Object.assign cũ sang spread và kiểm tra nested objects vẫn bị chia sẻ thế nào?
Promise.prototype.finally của ES2018 (2018) giúp gom cleanup khỏi hai nhánh then/catch như thế nào, và lỗi phát sinh trong finally ảnh hưởng kết quả ra sao?
Named capturing groups trong RegExp của ES2018 (2018) thay cách dùng chỉ số nhóm trước đó như thế nào để mã ổn định khi mẫu thay đổi?
Lookbehind assertions trong RegExp của ES2018 (2018) cho phép rút gọn thao tác tách tiền tố như thế nào, và bạn kiểm tra tính tương thích engine cũ ra sao?
Cờ /s hay dotAll của ES2018 (2018) thay các mẫu dùng [\s\S] để khớp ký tự xuống dòng ra sao, và bạn xây trường hợp hồi quy nào?
Unicode property escapes trong RegExp ES2018 (2018) thay danh sách khoảng mã ký tự thủ công như thế nào khi kiểm tra chữ cái nhiều ngôn ngữ?
Array.prototype.flat và flatMap trong ES2019 (2019) thay lệnh reduce/concat phổ biến ra sao, và những khác biệt nào xuất hiện với array có phần tử khuyết?
Object.fromEntries từ ES2019 (2019) cho phép dựng object từ cặp khóa/giá trị thế nào, và bạn bảo toàn hành vi khi pipeline trước dùng reduce?
String.prototype.trimStart và trimEnd từ ES2019 (2019) thay trimLeft/trimRight không chuẩn trước đó ra sao, và bạn lập kế hoạch polyfill cho engine cũ thế nào?
Optional catch binding của ES2019 (2019) cho phép catch không khai báo biến lỗi; khi chỉnh code cũ bạn sẽ tránh bỏ mất thông tin chẩn đoán cần thiết ra sao?
ES2019 (2019) yêu cầu Array.prototype.sort ổn định; bạn kiểm thử thứ tự các phần tử có cùng khóa trước sau khi nâng engine để tránh phụ thuộc không được bảo đảm cũ thế nào?
Khi dùng BigInt của ES2020 (2020) thay Number để chứa mã định danh lớn, bạn sẽ xử lý giới hạn phép toán trộn kiểu và serialize JSON như thế nào?
Optional chaining của ES2020 (2020) giúp thay các kiểm tra a && a.b trước đó ra sao khi a có giá trị 0, false hoặc chuỗi rỗng?
Nullish coalescing ?? của ES2020 (2020) khác toán tử || trong chọn cấu hình mặc định thế nào khi đầu vào là 0, false hoặc chuỗi rỗng?
Promise.allSettled được chuẩn hóa ở ES2020 (2020); bạn sẽ chuyển đoạn Promise.all dừng sớm khi lỗi sang báo cáo mọi kết quả mà vẫn giữ chỉ số đầu vào ra sao?
globalThis của ES2020 (2020) thay các nhánh kiểm tra window, global và self như thế nào để chia sẻ mã chạy nhiều môi trường?
Dynamic import() từ ES2020 (2020) giúp tách tải module theo nhu cầu khác import tĩnh thế nào, và bạn xử lý lỗi tải ở runtime mới ra sao?
String.prototype.matchAll của ES2020 (2020) thay vòng RegExp.exec với cờ global như thế nào, và bạn kiểm tra vị trí nhóm capture cùng iterator trả về ra sao?
ES2020 (2020) bổ sung import.meta và export * as ns; bạn sẽ xác định khác biệt giữa metadata do host cung cấp và cú pháp module đã chuẩn hóa trước khi chuyển ứng dụng như thế nào?
String.prototype.replaceAll của ES2021 (2021) thay mẫu split/join hoặc regex global như thế nào, và các ký tự đặc biệt trong pattern gây khác biệt gì?
Promise.any và AggregateError trong ES2021 (2021) khác Promise.race trước đó ra sao khi kết quả đầu tiên là rejection hoặc toàn bộ request thất bại?
Logical assignment operators ??=, &&= và ||= của ES2021 (2021) khác cách ghi a = a ?? b trước đó thế nào khi getter hoặc setter có side effect?
Numeric separators 1_000_000 trong ES2021 (2021) cải thiện mã nguồn như thế nào và bạn kiểm tra các nơi vẫn cần chuỗi số thuần như JSON ra sao?
WeakRef và FinalizationRegistry của ES2021 (2021) ảnh hưởng cách viết cache theo vòng đời object thế nào, và tại sao không nên dựa vào thời điểm finalization để thực hiện nghiệp vụ?
Khi chuyển dữ liệu object sang class fields của ES2022 (2022), bạn sẽ đối chiếu thời điểm tạo instance fields với gán thuộc tính trong constructor trước đó như thế nào?
Private fields và private methods với dấu # trong ES2022 (2022) khác quy ước đặt tên _field hoặc closure cũ ra sao khi mã bên ngoài cố truy cập trực tiếp?
Static initialization blocks của class trong ES2022 (2022) thay logic khởi tạo static đặt bên ngoài class như thế nào, và thứ tự đánh giá nào cần kiểm tra?
Cú pháp #field in obj của ES2022 (2022) kiểm tra private brand khác in với tên thuộc tính string thế nào, và bạn chọn ví dụ trước sau nào?
Top-level await trong ES2022 (2022) ảnh hưởng thời điểm module phụ thuộc hoàn tất đánh giá như thế nào so với khởi tạo bất đồng bộ qua hàm riêng?
Object.hasOwn của ES2022 (2022) thay cách gọi Object.prototype.hasOwnProperty.call như thế nào khi object không có prototype hoặc ghi đè method?
Array.prototype.at của ES2022 (2022) cho phép lấy phần tử theo chỉ số âm thế nào, và bạn so sánh với arr[arr.length - 1] trên array rỗng ra sao?
Error cause trong ES2022 (2022) giúp giữ chuỗi nguyên nhân khi bọc exception thế nào so với chỉ nối chuỗi message của lỗi trước đó?
RegExp match indices với cờ /d của ES2022 (2022) thay cách tự suy ra vị trí capture thế nào, và bạn thiết kế kiểm thử hỗ trợ engine ra sao?
Array.prototype.toSorted và toReversed trong ES2023 (2023) khác sort/reverse sửa tại chỗ như thế nào khi dữ liệu được dùng bởi nhiều consumer?
Array.prototype.toSpliced và Array.prototype.with của ES2023 (2023) giúp tạo bản sao khi chỉnh mảng thế nào, và bạn kiểm tra phần tử lồng nhau vẫn dùng chung reference ra sao?
Array.prototype.findLast và findLastIndex từ ES2023 (2023) thay vòng duyệt ngược thủ công như thế nào và bạn giữ đúng ngữ nghĩa index ra sao?
Hashbang comments #! được chuẩn hóa ở ES2023 (2023); bạn sẽ thay cách xử lý dòng đầu file CLI bằng công cụ build cũ thế nào để tránh cú pháp không được nhận diện?
ES2023 (2023) cho phép hầu hết Symbol làm weak collection key; bạn sẽ phân biệt Symbol có thể sử dụng với trường hợp không hợp lệ trong WeakMap như thế nào?
Object.groupBy và Map.groupBy trong ES2024 (2024) khác reduce gom nhóm thủ công thế nào, và bạn chọn key string hay object ở tình huống nào?
Promise.withResolvers của ES2024 (2024) thay mẫu new Promise lưu resolve/reject ra ngoài thế nào, và bạn bảo vệ trạng thái tránh bị settle nhiều lần ra sao?
Resizable ArrayBuffer trong ES2024 (2024) thay mô hình buffer cố định trước đó như thế nào, và bạn xử lý view khi buffer co lại ra sao?
ArrayBuffer.prototype.transfer trong ES2024 (2024) cho phép di chuyển backing store khác sao chép byte thế nào, và bạn xác minh buffer cũ bị detached ra sao?
RegExp /v từ ES2024 (2024) bổ sung Unicode sets khác cờ /u cũ như thế nào, và bạn kiểm tra biểu thức giao, trừ và string properties ra sao?
String.prototype.isWellFormed và toWellFormed của ES2024 (2024) xử lý lone surrogate khác cách tự thay ký tự lỗi trước đó như thế nào?
Atomics.waitAsync của ES2024 (2024) cho phép chờ dữ liệu chia sẻ khác Atomics.wait đồng bộ thế nào, và bạn kiểm tra điều kiện môi trường hỗ trợ ra sao?
Iterator helpers của ES2025 (2025) cho phép iterator.map, filter và take xử lý lười thế nào so với Array.from rồi map trên toàn bộ dữ liệu?
Các Set methods union, intersection và difference của ES2025 (2025) thay code duyệt Set thủ công ra sao, và bạn kiểm tra thứ tự kết quả theo chuẩn thế nào?
Import attributes cùng JSON modules trong ES2025 (2025) khác việc fetch JSON hoặc dùng cơ chế bundler riêng trước đó thế nào, và bạn kiểm tra hỗ trợ host ra sao?
RegExp.escape từ ES2025 (2025) giúp tạo pattern từ input người dùng khác tự replace ký tự đặc biệt trước đó thế nào?
Inline modifier flags của RegExp ES2025 (2025) cho phép bật hoặc tắt cờ trong từng phần mẫu thế nào, và bạn sẽ chuyển các regex cũ ra sao?
Promise.try của ES2025 (2025) thay cách bọc lời gọi có thể throw hoặc trả Promise thế nào để chuẩn hóa đường xử lý lỗi?
Float16Array và các API DataView/Math liên quan trong ES2025 (2025) thay việc tự lượng tử hóa số thực như thế nào, và sai số cần kiểm tra ra sao?
Math.sumPrecise của ES2026 (2026) cải thiện việc cộng dãy Number có độ lớn rất khác nhau thế nào so với reduce((a,b) => a+b, 0)?
Iterator.concat của ES2026 (2026) ghép nhiều iterator lười khác cách trải tất cả phần tử vào array thế nào, và bạn sẽ xử lý iterator đã hết ra sao?
Array.fromAsync của ES2026 (2026) chuyển async iterable thành array như thế nào so với thu thập thủ công qua for await...of, và bạn kiểm tra lỗi giữa luồng ra sao?
Error.isError của ES2026 (2026) khác kiểm tra err instanceof Error khi lỗi đi qua realm hoặc iframe khác như thế nào?
Map.prototype.getOrInsert và getOrInsertComputed của ES2026 (2026) thay logic has/get/set trước đó ra sao khi giá trị hợp lệ trong Map là undefined?
Các phương thức getOrInsert trên WeakMap của ES2026 (2026) giúp thiết lập giá trị mặc định cho object key thế nào, và bạn đánh giá vòng đời khóa ra sao?
Uint8Array.prototype.toBase64 và Uint8Array.fromBase64 trong ES2026 (2026) thay cách xử lý binary bằng btoa/atob thế nào khi dữ liệu không phải text ASCII?
Các phương thức Uint8Array.prototype.toHex và Uint8Array.fromHex của ES2026 (2026) thay vòng chuyển từng byte sang chuỗi hex thủ công như thế nào?
Tham số context.source của JSON.parse reviver trong ES2026 (2026) giúp phục hồi giá trị số JSON có nhiều chữ số như thế nào trước khi Number làm tròn?
JSON.rawJSON và JSON.isRawJSON của ES2026 (2026) giúp giữ biểu diễn JSON primitive khác stringify thông thường thế nào, và bạn kiểm tra dữ liệu đầu vào ra sao?
Khi nâng từ ES2025 (2025) lên ES2026 (2026), bạn xây feature detection cho Array.fromAsync, Math.sumPrecise và Error.isError thế nào để hỗ trợ runtime chưa cập nhật?
Với ES2026 (2026), bạn phân biệt API được ghi trong ECMA-262 đã phê chuẩn với khả năng sẵn có thực tế trên phiên bản browser và Node.js cụ thể như thế nào?
Một nhóm dùng Babel để chuyển arrow function và class từ ES2015 (2015) xuống môi trường ES5 (2009); bạn phân biệt biến đổi cú pháp với polyfill Promise, Map và Symbol như thế nào?
Khi chuyển thư viện ES2015 (2015) sang ESM nhưng vẫn phục vụ script và CommonJS cũ, bạn kiểm tra đường export, module resolution và thay đổi hành vi this như thế nào?
Khi nâng runtime từ ES2018 (2018) lên ES2020 (2020) cho optional chaining và BigInt, bạn sẽ phân tích phần cần transpile và phần không thể polyfill đầy đủ bằng syntax transform ra sao?
Nếu code dùng Array.prototype.toSorted của ES2023 (2023) phải chạy trên engine chỉ hỗ trợ ES2020 (2020), bạn sẽ quyết định cách fallback mà không làm biến đổi mảng nguồn thế nào?
Khi chuyển các API xử lý Set thủ công từ ES2015 (2015) sang các Set methods của ES2025 (2025), bạn sẽ thiết lập bộ test so sánh kết quả trên engine cũ và mới ra sao?
Một dự án muốn dùng decorators ở cuối năm 2026; bạn sẽ phân biệt tính năng đề xuất ESNext chưa thuộc ES2026 với transpiler implementation và kế hoạch migration như thế nào?
Một dự án đề xuất dùng pipeline operator |> nhưng yêu cầu chỉ dựa vào ES2026 (2026); bạn sẽ giải thích tình trạng chưa chuẩn hóa và giải pháp viết mã tương đương thế nào?
Khi một đề xuất đã ở Stage 4 nhưng nhắm kỳ phát hành sau ES2026 (2026), bạn sẽ đặt nhãn ESNext thế nào để tài liệu không gán nhầm nó cho ES2026?
Trong đợt chuyển mã từ ES5 (2009) tới ES2026 (2026), bạn sẽ thiết kế bảng tính năng theo phiên bản, kiểm thử trước và sau, ràng buộc hỗ trợ runtime và đường lùi phù hợp như thế nào?
