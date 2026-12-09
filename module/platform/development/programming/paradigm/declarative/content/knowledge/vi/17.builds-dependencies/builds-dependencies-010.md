# Phát hiện chu kỳ, đầu vào ẩn và tác vụ không khai báo đầy đủ phụ thuộc

Một build khai báo mô tả các tác vụ cần thực hiện, dữ liệu mà chúng đọc, kết quả mà chúng tạo ra và quan hệ phụ thuộc giữa các tác vụ. Build engine dựa vào mô hình đó để lập đồ thị, xác định thứ tự hợp lệ, bỏ qua công việc đã cập nhật, chạy song song và tái sử dụng kết quả từ build cache.

Những khả năng này chỉ đáng tin khi đồ thị và hợp đồng đầu vào/đầu ra phản ánh đúng công việc thực tế. Một chu kỳ trong đồ thị khiến engine không thể tìm thứ tự thực thi hợp lệ. Một tác vụ đọc file, biến môi trường hoặc dữ liệu mạng nhưng không khai báo chúng sẽ khiến engine không biết khi nào cần chạy lại. Một tác vụ tạo file nhưng không khai báo output có thể làm tác vụ phía sau chạy trước, chạy thiếu hoặc dùng kết quả cũ.

Bài học này tập trung vào ba nhóm lỗi thường gặp:

- **Chu kỳ phụ thuộc:** các tác vụ hoặc module phụ thuộc lẫn nhau theo vòng.
- **Đầu vào ẩn:** kết quả phụ thuộc dữ liệu ngoài hợp đồng mà build engine không theo dõi.
- **Phụ thuộc chưa khai báo đầy đủ:** thiếu cạnh giữa producer và consumer, hoặc thiếu khai báo input/output của tác vụ.

Mục tiêu là xây dựng một đồ thị có thể lập lịch, một hợp đồng tác vụ đầy đủ và một build có thể tái lập. Engine chỉ có thể tối ưu an toàn những gì được mô tả rõ.

## 1. Build graph mô tả điều gì?

Một build thường gồm nhiều tác vụ (task/action), ví dụ:

- Biên dịch source.
- Sinh mã từ schema.
- Sao chép resource.
- Chạy kiểm thử.
- Đóng gói artifact.
- Tạo image container.
- Kiểm tra định dạng hoặc phân tích tĩnh.

Một tác vụ có thể cần output của tác vụ khác. Ví dụ, package cần class file do compile tạo ra; test cần class file và test resources; image container cần artifact đã đóng gói.

Ta mô hình hóa:

- **Node:** một tác vụ hoặc một action.
- **Edge:** quan hệ phụ thuộc giữa hai node.
- **Input:** dữ liệu tác vụ đọc.
- **Output:** dữ liệu tác vụ tạo.
- **Execution order:** thứ tự engine chọn để thỏa các quan hệ phụ thuộc.

Ví dụ:

~~~text
compile
   |
   v
test
   |
   v
package
   |
   v
container-image
~~~

Nếu package cần test thành công trước khi đóng gói, edge từ test đến package biểu diễn quan hệ đó. Engine không cần chạy mọi tác vụ theo thứ tự dòng lệnh; nó có thể chạy các nhánh độc lập song song, miễn là không vi phạm dependency.

### 1.1. Đồ thị có hướng không chu trình (DAG)

Build graph thường cần là một DAG (Directed Acyclic Graph):

- Directed: mỗi cạnh có hướng.
- Acyclic: không có đường đi nào quay lại node xuất phát.
- Graph: gồm node và edge.

Nếu A cần B hoàn tất trước, có thể biểu diễn cạnh B → A, nghĩa là B là prerequisite của A.

Một DAG luôn có ít nhất một thứ tự topo (topological order): một thứ tự tuyến tính trong đó mọi prerequisite xuất hiện trước tác vụ phụ thuộc nó.

Ví dụ:

~~~text
          compile-main
          /          \
         v            v
      unit-test    package-docs
         \            /
          v          v
             verify
~~~

unit-test và package-docs có thể chạy song song sau compile-main. verify chỉ chạy khi cả hai nhánh hoàn tất.

### 1.2. Đồ thị là mô hình lập lịch, không phải danh sách lệnh

Một script tuần tự có thể viết:

~~~text
1. compile
2. test
3. package
4. build-image
~~~

Một build graph mô tả quan hệ:

- test cần compile output.
- package cần compile output và có thể cần test pass theo policy.
- build-image cần artifact package.

Nếu hai tác vụ không phụ thuộc nhau, engine có thể thực hiện chúng song song. Nếu một tác vụ được gọi trực tiếp nhưng prerequisite chưa được chạy, engine vẫn có thể đưa prerequisite vào graph.

Đây là điểm cốt lõi của build khai báo: mô tả quan hệ và hợp đồng dữ liệu để engine lập lịch, thay vì tự viết toàn bộ trình tự điều phối.

## 2. Các loại quan hệ phụ thuộc cần phân biệt

Từ “dependency” thường được dùng cho nhiều ý nghĩa khác nhau. Nếu không phân biệt, đồ thị có thể bị thiếu cạnh hoặc có cạnh thừa.

| Quan hệ | Ý nghĩa | Ví dụ |
|---|---|---|
| Task dependency | Tác vụ B cần tác vụ A hoàn thành | package phụ thuộc compile |
| Data dependency | Tác vụ B đọc output do A tạo | verify đọc generated-index.json |
| Ordering constraint | A phải chạy trước B nếu cả hai được chọn | publish chạy sau test |
| Module/project dependency | Module sử dụng API hoặc artifact của module khác | app phụ thuộc core |
| Tool/plugin dependency | Build cần compiler hoặc plugin cụ thể | Java toolchain, code generator |
| External dependency | Build cần thư viện hoặc artifact ngoài | Maven/Gradle dependency |

Một data dependency thường cần được biểu diễn thành task dependency để engine biết producer phải chạy trước consumer. Nhưng không phải mọi thứ tự đều là data dependency.

### 2.1. Data dependency

Giả sử task generateSchema tạo schema.json, task validateSchema đọc file đó. Quan hệ đúng là validateSchema cần output của generateSchema.

Nếu chỉ ghi đường dẫn file trong task validateSchema nhưng không liên kết với producer, engine có thể không biết cần chạy generateSchema trước.

### 2.2. Ordering constraint

Có khi hai tác vụ không trao đổi file nhưng cần thứ tự vì quy trình:

- Kiểm thử phải hoàn tất trước khi publish.
- Cleanup phải chạy sau khi đóng gói.
- Một tác vụ báo cáo cần chạy cuối cùng.

Ordering constraint chỉ mô tả thứ tự giữa các tác vụ đã được đưa vào graph. Nó không nhất thiết kéo tác vụ prerequisite vào graph.

### 2.3. Dependency của module khác dependency của task

Một module Java có thể phụ thuộc API của module khác. Quan hệ này tác động đến compile classpath, module graph và build order.

Task graph lại mô tả các hành động như compile, test và package. Hai đồ thị có liên quan nhưng không đồng nhất.

Ví dụ, module app phụ thuộc module core. Build tool có thể suy ra compile của app cần artifact/classes của core. Nhưng dependency module không có nghĩa mọi task của core phải chạy trước mọi task của app.

## 3. Chu kỳ phụ thuộc là gì?

Chu kỳ xảy ra khi một node phụ thuộc trực tiếp hoặc gián tiếp vào chính nó.

Ví dụ đơn giản:

~~~text
A -> B -> C -> A
~~~

Nếu A cần B, B cần C và C lại cần A, không có node nào có thể bắt đầu mà vẫn thỏa toàn bộ quan hệ.

Ví dụ build:

- compile-app cần generated-api.
- generate-api cần compile-app để tải một class.
- Hai tác vụ tạo thành vòng phụ thuộc.

Một ví dụ khác ở cấp module:

~~~text
web-module -> domain-module
domain-module -> persistence-module
persistence-module -> web-module
~~~

Đây là vòng phụ thuộc module. Chia package khác nhau không tự giải quyết được nếu dependency vẫn quay vòng.

### 3.1. Chu kỳ trực tiếp và gián tiếp

Chu kỳ trực tiếp:

~~~text
A -> A
~~~

Một tác vụ khai báo chính nó là prerequisite.

Chu kỳ gián tiếp:

~~~text
A -> B -> C -> D -> B
~~~

A dẫn tới một vòng nằm giữa B, C và D. Node A không nhất thiết nằm trong chu kỳ; phần chu kỳ là strongly connected component gồm B, C, D.

### 3.2. Vì sao không có thứ tự topo?

Giả sử A cần B trước, B cần C trước và C cần A trước.

- Nếu bắt đầu A, phải chờ B.
- Nếu bắt đầu B, phải chờ C.
- Nếu bắt đầu C, phải chờ A.

Không có node nào có indegree bằng 0 trong phần chu kỳ. Do đó, không thể lấy ra một thứ tự topo bao phủ toàn bộ graph.

Một build engine có thể phát hiện vòng và báo dependency cycle thay vì chạy một thứ tự tùy tiện. Chạy tùy tiện sẽ vi phạm hợp đồng do build khai báo.

## 4. Phát hiện chu kỳ trong đồ thị

Có hai thuật toán phổ biến để phát hiện chu kỳ trong đồ thị có hướng: DFS với trạng thái thăm và thuật toán Kahn dựa trên indegree. Cả hai có độ phức tạp tuyến tính theo số node và edge, tức O(V + E).

### 4.1. DFS với ba trạng thái

Mỗi node có thể được đánh dấu:

- WHITE: chưa thăm.
- GRAY: đang nằm trên đường DFS hiện tại.
- BLACK: đã duyệt xong.

Khi DFS gặp một node GRAY, có cạnh quay lại một node đang ở trong stack; đó là chu kỳ.

Pseudo-code:

~~~text
visit(node):
    mark node GRAY

    for each neighbor:
        if neighbor is GRAY:
            report cycle
        else if neighbor is WHITE:
            visit(neighbor)

    mark node BLACK
~~~

Để in được đường chu kỳ, thuật toán có thể lưu parent hoặc stack hiện tại. Diagnostic tốt nên chỉ ra chuỗi node tạo thành vòng, ví dụ:

~~~text
compileApp
  -> generateApi
  -> compileSupport
  -> compileApp
~~~

### 4.2. Thuật toán Kahn

Thuật toán Kahn:

1. Tính indegree của từng node.
2. Đưa mọi node có indegree 0 vào hàng đợi.
3. Lấy một node ra và thêm vào thứ tự kết quả.
4. Giảm indegree của các node phụ thuộc vào node đó.
5. Khi indegree của node nào về 0, đưa node đó vào hàng đợi.
6. Lặp đến khi hàng đợi rỗng.

Nếu số node trong kết quả nhỏ hơn tổng node ban đầu, graph còn chu kỳ.

~~~text
queue = all nodes with indegree 0
ordered = []

while queue is not empty:
    node = queue.remove()
    ordered.add(node)

    for each dependent of node:
        indegree[dependent] -= 1
        if indegree[dependent] == 0:
            queue.add(dependent)

if ordered.size != nodeCount:
    report cycle
~~~

Kahn hữu ích để tìm một thứ tự topo. DFS thường thuận tiện để truy vết một đường chu kỳ cụ thể.

### 4.3. Strongly connected components

Nếu cần tìm tất cả vùng có chu kỳ, có thể dùng thuật toán strongly connected components (SCC), chẳng hạn Tarjan hoặc Kosaraju.

Một thành phần liên thông mạnh có từ hai node trở lên tạo ra một chu kỳ. Một node đơn lẻ cũng tạo chu kỳ nếu có self-loop.

SCC giúp báo nhiều nhóm phụ thuộc vòng trong một graph lớn thay vì chỉ dừng ở chu kỳ đầu tiên.

## 5. Phân biệt chu kỳ task graph, module graph và runtime call graph

Không phải mọi vòng tham chiếu đều là lỗi build.

### 5.1. Chu kỳ task graph

Ví dụ task compile cần task generate, nhưng task generate lại phụ thuộc compile. Build engine không thể lập lịch hai task.

### 5.2. Chu kỳ module/build dependency

Module A phụ thuộc artifact của B, trong khi B phụ thuộc artifact của A. Build reactor hoặc module graph có thể không xác định được thứ tự build.

Một số hệ thống cho phép tham chiếu kiểu giữa các class trong cùng một module; điều đó không giống chu kỳ module dependency. Vấn đề xuất hiện khi các đơn vị build tách biệt cần artifact của nhau theo vòng.

### 5.3. Chu kỳ trong source code

Hai class trong cùng module có thể tham chiếu nhau:

~~~java
class Customer {
    private List<Order> orders;
}

class Order {
    private Customer customer;
}
~~~

Đây là quan hệ kiểu dữ liệu trong source, không nhất thiết tạo chu kỳ task graph. Compiler có thể biên dịch chúng trong cùng một compilation unit/module.

Tuy nhiên, vòng tham chiếu giữa module hoặc package có thể báo hiệu thiết kế domain bị phụ thuộc hai chiều và làm khó việc chia module.

### 5.4. Chu kỳ runtime call

Service A gọi B, B gọi lại A có thể là vòng gọi runtime. Nó có thể gây recursion hoặc coupling, nhưng không đồng nghĩa build graph có chu kỳ.

Cần xác định đúng graph đang phân tích: task, module, artifact, type hay lời gọi runtime.

## 6. Nguyên nhân thường gặp tạo chu kỳ

- Hai task khai báo dependsOn lẫn nhau.
- Task tổng hợp và task con cùng phụ thuộc nhau.
- Generator cần compile output, trong khi compile lại cần output generator.
- Hai module cùng import và build artifact của nhau.
- Plugin thêm dependency ngầm giữa task do nhiều plugin quản lý.
- Một task cleanup được cấu hình làm prerequisite của task tạo lại chính output đó.
- Tách module theo package nhưng không tách đúng chiều phụ thuộc.
- Dùng ordering constraint để bù cho một data dependency bị mô hình hóa sai.

Ví dụ task graph:

~~~kotlin
tasks.register("compileApp") {
    dependsOn("generateApi")
}

tasks.register("generateApi") {
    dependsOn("compileApp")
}
~~~

Hai task phụ thuộc lẫn nhau. Không có thứ tự thực thi hợp lệ.

### 6.1. Task tổng hợp và task con

Giả sử verifyAll phụ thuộc verifyUnit và verifyIntegration. Nếu verifyUnit lại phụ thuộc verifyAll, vòng được tạo:

~~~text
verifyAll -> verifyUnit -> verifyAll
          \
           -> verifyIntegration
~~~

Task tổng hợp nên phụ thuộc các task con theo một chiều. Task con không nên gọi ngược task tổng hợp chỉ để bảo đảm "build đầy đủ".

### 6.2. Code generation và compile

Một chu kỳ phổ biến:

- compile cần source generated.
- generator cần class đã compile để chạy.
- Generator lại nằm trong cùng module đang compile.

Cách tháo gỡ có thể là:

- Chuyển generator thành tool/module riêng đã build trước.
- Đưa schema hoặc metadata làm input trực tiếp cho generator.
- Tách annotation processor chạy trong compile pipeline thay vì một task generator độc lập cần compile output của chính module.
- Chia bước compile thành module bootstrap và module chính nếu kiến trúc thực sự cần.

Giải pháp phải làm rõ prerequisite thực tế, không chỉ đổi tên task.

## 7. Cách tháo gỡ chu kỳ mà không che giấu dependency

### 7.1. Chọn một chiều phụ thuộc

Một module lõi không nên phụ thuộc module giao diện nếu module giao diện đã phụ thuộc vào lõi.

Có thể tách hợp đồng chung:

~~~text
web-adapter -----> application-api
                       ^
                       |
domain-model ----------+
                       ^
                       |
persistence-adapter ---+
~~~

Nếu cả web và persistence cần dùng một abstraction, đặt abstraction ở module có ý nghĩa ổn định và không phụ thuộc ngược vào các adapter.

### 7.2. Tách module dùng chung

Nếu A và B cùng cần kiểu dữ liệu hoặc contract, có thể đưa phần dùng chung vào C:

~~~text
A -----> C <----- B
~~~

Không nên đưa toàn bộ implementation vào C chỉ để phá vòng. Module chung nên chứa API, model hoặc contract thực sự được chia sẻ.

### 7.3. Chia task theo các pha có input/output rõ

Thay vì một generator vừa đọc class đã compile vừa tạo source cho chính compilation đó, có thể tách:

~~~text
schema-source
      |
      v
generate-api
      |
      v
compile-main
      |
      v
package
~~~

Nếu generator cần metadata từ code, hãy cân nhắc annotation processing hoặc một pha bootstrap độc lập. Định nghĩa rõ input nào có sẵn trước compile.

### 7.4. Dùng ordering constraint đúng mục đích

Trong Gradle, các quan hệ phổ biến khác nhau:

| API | Ý nghĩa |
|---|---|
| dependsOn | Thêm prerequisite vào task graph |
| mustRunAfter | Nếu cả hai task được chọn, yêu cầu task này chạy sau task kia |
| shouldRunAfter | Gợi ý thứ tự ưu tiên khi khả thi |
| finalizedBy | Đăng ký task finalizer chạy sau task được finalize |

mustRunAfter không kéo task được nhắc tới vào graph. Nếu B cần file do A tạo, chỉ dùng mustRunAfter không đủ để mô tả data dependency. Dùng dependsOn hoặc provider output phù hợp.

Không nên thay dependsOn bằng ordering constraint để làm biến mất lỗi cycle. Điều đó có thể khiến consumer chạy mà producer không được chọn.

## 8. Đầu vào ẩn là gì?

Đầu vào ẩn (hidden input) là dữ liệu có ảnh hưởng đến kết quả task nhưng không được khai báo trong hợp đồng input mà build engine theo dõi.

Ví dụ task tạo file cấu hình:

~~~kotlin
@TaskAction
fun generate() {
    val version = System.getenv("APP_VERSION") ?: "dev"
    outputFile.get().asFile.writeText(version)
}
~~~

Nếu task không khai báo APP_VERSION là input, build engine có thể cho rằng input của task không đổi dù biến môi trường đã thay đổi. Task có thể bị đánh dấu UP-TO-DATE hoặc dùng cache entry được tạo với giá trị khác.

Một task khai báo input đầy đủ:

~~~kotlin
@get:Input
abstract val appVersion: Property<String>

@get:OutputFile
abstract val outputFile: RegularFileProperty

@TaskAction
fun generate() {
    outputFile.get().asFile.writeText(appVersion.get())
}
~~~

Cấu hình:

~~~kotlin
tasks.register<GenerateVersionFile>("generateVersionFile") {
    appVersion.set(
        providers.environmentVariable("APP_VERSION").orElse("dev")
    )
    outputFile.set(
        layout.buildDirectory.file("generated/version.txt")
    )
}
~~~

Giá trị biến môi trường được đưa qua Provider vào property có annotation @Input. Khi giá trị thay đổi, input snapshot của task có thể phản ánh thay đổi đó.

## 9. Các loại đầu vào ẩn thường gặp

| Nguồn | Ví dụ | Cách mô hình hóa |
|---|---|---|
| Environment variable | APP_VERSION, FEATURE_FLAG | Provider hoặc task property @Input |
| System property | user.language, custom.mode | Đọc thành input rõ ràng |
| File cấu hình | config.yml, schema.json | @InputFile hoặc @InputFiles |
| Nội dung thư mục | template files, migration scripts | File collection input |
| Toolchain | JDK, compiler, native tool | Khai báo toolchain và version |
| Dependency | JAR, plugin, compiler classpath | Dependency configuration/classpath input |
| Thời gian | Date.now, current timestamp | Tránh dùng hoặc truyền giá trị như input có chủ đích |
| Randomness | Random không seed | Seed xác định hoặc loại bỏ |
| Locale/timezone | định dạng ngày, số | Khai báo locale/timezone |
| Git metadata | branch, commit, dirty state | Đưa giá trị cần dùng thành input rõ |
| Network | API, URL mutable, latest artifact | Tải thành artifact input có version/checksum |
| Filesystem state | file ngoài project, directory listing | Khai báo file collection hoặc loại bỏ phụ thuộc |
| User home | cấu hình local, credential | Không để build phụ thuộc ngoài hợp đồng |

### 9.1. Biến môi trường

Task đọc biến môi trường trực tiếp bên trong action dễ tạo đầu vào ẩn. Nên lấy giá trị qua Provider ở cấu hình và gán vào property được khai báo là input.

Nếu biến môi trường chứa secret, không nên đưa secret thô vào log hoặc build cache key một cách thiếu kiểm soát. Cần đánh giá việc task có thực sự cần secret để build artifact hay không; thường nên tách thao tác publish/deploy có secret khỏi build artifact thuần.

### 9.2. System properties

Một task có thể đọc System.getProperty("user.language") và sinh file theo locale. Nếu locale không được khai báo, build trên máy khác có thể sinh nội dung khác mà engine không biết.

Đưa locale thành input rõ ràng hoặc cố định locale trong môi trường build.

### 9.3. File ngoài source tree

Task có thể đọc file trong home directory, thư mục tạm hoặc một đường dẫn tuyệt đối trên máy lập trình viên. Những file này không được theo dõi nếu không khai báo.

Nên đưa file vào project input hoặc khai báo file collection/property phù hợp. Nếu file là dữ liệu cá nhân hoặc local secret, không nên để nó âm thầm ảnh hưởng artifact dùng chung.

### 9.4. Network và dependency mutable

Tải URL trỏ đến latest, snapshot mutable hoặc API không version có thể làm cùng source tạo ra output khác theo thời điểm.

Giải pháp:

- Pin version cụ thể.
- Xác minh checksum hoặc signature khi phù hợp.
- Dùng repository có quy tắc immutable.
- Tải artifact thành input được quản lý.
- Tách bước download khỏi bước compile/generate.
- Tránh gọi API mutable trong task thuần build.

### 9.5. Thời gian và randomness

Nếu task chèn thời gian hiện tại vào generated file, hai build cùng source có thể tạo output khác. Nếu random không seed, output có thể thay đổi giữa các lần chạy.

Nếu timestamp hoặc randomness là yêu cầu nghiệp vụ, cần mô hình hóa giá trị đó rõ và quyết định task có được cache hay không. Nếu chỉ là metadata trang trí, hãy bỏ để giữ build reproducible.

### 9.6. Toolchain và thứ tự duyệt file

Cùng source có thể sinh output khác với JDK, compiler, formatter hoặc generator version khác. Toolchain là một phần của đầu vào.

Ngoài ra, thứ tự duyệt file từ filesystem hoặc Set không nên được giả định ổn định. Nếu output phụ thuộc thứ tự, hãy sắp xếp theo một khóa xác định.

## 10. Phụ thuộc chưa khai báo đầy đủ: thiếu cạnh producer-consumer

Giả sử generateConfig tạo build/generated/config.json, còn verifyConfig đọc file đó.

~~~text
generateConfig --writes--> config.json
verifyConfig   --reads---> config.json
~~~

Nếu build chỉ biết hai task độc lập, engine có thể chạy verifyConfig trước generateConfig hoặc chạy chúng song song.

Kết quả có thể là:

- File chưa tồn tại.
- Consumer đọc file cũ.
- Build chỉ chạy đúng khi vô tình có thứ tự từ lần chạy trước.
- Build thất bại ngẫu nhiên khi bật parallel execution.

Đường dẫn file giống nhau trong hai task không tự động đảm bảo engine suy ra quan hệ producer-consumer. Cần nối output provider của producer với input property của consumer hoặc khai báo task dependency rõ ràng.

### 10.1. Gradle: khai báo output và nối Provider

Task sinh file:

~~~kotlin
abstract class GenerateConfig : DefaultTask() {
    @get:OutputFile
    abstract val outputFile: RegularFileProperty

    @TaskAction
    fun generate() {
        val file = outputFile.get().asFile
        file.parentFile.mkdirs()
        file.writeText("{\"mode\":\"production\"}")
    }
}
~~~

Task đọc file:

~~~kotlin
abstract class VerifyConfig : DefaultTask() {
    @get:InputFile
    @get:PathSensitive(PathSensitivity.RELATIVE)
    abstract val inputFile: RegularFileProperty

    @TaskAction
    fun verify() {
        val file = inputFile.get().asFile
        check(file.exists()) {
            "Generated config is missing"
        }
        check(file.readText().contains("production")) {
            "Unexpected config mode"
        }
    }
}
~~~

Đăng ký và kết nối:

~~~kotlin
val generateConfig = tasks.register<GenerateConfig>("generateConfig") {
    outputFile.set(
        layout.buildDirectory.file("generated/config/app.json")
    )
}

tasks.register<VerifyConfig>("verifyConfig") {
    inputFile.set(generateConfig.flatMap { it.outputFile })
}
~~~

Khi input của verifyConfig lấy từ output property của task provider, Gradle có thể suy ra quan hệ producer-consumer và đưa generateConfig vào graph trước verifyConfig. Cách nối này thể hiện cả dữ liệu và dependency trong cùng một hợp đồng.

### 10.2. Gradle: khai báo dependsOn khi chỉ có tên task

Nếu không có Provider output để nối, có thể khai báo:

~~~kotlin
tasks.named("verifyConfig") {
    dependsOn("generateConfig")
}
~~~

Cách này tạo task dependency, nhưng vẫn cần khai báo input file cho verifyConfig nếu muốn up-to-date checking và build cache hoạt động chính xác.

dependsOn giải quyết thứ tự; @InputFile giải quyết hợp đồng dữ liệu. Hai việc có liên quan nhưng không thay thế nhau.

### 10.3. Cách viết dễ gây lỗi

~~~kotlin
tasks.register("verifyConfig") {
    doLast {
        val file = file("build/generated/config/app.json")
        check(file.exists())
    }
}
~~~

Nếu không khai báo input và không liên kết producer, Gradle không có đủ thông tin để theo dõi dữ liệu task thực sự đọc. File có thể tồn tại từ build cũ và che giấu dependency thiếu.

## 11. Khai báo task inputs và outputs trong Gradle

Gradle dùng property annotation để hiểu task đọc và ghi dữ liệu nào. Các annotation phổ biến:

| Annotation | Mục đích |
|---|---|
| @Input | Giá trị scalar hoặc property ảnh hưởng kết quả |
| @InputFile | Một file đầu vào |
| @InputFiles | Tập file đầu vào |
| @Classpath | Classpath đầu vào với normalization phù hợp |
| @CompileClasspath | Compile classpath đầu vào |
| @OutputFile | Một file được tạo |
| @OutputDirectory | Một thư mục output |
| @Nested | Object chứa các property được khai báo tiếp |
| @Internal | Property không được dùng làm task input/output |
| @Optional | Input có thể không có giá trị |
| @PathSensitive | Quy định mức độ đường dẫn file ảnh hưởng fingerprint |

Task có input/output đầy đủ giúp Gradle xác định:

- Task có thể bỏ qua vì output đã cập nhật hay không.
- Input nào thay đổi khiến task phải chạy lại.
- Có thể tái sử dụng output từ build cache hay không.
- Những tác vụ nào có thể chạy song song an toàn.

### 11.1. Scalar input

~~~kotlin
@get:Input
abstract val targetVersion: Property<String>
~~~

Nếu targetVersion ảnh hưởng output, nó cần là input. Thay đổi targetVersion phải làm task được xem là out-of-date.

### 11.2. File input

~~~kotlin
@get:InputFile
@get:PathSensitive(PathSensitivity.RELATIVE)
abstract val schemaFile: RegularFileProperty
~~~

Task đọc một schema file. PathSensitivity.RELATIVE cho phép fingerprint dựa trên đường dẫn tương đối theo quy tắc normalization thay vì phụ thuộc tuyệt đối vào vị trí checkout. Chọn normalization phải dựa trên việc path có ảnh hưởng semantics hay không.

### 11.3. File collection input

~~~kotlin
@get:InputFiles
@get:PathSensitive(PathSensitivity.RELATIVE)
abstract val sourceFiles: ConfigurableFileCollection
~~~

Nếu task đọc nhiều template hoặc source file, phải khai báo tập file. Khi file được thêm, xóa hoặc nội dung đổi, input snapshot cần phản ánh thay đổi.

Nếu thứ tự file ảnh hưởng output, task phải định nghĩa và áp dụng thứ tự ổn định; khai báo collection không tự làm cho logic duyệt file có tính xác định.

### 11.4. Classpath input

Compiler hoặc code generator có thể đọc classpath. Dùng loại input classpath phù hợp giúp Gradle áp dụng normalization cho classpath thay vì xem nó như một tập file tùy ý.

Chọn @Classpath hay @CompileClasspath theo semantics: task cần toàn bộ nội dung classpath hay chỉ API compile-time. Không dùng @Internal để che một classpath thực sự ảnh hưởng kết quả.

### 11.5. Output ownership

Mỗi task nên có quyền sở hữu rõ ràng với output của nó. Hai task cùng ghi vào một thư mục hoặc file có thể gây race condition, ghi đè lẫn nhau hoặc khiến incremental cleanup không chính xác.

Nếu nhiều task tạo file, nên dùng thư mục con riêng hoặc một task tổng hợp làm chủ output cuối cùng.

## 12. Output không khai báo cũng tạo ra lỗi

Thiếu output declaration khiến engine không biết task tạo ra gì.

Hậu quả:

- Task có thể không được up-to-date checking đúng.
- Build cache không thể lưu/khôi phục đầy đủ kết quả.
- Task khác không thể nhận output provider rõ ràng.
- File cũ có thể tồn tại sau khi source bị xóa.
- Hai task có thể ghi đè output mà engine không phát hiện.
- Clean task có thể xóa nhầm hoặc bỏ sót artifact.

Ví dụ task sinh nhiều file:

~~~kotlin
@get:OutputDirectory
abstract val outputDirectory: DirectoryProperty
~~~

Nếu task sinh các file vào output directory, khai báo output directory giúp Gradle theo dõi kết quả và quản lý trạng thái task.

### 12.1. Xóa output cũ khi input biến mất

Giả sử lần đầu generator tạo:

~~~text
generated/
  A.java
  B.java
  C.java
~~~

Sau đó source C bị xóa. Nếu task chỉ ghi A.java và B.java mà không dọn output cũ theo cách đúng, C.java có thể còn sót và được compile như thể nó vẫn hợp lệ.

Task nên có output directory riêng và tạo output theo trạng thái đầy đủ hiện tại, hoặc xóa/recreate output directory theo quy tắc an toàn. Không ghi vào thư mục source do người dùng quản lý.

### 12.2. Output không nên phụ thuộc đường dẫn ngoài build directory một cách tùy tiện

Đưa generated file vào thư mục build chuyên biệt giúp clean, cache và incremental build quản lý tốt hơn. Tránh ghi đè source hoặc file người dùng chỉnh sửa.

## 13. Đầu vào ẩn làm hỏng up-to-date checking và build cache

Build engine thường so sánh snapshot của input và output để quyết định có cần chạy task hay không. Build cache có thể dùng fingerprint của task implementation và inputs để tìm kết quả đã tạo trước đó.

Nếu task đọc một đầu vào không khai báo, fingerprint không đại diện cho toàn bộ nguyên nhân tạo output.

Ví dụ:

- Lần 1 APP_VERSION=1.0, task sinh version.txt.
- Lần 2 APP_VERSION=2.0 nhưng input không khai báo.
- Gradle thấy các input đã biết không đổi và output vẫn tồn tại.
- Task có thể bị coi là UP-TO-DATE, version.txt vẫn chứa 1.0.

Đây là kết quả sai dù task chạy đúng logic theo môi trường tại thời điểm gọi.

### 13.1. Cache key không thể bảo vệ dữ liệu mà engine không biết

Nếu output phụ thuộc biến môi trường, file ngoài hoặc response mạng nhưng các giá trị đó không được khai báo, build cache có thể trả output của một môi trường khác.

Khi đó, cache không sai theo hợp đồng mà task khai báo; hợp đồng task mới là không đầy đủ.

### 13.2. False positive và false negative

- **False positive về up-to-date:** engine cho rằng task không cần chạy nhưng thực tế input ẩn đã đổi.
- **False negative về up-to-date:** engine chạy lại dù kết quả không thể thay đổi, thường do khai báo input quá rộng hoặc normalization không phù hợp.
- **Cache miss không cần thiết:** input fingerprint chứa dữ liệu không liên quan như absolute path hoặc timestamp.
- **Cache hit sai:** input ảnh hưởng kết quả bị bỏ sót.

Mục tiêu là input contract chính xác: đủ mọi dữ liệu ảnh hưởng kết quả, không thêm những yếu tố không có ý nghĩa.

## 14. Hermetic build và build có thể tái lập

Một build hermetic cố gắng giới hạn kết quả vào tập input được khai báo và môi trường toolchain được kiểm soát. Cùng một tập input và cùng toolchain sẽ tạo kết quả xác định theo hợp đồng.

Không phải mọi dự án đều đạt hermeticity tuyệt đối, nhưng có thể tiến gần bằng cách:

- Khai báo source, resource, schema, template và config.
- Pin dependency version và checksum khi phù hợp.
- Cố định JDK, compiler và generator version.
- Không đọc file local ngoài project một cách ngầm định.
- Không tải nội dung mutable trong task compile.
- Tránh thời gian hiện tại và random không seed.
- Chuẩn hóa locale, timezone và encoding.
- Sắp xếp đầu vào trước khi sinh output.
- Không phụ thuộc thứ tự filesystem.
- Giữ output trong thư mục build do task sở hữu.

### 14.1. Reproducible build

Reproducible build nghĩa là cùng source và input được kiểm soát tạo ra output giống nhau theo tiêu chí đã định, thường bao gồm byte-for-byte artifact khi môi trường và quy trình được cố định.

Những yếu tố thường làm mất tính tái lập:

- Timestamp trong archive hoặc generated source.
- Đường dẫn tuyệt đối của máy build.
- Thứ tự file không ổn định.
- Locale hoặc timezone khác nhau.
- Dependency dùng version mutable.
- Compiler/toolchain khác version.
- Dữ liệu mạng thay đổi.
- Random seed không cố định.
- Nội dung build phụ thuộc Git working tree mà không khai báo.

### 14.2. Hermeticity và reproducibility không hoàn toàn đồng nghĩa

Một build có thể khai báo mọi input nhưng vẫn không reproducible nếu tool không deterministic. Một build có thể tình cờ cho output giống nhau trên hai máy dù còn đọc hidden input.

Hermeticity giúp kiểm soát nguồn dữ liệu; determinism giúp cùng input tạo cùng output. Cả hai cần thiết cho cache và độ tin cậy.

## 15. Dynamic dependencies và dependency discovery

Một số compiler hoặc tool chỉ biết dependency đầy đủ sau khi phân tích source. Ví dụ, C/C++ compiler có thể phát hiện header file được include trong quá trình compile.

Build system có thể hỗ trợ dynamic dependency discovery qua dependency file hoặc cơ chế tương tự. Khi đó, tool ghi lại những file thực sự được đọc; build engine dùng thông tin đó để biết khi nào cần chạy lại.

Điều quan trọng là dependency động phải được đưa trở lại mô hình build một cách đáng tin cậy. Nếu tool đọc header nhưng không báo dependency, thay đổi header có thể không kích hoạt compile lại.

### 15.1. Dependency file

Một compiler có thể tạo file mô tả target và các header phụ thuộc. Build tool đọc file này để bổ sung cạnh vào graph.

Luồng:

~~~text
source.c
   |
   v
compiler
   | \
   |  \--> object.o
   |
   +-----> dependencies.d
                |
                v
         build graph update
~~~

Tên và định dạng dependency file phụ thuộc compiler/build tool. Nguyên tắc chung là kết quả discovery phải được lưu và dùng cho lần build tiếp theo.

### 15.2. Dynamic dependency không phải giấy phép đọc tùy ý

Nếu task tải file từ network hoặc quét thư mục ngoài rồi dùng dữ liệu nhưng không ghi nhận chúng như input, build vẫn không đáng tin.

Dependency discovery cần có quy tắc, output rõ ràng và khả năng invalidation. Mọi dữ liệu ảnh hưởng output cần có đường trở lại task model.

## 16. Gradle: các quan hệ task thường dùng

Gradle phân biệt dependency với ordering constraint.

~~~kotlin
tasks.register("testAll") {
    dependsOn("testUnit", "testIntegration")
}

tasks.named("publish") {
    mustRunAfter("testAll")
}
~~~

testAll kéo hai task test vào graph. publish chỉ được sắp xếp sau testAll nếu cả hai đã được chọn vào graph; mustRunAfter không tự kéo testAll vào.

Một số quy tắc:

- dependsOn: prerequisite thực sự.
- mustRunAfter: thứ tự bắt buộc giữa các task được chọn.
- shouldRunAfter: thứ tự ưu tiên khi không xung đột với các constraint khác.
- finalizedBy: task finalizer được lên lịch sau task được finalize.

Không nên dùng mustRunAfter để thay cho dependency dữ liệu. Nếu publish cần artifact do package tạo ra, hãy khai báo artifact input/provider hoặc dependsOn package theo đúng hợp đồng.

### 16.1. Task dependency không đồng nghĩa mọi tác vụ phải chạy

Task có thể được đưa vào graph vì được chọn trực tiếp, vì dependency hoặc vì finalizer. Một ordering constraint không nhất thiết làm task được nhắc tới xuất hiện trong graph.

Điều này quan trọng khi phân tích vì sao task không chạy hoặc vì sao consumer không tìm thấy file.

### 16.2. Provider API giúp truyền dữ liệu và dependency

Khi consumer lấy output từ TaskProvider, Gradle có thể theo dõi producer. Đây là cách khai báo ưu tiên vì dữ liệu và quan hệ thực thi được nối với nhau.

Nếu chuyển output thành một đường dẫn File tĩnh quá sớm, thông tin về task producer có thể bị mất. Khi đó, cần bổ sung dependency rõ và vẫn khai báo input/output.

## 17. Maven: reactor và dependency giữa module

Maven reactor xây dựng thứ tự các project trong multi-module build dựa trên quan hệ project dependency và một số quan hệ build khác theo quy tắc Maven.

Ví dụ:

~~~text
parent
  |
  +-- domain
  |
  +-- persistence -> domain
  |
  +-- application -> domain
  |
  +-- web -> application, persistence
~~~

Reactor có thể xác định thứ tự build phù hợp từ các dependency giữa module. Nếu domain lại phụ thuộc web trong khi web phụ thuộc domain qua đường khác, project graph có thể tạo vòng và Maven không thể sắp xếp reactor theo dependency hợp lệ.

Cần phân biệt:

- Parent POM quản lý cấu hình/kế thừa.
- Dependency giữa module thể hiện artifact sử dụng.
- Plugin dependency cung cấp công cụ build.
- Lifecycle phase điều phối goal theo giai đoạn.
- Execution configuration quyết định goal chạy với tham số nào.

Một chu kỳ module không được giải quyết chỉ bằng cách đổi thứ tự khai báo module trong POM. Cần thay đổi quan hệ phụ thuộc hoặc tách contract.

## 18. Make, Ninja và Bazel: cùng nguyên tắc, khác mô hình

| Build system | Mô hình chính | Điểm cần chú ý |
|---|---|---|
| Make | Target và prerequisite | Dependency file và timestamp |
| Ninja | Build edge, input/output rõ | Thiết kế để thực thi graph nhanh |
| Gradle | Task graph và task properties | Provider, input/output annotations, up-to-date, cache |
| Maven | Lifecycle và reactor project graph | Module dependency và goal execution |
| Bazel | Action graph với input/output khai báo | Hermeticity, sandboxing và remote cache |

Tên API và cách phát hiện dependency khác nhau, nhưng nguyên tắc giống nhau:

1. Mọi prerequisite phải được biểu diễn.
2. Mọi input ảnh hưởng output phải được theo dõi.
3. Mọi output được tạo phải có chủ sở hữu.
4. Graph cần không có chu kỳ thực thi.
5. Cùng input/toolchain cần tạo kết quả xác định nếu muốn cache an toàn.

## 19. Kiểm thử tính đầy đủ của dependency

Một build chạy thành công một lần chưa chứng minh graph đầy đủ. Có thể file output cũ, thứ tự tình cờ hoặc cache che giấu dependency thiếu.

Nên kiểm thử bằng cách thay đổi từng loại input và quan sát tác vụ nào được chạy lại.

### 19.1. Clean build so với incremental build

Quy trình:

1. Xóa output build theo cách clean được hỗ trợ.
2. Chạy build đầy đủ và lưu artifact.
3. Thay đổi một input.
4. Chạy incremental build.
5. Chạy clean build từ cùng source/input mới.
6. So sánh artifact từ hai lần build.

Kết quả incremental cần tương đương clean build theo tiêu chí output của dự án.

### 19.2. Thay đổi input có chủ đích

Kiểm tra:

- Sửa source file.
- Thêm file source mới.
- Xóa file source.
- Sửa template hoặc schema.
- Đổi environment variable được khai báo.
- Đổi toolchain version.
- Đổi dependency version.
- Đổi cấu hình ảnh hưởng task.
- Sửa file generated producer output.

Xác nhận chỉ những task liên quan được chạy lại và các task consumer không dùng dữ liệu cũ.

### 19.3. Parallel execution

Chạy build với parallel execution để phát hiện producer-consumer edge bị thiếu hoặc hai task cùng ghi output.

Nếu build chỉ ổn khi chạy tuần tự, có thể graph đang dựa vào thứ tự tình cờ thay vì dependency thực sự.

### 19.4. Build cache

Kiểm tra:

- Build cache tắt và bật cho kết quả tương đương.
- Cache hit từ môi trường khác không làm sai output.
- Thay đổi input khai báo làm cache key thay đổi.
- Hidden input không thể làm cache hit sai.
- Output được restore đầy đủ.
- Xóa source làm generated output cũ được loại bỏ.

### 19.5. Kiểm thử cycle detection

Có thể tạo fixture graph nhỏ có:

- Không có cycle.
- Self-loop.
- Cycle hai node.
- Cycle nhiều node.
- Nhiều SCC độc lập.
- Node không liên quan đến cycle.

Xác nhận build tool báo được các task/module trong vòng và không đưa ra một execution order giả.

## 20. Chẩn đoán khi build có vấn đề

Khi build thất bại hoặc output cũ, hãy xác định graph và hợp đồng task trước khi sửa.

### 20.1. Khi gặp dependency cycle

1. Đọc diagnostic để lấy chuỗi task/module.
2. Xác định loại graph: task, module hay artifact.
3. Vẽ lại các cạnh theo hướng prerequisite → dependent.
4. Tìm cạnh nào không phản ánh nhu cầu dữ liệu thật.
5. Kiểm tra task tổng hợp, generator và plugin wiring.
6. Tách contract/module chung hoặc chia pha build.
7. Chạy lại graph và xác nhận không còn cycle.

Không nên xóa một cạnh chỉ để build chạy nếu consumer thực sự cần output của producer đó.

### 20.2. Khi task không chạy lại sau khi input đổi

1. Liệt kê tất cả file, property, environment và tool mà task đọc.
2. So sánh với input declaration.
3. Tìm đọc file qua đường dẫn tuyệt đối hoặc home directory.
4. Tìm System.getenv, System.getProperty, thời gian, locale và network.
5. Kiểm tra task có khai báo @Input/@InputFiles/@Classpath đúng không.
6. Kiểm tra Provider có được nối với task producer không.
7. Chạy lại với cache tắt để phân biệt cache issue và up-to-date issue.
8. Kiểm tra output có đúng nơi và thuộc đúng task không.

### 20.3. Khi task chạy trước producer

1. Xác định file hoặc giá trị consumer cần.
2. Tìm task tạo dữ liệu đó.
3. Nối producer output provider vào consumer input.
4. Nếu không thể nối provider, khai báo dependsOn.
5. Vẫn khai báo input để Gradle theo dõi fingerprint.
6. Kiểm tra khi bật parallel execution.

### 20.4. Khi output khác giữa hai máy

Kiểm tra:

- JDK và compiler version.
- Dependency lock/version/checksum.
- Locale, timezone và encoding.
- Absolute path.
- Environment variable và system property.
- Thứ tự file.
- Timestamp và random.
- Network artifact hoặc API mutable.
- Build plugin và generator version.

## 21. Checklist thiết kế một task đáng tin cậy

Trước khi đưa task vào build:

- [ ] Mỗi prerequisite thực sự đã được khai báo.
- [ ] Mọi file và property ảnh hưởng kết quả đã là input.
- [ ] Environment/system property được truyền thành input rõ ràng.
- [ ] Toolchain và classpath được quản lý.
- [ ] Output file/directory được khai báo.
- [ ] Output có một chủ sở hữu rõ ràng.
- [ ] Producer và consumer được nối qua Provider hoặc dependency.
- [ ] Task không đọc network hoặc file local ngoài hợp đồng.
- [ ] Thứ tự duyệt và nội dung output có tính xác định.
- [ ] Không có chu kỳ trong task/module graph.
- [ ] Clean và incremental build tạo kết quả tương đương.
- [ ] Parallel execution không tạo race condition.
- [ ] Build cache không trả kết quả từ input khác.
- [ ] Generated output cũ được dọn theo quy tắc an toàn.

## 22. Nguyên tắc ghi nhớ

Build engine lập lịch từ đồ thị dependency và quyết định chạy lại từ hợp đồng input/output. Chu kỳ làm mất khả năng tìm thứ tự topo. Cạnh producer-consumer bị thiếu khiến tác vụ có thể chạy sai thứ tự. Đầu vào ẩn khiến engine không biết kết quả phụ thuộc vào dữ liệu nào, từ đó up-to-date checking và build cache có thể đưa ra quyết định sai.

Hãy xác định đúng loại graph, phát hiện chu kỳ bằng diagnostic hoặc thuật toán đồ thị, mô hình hóa mọi input/output và nối task qua dependency có ý nghĩa. Giữ toolchain và môi trường ổn định, tránh dữ liệu mutable không khai báo và kiểm thử bằng clean, incremental, parallel cùng cache build.

**Build chỉ có thể lập lịch và tối ưu an toàn khi mọi phụ thuộc quan trọng đều hiện diện trong mô hình.** Một task hoàn thành thành công chưa chứng minh hợp đồng đã đầy đủ; cần kiểm tra cả khi input đổi, output bị xóa, tác vụ chạy song song và cache được dùng.
