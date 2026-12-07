# Kiểu hàm, quan hệ biến thiên và giới hạn của tính tổng quát

Trong lập trình hàm, một hàm không chỉ là đoạn mã có thể gọi mà còn là **một giá trị có kiểu**. Khi truyền hàm như tham số, trả hàm từ một hàm khác hoặc hợp thành nhiều phép biến đổi, ta cần biết **hàm nào có thể thay thế hàm nào**. Chẳng hạn, một hàm biết xử lý *mọi động vật* có thể dùng ở nơi chỉ yêu cầu xử lý *chó* không? Một hàm trả *chó* có thể thay thế hàm được yêu cầu trả *động vật* không? Vì sao Java dùng những cú pháp như **Function<? super T, ? extends R>**, còn TypeScript có tùy chọn **strictFunctionTypes**?

Các câu hỏi trên thuộc về **kiểu hàm và quan hệ biến thiên** (*variance*). Chúng không phải những mẹo cú pháp riêng lẻ; chúng bắt nguồn từ nguyên tắc **thay thế an toàn**: chỗ gọi hàm được quyền cung cấp những giá trị nào và được quyền kỳ vọng kết quả loại nào.

Bài học cũng xét **giới hạn của tính tổng quát**. Một hàm generic có thể tái sử dụng trên nhiều kiểu, nhưng điều đó không đồng nghĩa có thể thực hiện mọi thao tác, bảo đảm mọi bất biến, tránh mọi tác dụng phụ hoặc diễn đạt mọi quan hệ giữa kiểu tại runtime. Hệ kiểu giúp phát hiện nhiều lỗi trước khi chạy; **validation runtime, ranh giới I/O, chứng minh nghiệp vụ và test** vẫn cần thiết.

Nội dung thuộc chương **Kiểu và mô hình dữ liệu** của module **FUNCTIONAL_PROGRAMMING**. Ta kết nối kiểu hàm với tư duy pure function, immutable data, hàm bậc cao, hợp thành, generic abstractions và việc suy luận về tác dụng phụ. Các ví dụ chính dùng **TypeScript ở chế độ strict** và **Java 8+ với generics/functional interfaces**; bài tập bao gồm giải thích quyết định thiết kế chứ không chỉ chép code.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Đọc kiểu **A → B** và phân biệt kiểu đầu vào, kiểu kết quả, kiểu generic và kiểu của hàm bậc cao.
2. Giải thích **subtyping**, nguyên tắc thay thế và quan hệ giữa kiểu dữ liệu với hợp đồng của callback.
3. Chứng minh vì sao **tham số hàm biến thiên ngược** (*contravariant*) và **kết quả hàm biến thiên thuận** (*covariant*) trong một mô hình kiểu hàm an toàn.
4. Nhận biết **invariance** và lý do collection mutable thường không thể thay thế tự do theo quan hệ subtype.
5. Sử dụng TypeScript với **strictFunctionTypes** và phân biệt function property với method signature.
6. Dùng Java **Function, Predicate, Consumer, Supplier**, cùng các wildcard **? super** và **? extends**, để thiết kế HOF có tính tái sử dụng phù hợp.
7. Giải thích quy tắc **PECS — Producer Extends, Consumer Super** và tránh áp dụng nó như một công thức không xét chiều dữ liệu.
8. Hiểu **parametric polymorphism**, type inference, generic constraints và những thao tác mà một hàm generic không thể tự giả định.
9. Phân biệt bảo đảm tĩnh của TypeScript/Java với validation dữ liệu JSON, type erasure, casts, null và runtime effects.
10. Xây một pipeline nghiệp vụ bằng những function types tương thích, test các đường đi an toàn và chỉ rõ ranh giới cần kiểm chứng ngoài hệ kiểu.

## 1. Kiểu hàm nói điều gì?

### 1.1. Từ phép biến đổi toán học đến function type

Một hàm từ A sang B có thể ký hiệu:

\[
f:A\longrightarrow B
\]

Nghĩa là nếu ta cung cấp một giá trị đầu vào **thuộc A**, hàm được kỳ vọng trả một giá trị **thuộc B** (khi thực thi thành công theo hợp đồng). Ví dụ:

~~~typescript
const lengthOf = (text: string): number => text.length;
~~~

Kiểu của lengthOf là **(text: string) => number**, tương ứng **String → Number**. Chữ ký nói về **miền giá trị có thể nhận** và **hình dạng kết quả**, không nói lengthOf mất bao lâu hoặc có ghi log hay không.

### 1.2. Function types là những giá trị có thể truyền

~~~typescript
type TextToNumber = (text: string) => number;

function applyToText(
  text: string,
  operation: TextToNumber
): number {
  return operation(text);
}

const countLetters: TextToNumber =
  value => value.length;

console.log(applyToText("functional", countLetters)); // 10
~~~

**applyToText** là hàm bậc cao vì nhận một hàm khác. TypeScript dùng function type để kiểm tra việc truyền callback có tương thích không.

### 1.3. Kiểu hàm trả về hàm

~~~typescript
type Transform = (value: number) => number;
type TransformFactory = (factor: number) => Transform;

const multiplyBy: TransformFactory =
  factor => value => value * factor;

const triple = multiplyBy(3);
console.log(triple(5)); // 15
~~~

Ở đây **TransformFactory** nhận number và trả một **hàm khác**, chứ không trả number ngay lập tức. Có thể đọc thành:

~~~text
Transform:         Number -> Number
TransformFactory:  Number -> (Number -> Number)
~~~

Đọc đúng các dấu ngoặc là nền tảng để hiểu higher-order function và currying.

### 1.4. Kiểu của hàm không tự chứng minh purity

~~~typescript
let calls = 0;
const counted: (n: number) => number = n => {
  calls += 1;
  return n * 2;
};
~~~

**counted** có cùng kiểu với một hàm thuần túy n => n * 2, nhưng nó sửa biến calls. TypeScript và Java functional interface thông thường **không mã hóa tác dụng phụ vào kiểu hàm**. Hệ kiểu mô tả cấu trúc dữ liệu; muốn kiểm soát effects, ta cần thêm **kiến trúc, discipline, effect types chuyên biệt hoặc kiểm thử**.

### 1.5. Nhiều tham số và hình dạng lời gọi

~~~typescript
type Combine = (left: number, right: number) => number;

const add: Combine = (a, b) => a + b;
~~~

Hàm hai tham số **(A,B) → C** khác về hình dạng lời gọi so với **A → (B → C)**. Currying tạo một chuỗi hàm nhưng không làm hai chữ ký trở thành đồng nhất về type hoặc cách gọi. Có thể viết adapter nếu muốn chuyển đổi:

~~~typescript
function curry<A, B, C>(
  operation: (a: A, b: B) => C
): (a: A) => (b: B) => C {
  return a => b => operation(a, b);
}

console.log(curry(add)(4)(5)); // 9
~~~

## 2. Subtyping: khi nào một giá trị thay được giá trị khác?

### 2.1. Loại rộng và loại hẹp

Giả sử **Dog** là một loại **Animal**: mọi Dog đều có các đặc điểm cần thiết để sử dụng ở vị trí Animal, nhưng không phải mọi Animal đều là Dog.

~~~typescript
type Animal = Readonly<{
  name: string;
}>;

type Dog = Readonly<{
  name: string;
  breed: string;
}>;

const dog: Dog = {
  name: "Milo",
  breed: "Shiba"
};

const animal: Animal = dog; // Hợp lệ.
~~~

TypeScript có hệ kiểu **structural**: Dog tương thích với Animal vì Dog có mọi thuộc tính Animal yêu cầu. Trong Java, quan hệ subtype thường được khai báo bằng extends/implements. **Định nghĩa subtype ở mỗi ngôn ngữ khác nhau**, nhưng câu hỏi an toàn tương tự: caller có quyền dùng những gì sau khi thay thế?

### 2.2. Chiều gán dữ liệu thông thường

~~~typescript
const anotherAnimal: Animal = { name: "Turtle" };

// Không hợp lệ: Animal có thể thiếu breed.
// const unsafeDog: Dog = anotherAnimal;
~~~

Nếu nơi nhận cần Dog, nó có quyền truy cập breed. Một Animal bất kỳ không bảo đảm có breed, nên không được gán ngược một cách tự do.

### 2.3. Nguyên tắc thay thế phải xét hợp đồng

Nếu một hàm yêu cầu **Animal**, ta có thể đưa Dog vào. Nếu một hàm yêu cầu **Dog**, đưa Animal vào là không an toàn vì Animal có thể không có dữ liệu đặc trưng của Dog.

~~~typescript
function displayName(value: Animal): string {
  return value.name;
}

function displayBreed(value: Dog): string {
  return value.breed;
}

console.log(displayName(dog)); // Milo
// displayBreed(anotherAnimal); // Không đúng kiểu.
~~~

Nguyên tắc thay thế kiểu không có nghĩa mọi thay đổi đều bảo toàn nghiệp vụ: nếu subclass override hành vi sai hợp đồng, compiler có thể không phát hiện. **Subtyping cú pháp** là điều kiện hữu ích, chưa phải chứng minh đầy đủ của business invariants.

### 2.4. Ba quan hệ biến thiên cơ bản

| Khái niệm | Ý nghĩa ngắn | Trực giác |
| --- | --- | --- |
| **Covariance** | A <: B thì F<A> <: F<B> | Hướng quan hệ được giữ |
| **Contravariance** | A <: B thì F<B> <: F<A> | Hướng quan hệ đảo |
| **Invariance** | Không có chuyển đổi an toàn tự do theo hai hướng | Cả đọc và ghi có thể tạo xung đột |

Ký hiệu **A <: B** nghĩa là A là subtype của B theo hệ kiểu đang xét. **Variance phụ thuộc vào vị trí sử dụng kiểu trong một cấu trúc**, không phải một nhãn cố định gán cho mọi generic type.

### 2.5. Đặt câu hỏi đúng thay vì học thuộc mũi tên

Khi nhìn một API nhận callback:

- Caller sẽ **truyền cho callback những loại dữ liệu nào**?
- Callback được phép **nhận rộng** hơn hay bắt buộc phải **nhận hẹp** hơn?
- Caller sẽ dùng **giá trị kết quả** như loại nào?
- Callback được phép **trả hẹp** hơn hay **trả rộng** hơn?

Các câu trả lời trực tiếp dẫn đến quy tắc variance của kiểu hàm.

## 3. Vì sao đầu vào hàm ngược chiều, đầu ra cùng chiều?

### 3.1. Bối cảnh: nơi cần một hàm Dog → Animal

Giả sử một API cần:

\[
\mathrm{expected}:\mathrm{Dog}\rightarrow\mathrm{Animal}
\]

Nó sẽ **chỉ gọi callback với Dog**, sau đó **chỉ yêu cầu kết quả là Animal**.

Một hàm **Animal → Dog** có thể đáp ứng:

1. API đưa vào Dog. Vì Dog là Animal, hàm nhận Animal sử dụng được.
2. Hàm trả Dog. Vì Dog là Animal, API chấp nhận kết quả.

Đó là một cách thay thế an toàn: **nhận rộng hơn, trả hẹp hơn**.

### 3.2. Điều không an toàn

Một hàm **Dog → Dog** không thể luôn thay cho **Animal → Animal**: API ở vị trí yêu cầu Animal → Animal có quyền đưa **một Animal không phải Dog** vào, và hàm Dog → Dog có thể truy cập breed không tồn tại. Vấn đề ở đây là **kiểu tham số hẹp quá mức**.

Tương tự, một hàm **Dog → Animal** không thể luôn thay cho **Dog → Dog**, vì caller có quyền kỳ vọng kết quả có breed, nhưng hàm chỉ cam kết trả Animal.

### 3.3. Quy tắc tổng quát

Với A₁ <: A₂ và B₁ <: B₂, ta có quan hệ an toàn:

\[
(A_2\rightarrow B_1)\;<:\;(A_1\rightarrow B_2)
\]

Nói bằng lời:

- **Tham số đầu vào contravariant:** hàm nhận **kiểu rộng hơn** có thể thay hàm được yêu cầu nhận kiểu hẹp.
- **Giá trị trả về covariant:** hàm trả **kiểu hẹp hơn** có thể thay hàm được yêu cầu trả kiểu rộng.

Đây là lý do function types thường được mô tả là **contravariant ở đối số, covariant ở kết quả** trong các hệ kiểu hỗ trợ quan hệ này.

### 3.4. Sơ đồ chiều thông tin

~~~mermaid
flowchart LR
    A["Caller cung cấp Dog"] --> B["Hàm chấp nhận Animal"]
    B --> C["Hàm trả Dog"]
    C --> D["Caller dùng kết quả như Animal"]
~~~

Mũi tên ở bên trái phản ánh khả năng **nhận rộng**; mũi tên bên phải phản ánh khả năng **trả hẹp**. Đừng trộn chúng thành một quy tắc “hàm luôn covariant” hoặc “generic luôn invariant”.

### 3.5. Liên hệ với tiền điều kiện và hậu điều kiện

Theo trực giác của nguyên tắc thay thế:

- Hàm thay thế không được **đòi tiền điều kiện mạnh hơn** caller đã hứa.
- Hàm thay thế không được **cam kết hậu điều kiện yếu hơn** caller kỳ vọng.

Nhận Animal thay vì chỉ nhận Dog là **nới yêu cầu đầu vào**. Trả Dog thay vì Animal là **cam kết kết quả cụ thể hơn**.

Tuy nhiên, **kiểu tĩnh không tự mã hóa mọi tiền/hậu điều kiện nghiệp vụ**. Một hàm nhận Animal nhưng chỉ hoạt động nếu name không rỗng vẫn có thể thất bại với dữ liệu không hợp lệ; cần validation/contract và test.

## 4. TypeScript: function parameter contravariance

### 4.1. Bật chế độ kiểm tra phù hợp

Để quan sát luật này chính xác trong TypeScript, hãy bật **strict** hoặc ít nhất **strictFunctionTypes** trong tsconfig của project thực hành:

~~~json
{
  "compilerOptions": {
    "strict": true,
    "target": "ES2020",
    "module": "commonjs"
  }
}
~~~

Đây là **cấu hình minh họa**, không phải yêu cầu sửa tsconfig của module. Nếu strictFunctionTypes tắt, TypeScript có thể cho phép một số phép gán callback **bivariant**, làm mất lỗi biên dịch có giá trị học thuật.

### 4.2. Callback nhận Animal có thể dùng nơi chỉ gửi Dog

~~~typescript
type Animal = Readonly<{ name: string }>;
type Dog = Readonly<{ name: string; breed: string }>;

type Handler<T> = (value: T) => void;

const describeAnimal: Handler<Animal> = value => {
  console.log("Animal:", value.name);
};

const acceptDog: Handler<Dog> = describeAnimal;

acceptDog({ name: "Milo", breed: "Shiba" });
// Animal: Milo
~~~

**Handler<Animal>** biết xử lý bất kỳ Animal, vậy nó xử lý được Dog. Việc gán Handler<Animal> cho Handler<Dog> đi **ngược chiều quan hệ subtype dữ liệu**. Đây là contravariance.

### 4.3. Callback chỉ nhận Dog không phù hợp chỗ có thể gửi Animal

~~~typescript
const describeDog: Handler<Dog> = value => {
  console.log("Breed:", value.breed);
};

// Với strictFunctionTypes:
// const acceptAnimal: Handler<Animal> = describeDog;
// Lỗi kiểu: caller có thể đưa Animal thiếu breed.
~~~

Nếu cho phép gán, một caller có thể gọi acceptAnimal({name:"Turtle"}). Lúc đó callback dog-specific dùng breed trên một object không có breed. **Đó là lý do compiler từ chối**; không phải vì compiler “khó tính”.

### 4.4. Contravariance áp dụng cả với predicate

~~~typescript
type Predicate<T> = (value: T) => boolean;

const hasName: Predicate<Animal> =
  animal => animal.name.length > 0;

const checkDog: Predicate<Dog> = hasName;

console.log(
  checkDog({ name: "Milo", breed: "Shiba" })
); // true
~~~

Một Predicate<Animal> có thể kiểm tra Dog vì chỉ sử dụng dữ liệu từ Animal. Nhưng một Predicate<Dog> truy cập breed không thể được dùng an toàn khi API có quyền cung cấp Animal bất kỳ.

### 4.5. Đừng nhầm “được dùng nơi nhận Dog” với “trở thành Dog”

Khi một Handler<Animal> được gán vào Handler<Dog>, **thân hàm không thay đổi** và input thực tế được caller cung cấp vẫn là Dog. Chúng ta thay đổi **kiểu tham chiếu an toàn cho chỗ gọi**, không tạo biến thể hành vi mới.

### 4.6. Bảng chiều gán

| Nguồn | Đích | Với strictFunctionTypes | Lý do |
| --- | --- | --- | --- |
| Handler<Animal> | Handler<Dog> | Hợp lệ | Hàm xử lý được mọi Dog |
| Handler<Dog> | Handler<Animal> | Không hợp lệ | Có Animal không phải Dog |
| Predicate<Animal> | Predicate<Dog> | Hợp lệ | Input nhận rộng |
| Predicate<Dog> | Predicate<Animal> | Không hợp lệ | Input nhận quá hẹp |

Bảng này giả định **Handler và Predicate được khai báo bằng function type**, không phải những method signatures có quy tắc tương thích đặc biệt được bàn sau.

## 5. TypeScript: return covariance và hàm vừa nhận vừa trả

### 5.1. Factory tạo Dog có thể đáp ứng nơi cần Animal

~~~typescript
type Animal = Readonly<{ name: string }>;
type Dog = Readonly<{ name: string; breed: string }>;

type Factory<T> = () => T;

const makeDog: Factory<Dog> =
  () => ({ name: "Milo", breed: "Shiba" });

const makeAnimal: Factory<Animal> = makeDog;
console.log(makeAnimal().name); // Milo
~~~

Caller của makeAnimal chỉ đòi một **Animal**. Hàm makeDog trả **Dog**, đáp ứng đầy đủ cam kết đó. Vì vậy **Factory<Dog> → Factory<Animal>** theo cùng chiều subtype.

### 5.2. Hướng ngược lại không an toàn

~~~typescript
const makeGenericAnimal: Factory<Animal> =
  () => ({ name: "Turtle" });

// Không hợp lệ:
// const makeRequiredDog: Factory<Dog> = makeGenericAnimal;
~~~

Caller của Factory<Dog> có quyền đọc **breed**. Factory<Animal> chỉ hứa name, nên không thể thay thế.

### 5.3. Một hàm nhận rộng và trả hẹp

~~~typescript
type Transform<A, B> = (value: A) => B;

const animalToDog: Transform<Animal, Dog> = animal => ({
  name: animal.name,
  breed: "Unknown"
});

// Nơi sử dụng chỉ gọi với Dog và chỉ cần Animal.
const dogToAnimal: Transform<Dog, Animal> = animalToDog;

const result: Animal = dogToAnimal({
  name: "Milo",
  breed: "Shiba"
});
console.log(result.name); // Milo
~~~

Đây là ví dụ thuần túy về **tính tương thích kiểu**. Việc gán breed="Unknown" không có nghĩa đó là quy tắc nghiệp vụ phù hợp cho dữ liệu thú nuôi thật. Chỉ dùng dữ liệu giả để thấy hàm chấp nhận Animal và trả Dog đáp ứng yêu cầu Dog → Animal.

### 5.4. Công thức tổng hợp

Cho:

~~~text
Dog <: Animal

Đầu vào:
  (Animal -> void) <: (Dog -> void)

Đầu ra:
  (() -> Dog) <: (() -> Animal)

Cả đầu vào và đầu ra:
  (Animal -> Dog) <: (Dog -> Animal)
~~~

**Chú ý:** ký hiệu <: ở đây là quan hệ có thể thay thế an toàn trong bối cảnh kiểu hàm của TypeScript strict. Không phải tuyên bố rằng hai function objects bằng nhau hoặc có cùng side effects.

### 5.5. Trường hợp nhiều tham số

Với một hàm **(A,B) → C**, về nguyên tắc cả **A và B đều ở vị trí đầu vào contravariant**, còn **C covariant**. Tuy nhiên, số lượng tham số, tham số tùy chọn, rest parameters và overloads có các quy tắc tương thích bổ sung; không nên kiểm tra duy nhất chiều variance rồi kết luận mọi function type đều gán được.

## 6. TypeScript: method bivariance và giới hạn an toàn

### 6.1. Vì sao cùng hình dạng hàm mà compiler đôi khi cho phép ngược?

Trong TypeScript, tùy chọn **strictFunctionTypes** kiểm tra các function types thông thường theo hướng contravariant ở tham số, nhưng **method declarations (và constructor signatures) là ngoại lệ lịch sử**: method parameters vẫn có thể được đối chiếu theo cơ chế bivariant để tương thích với những API có sẵn.

~~~typescript
type Animal = Readonly<{ name: string }>;
type Dog = Readonly<{ name: string; breed: string }>;

interface AnimalMethod {
  handle(value: Animal): void;  // Method signature.
}

interface DogMethod {
  handle(value: Dog): void;
}

const onlyDogs: DogMethod = {
  handle(value) {
    console.log(value.breed.toUpperCase());
  }
};

// TypeScript có thể chấp nhận do method bivariance:
const apparentlyAnyAnimal: AnimalMethod = onlyDogs;

// Không gọi trường hợp này vì runtime thiếu breed:
// apparentlyAnyAnimal.handle({ name: "Turtle" });
~~~

**Một phép gán được compiler chấp nhận không chứng minh mọi lời gọi là an toàn runtime** khi hệ kiểu có ngoại lệ thực dụng. Đây là một giới hạn quan trọng khi thiết kế interface chứa callbacks.

### 6.2. Function-valued property có kiểm tra chặt hơn

~~~typescript
interface AnimalCallback {
  handle: (value: Animal) => void; // Function property.
}

interface DogCallback {
  handle: (value: Dog) => void;
}

const onlyDogsProperty: DogCallback = {
  handle: dog => console.log(dog.breed)
};

// Với strictFunctionTypes, không hợp lệ:
// const unsafe: AnimalCallback = onlyDogsProperty;
~~~

Nếu API cần bảo đảm an toàn contravariance cho callback, dùng **function-valued property** và bật strict là cách rõ ràng hơn so với dựa vào method bivariance.

### 6.3. Những nơi xuất hiện bivariant callbacks

Một số thư viện TypeScript dùng các kiểu callback có biến thiên hai chiều vì lý do lịch sử tương thích API. Khi gặp một **bivariance hack**, hãy hiểu đó là một **đánh đổi được thiết kế có chủ đích**, không phải định luật của kiểu hàm.

### 6.4. Structural typing và ép kiểu

Vì TypeScript chủ yếu dùng structural typing, một object có đủ field thường tương thích dù không khai báo extends. Ngược lại, **as Dog** hay **as any** có thể ép compiler tin một dạng dữ liệu mà runtime không có:

~~~typescript
const suspicious: unknown = { name: "Turtle" };

// Không an toàn nếu không validate:
// const forced = suspicious as Dog;
// console.log(forced.breed.toUpperCase());
~~~

**Type assertion không thêm field và không validate input**. Nó không phải cách sửa lỗi variance; cần mô hình hóa kiểu đúng hoặc kiểm tra runtime trước khi thu hẹp.

### 6.5. Các lựa chọn thiết kế thay thế

Nếu method cần xử lý mọi Animal, implement thật sự theo Animal thay vì nhận Dog. Nếu chính sách chỉ áp dụng cho Dog, để caller truyền Dog hoặc thêm **type guard/validation** rõ trước khi gọi. Không làm kiểu dữ liệu “trông tổng quát hơn” bằng cách ép kiểu rồi xử lý lỗi sau.

## 7. Java: functional interfaces và tính bất biến biến thiên của generics

### 7.1. Java không có cùng cú pháp function types như TypeScript

Từ Java 8, có thể truyền hành vi bằng **functional interfaces**. Những kiểu thường gặp:

| Kiểu Java | Phương thức | Ý nghĩa mô hình |
| --- | --- | --- |
| Function<T,R> | R apply(T value) | T → R |
| Predicate<T> | boolean test(T value) | T → boolean |
| Consumer<T> | void accept(T value) | T → void |
| Supplier<T> | T get() | () → T |
| BiFunction<T,U,R> | R apply(T t, U u) | (T,U) → R |
| UnaryOperator<T> | T apply(T value) | T → T |
| ToIntFunction<T> | int applyAsInt(T value) | T → int |

Ví dụ:

~~~java
import java.util.function.Function;

Function<String, Integer> length = String::length;
System.out.println(length.apply("Java")); // 4
~~~

Một Java lambda thường cần **target functional interface type** để compiler hiểu tham số và kết quả. Khả năng truyền hành vi rất hữu ích nhưng không có nghĩa Java generic type parameters tự suy ra quan hệ variance như function type thuần túy.

### 7.2. Java generics là invariant ở cách khai báo thông thường

Giả sử:

~~~java
interface Animal {
    String name();
}

final class Dog implements Animal {
    private final String name;
    private final String breed;

    Dog(String name, String breed) {
        this.name = name;
        this.breed = breed;
    }

    public String name() {
        return name;
    }

    public String breed() {
        return breed;
    }
}
~~~

**Dog implements Animal**, nhưng:

~~~java
java.util.function.Function<Animal, Dog> toDog =
    animal -> new Dog(animal.name(), "Unknown");

// Không hợp lệ: Java generics invariant.
// java.util.function.Function<Dog, Animal> adapted = toDog;
~~~

Mặc dù theo lý luận function subtyping **Animal → Dog** có thể thay cho **Dog → Animal**, Java không tự biến **Function<Animal,Dog>** thành **Function<Dog,Animal>** bằng gán trực tiếp. **Function<T,R> là một generic interface với type arguments invariant** ở mức gán tham chiếu trong Java.

Điều đó không phủ nhận variance của kiểu hàm; nó cho thấy **cơ chế biểu diễn subtype qua generic interface của Java** khác TypeScript, và Java thường thể hiện tính linh hoạt cần thiết bằng **bounded wildcards ở use-site**.

### 7.3. Nới API nhận function bằng wildcard

~~~java
static void useTransform(
        Dog dog,
        java.util.function.Function<
            ? super Dog, ? extends Animal
        > transform) {
    Animal result = transform.apply(dog);
    System.out.println(result.name());
}
~~~

Hợp đồng **? super Dog** cho biết function có thể nhận **Dog hoặc một supertype của Dog**. **? extends Animal** cho biết kết quả thuộc **Animal hoặc subtype của Animal**.

Do đó, có thể gọi:

~~~java
Dog dog = new Dog("Milo", "Shiba");

java.util.function.Function<Animal, Dog> animalToDog =
    a -> new Dog(a.name(), "Unknown");

useTransform(dog, animalToDog); // Hợp lệ.
~~~

Đây là cách Java diễn đạt **nhận rộng, trả hẹp** trong chữ ký nhận một Function.

### 7.4. Không đánh đồng wildcard với thay đổi kiểu thực của hàm

**Function<Animal,Dog>** vẫn là đối tượng có hợp đồng từ Animal tới Dog. Tham số method dùng wildcard để tuyên bố **nó chỉ cần một phần khả năng của hàm**: có thể apply trên Dog và nhận kết quả như Animal. Việc wildcard không tạo wrapper và không làm hàm biến đổi dữ liệu theo cách khác.

### 7.5. Java generic invariance cũng áp dụng với collection

~~~java
java.util.List<Dog> dogs =
    new java.util.ArrayList<Dog>();

// Không hợp lệ:
// java.util.List<Animal> animals = dogs;
~~~

Nếu gán được, người khác có thể thêm một Cat vào animals (vì Cat cũng là Animal), khiến List<Dog> chứa phần tử không phải Dog. Cấm gán trực tiếp bảo vệ khỏi tình huống đó.

Một cách đọc collection an toàn hơn:

~~~java
java.util.List<? extends Animal> animals = dogs;

for (Animal animal : animals) {
    System.out.println(animal.name());
}

// Không hợp lệ: không biết subtype phần tử thực tế.
// animals.add(new Dog("Other", "Shiba"));
~~~

Không thể tùy tiện thêm Dog vào **List<? extends Animal>** vì danh sách thực tế có thể là List<Cat>. Các phần tử Dog có thể vẫn là object mutable nếu class định nghĩa field có thể sửa; **? extends không biến object thành bất biến sâu**.

## 8. Java wildcards và quy tắc PECS

### 8.1. Producer Extends

Nếu một tham số container được dùng chủ yếu để **cung cấp** giá trị T cho ta đọc, có thể dùng:

~~~java
static void printAnimals(
        java.util.List<? extends Animal> source) {
    for (Animal item : source) {
        System.out.println(item.name());
    }
}
~~~

Gọi được với List<Dog>, List<Cat> hoặc List<Animal> nếu có quan hệ subtype tương ứng. **? extends Animal** là một kiểu wildcard upper-bounded; nó cho phép đọc phần tử dưới góc nhìn Animal.

### 8.2. Consumer Super

Nếu một container được dùng chủ yếu để **nhận thêm** Dog:

~~~java
static void addDog(
        java.util.List<? super Dog> target,
        Dog dog) {
    target.add(dog);
}
~~~

Cách này chấp nhận List<Dog>, List<Animal> hoặc List<Object> vì tất cả đều có thể lưu Dog. Khi đọc từ **List<? super Dog>**, ta chỉ chắc chắn giá trị có thể được xem là **Object**, không mặc định là Dog.

### 8.3. PECS không phải câu thần chú

**PECS: Producer Extends, Consumer Super** là mẹo ghi nhớ **theo cách tham số được API sử dụng**. Tên type parameter không đủ để xác định extends/super. Cần xét:

- Container nào **cung cấp** các phần tử để đọc?
- Container nào **nhận** những phần tử cần ghi?
- Một hàm nhận callback có **gửi T vào callback** hay **đọc T từ callback**?

Vì vậy Function<T,R> có **hai chiều**: nó *consume* T và *produce* R. Nếu một API cần áp dụng function lên dữ liệu T và nhận R, chữ ký thích hợp thường là:

~~~java
java.util.function.Function<? super T, ? extends R>
~~~

Nghĩa là ở phía **input**, function phải chấp nhận ít nhất T; ở phía **output**, nó được phép trả một subtype của R.

### 8.4. Predicate/Consumer/Supplier

~~~java
java.util.function.Predicate<? super Dog> dogCheck;
java.util.function.Consumer<? super Dog> dogAction;
java.util.function.Supplier<? extends Animal> animalFactory;
~~~

- **Predicate<? super Dog>** dùng được Predicate<Animal>, vì nó nhận được Dog.
- **Consumer<? super Dog>** dùng được Consumer<Animal>, vì nó xử lý được Dog.
- **Supplier<? extends Animal>** dùng được Supplier<Dog>, vì nó cung cấp một Animal hợp lệ.

Không nên viết Predicate<? extends Dog> nếu ý định là **đưa Dog vào cho predicate**: wildcard extends không bảo đảm một predicate cụ thể nhận mọi Dog (nó có thể chỉ nhận một subtype hẹp hơn).

### 8.5. Một generic map linh hoạt trong Java

~~~java
static <T, R> java.util.List<R> mapValues(
        java.util.List<T> values,
        java.util.function.Function<
            ? super T, ? extends R
        > mapper) {
    java.util.Objects.requireNonNull(values, "values");
    java.util.Objects.requireNonNull(mapper, "mapper");

    java.util.List<R> result =
        new java.util.ArrayList<R>();
    for (T value : values) {
        result.add(mapper.apply(value));
    }
    return result;
}
~~~

**mapValues** nhận danh sách T, gọi mapper có khả năng nhận T hoặc supertype, rồi thêm kết quả thuộc R hoặc subtype vào List<R>. Đây là một API **hàm bậc cao generic**: vừa dùng parametric polymorphism, vừa nêu variance của callback tại use-site.

### 8.6. Ví dụ dùng Function<Animal,Dog> ở nơi xử lý List<Dog>

~~~java
java.util.List<Dog> dogs = java.util.Arrays.asList(
    new Dog("Milo", "Shiba"),
    new Dog("Luna", "Husky")
);

java.util.function.Function<Animal, Dog> remake =
    animal -> new Dog(animal.name(), "Unspecified");

java.util.List<Animal> result =
    mapValues(dogs, remake);
~~~

Ở đây Java suy luận **T = Dog**, **R = Animal** theo đối số và kiểu kết quả mong đợi trong những tình huống kiểu phù hợp. Function<Animal,Dog> khớp **Function<? super Dog, ? extends Animal>**.

Chữ ký dùng wildcard cho mapper linh hoạt hơn **Function<T,R>** cố định, nhưng không làm mất việc kiểm tra rằng caller chỉ đưa Dog vào và nhận những thứ dùng như Animal.

### 8.7. Type inference không luôn tìm đúng kiểu bạn muốn

Java generic inference phụ thuộc **ngữ cảnh target type**, method overloads và generic constraints. Khi một lời gọi phức tạp không suy luận được, các lựa chọn thường tốt là:

- Gán callback vào biến có **functional interface type rõ**.
- Gán kết quả vào biến có kiểu mong đợi.
- Cung cấp type witness như **MyClass.<Dog,Animal>mapValues(...)** nếu cần.
- Chia biểu thức dài thành các bước có tên.

**Không dùng raw type hay unchecked cast** chỉ để cưỡng ép compiler chấp nhận một quan hệ vốn không an toàn.

## 9. Chữ ký biến thiên của các HOF tiêu chuẩn Java

### 9.1. Function.compose

Trong Java 8, có thể hiểu chữ ký khái niệm:

~~~java
<V> Function<V, R> compose(
    Function<? super V, ? extends T> before
)
~~~

Khi hàm gốc có kiểu **Function<T,R>**, before nhận đầu vào V và trả một giá trị dùng được như T. Kết quả compose là **V → R**:

\[
(f\circ g)(x)=f(g(x))
\]

Ví dụ:

~~~java
java.util.function.Function<Animal, String> displayName =
    Animal::name;
java.util.function.Function<Dog, Dog> normalizeDog =
    dog -> new Dog(dog.name().trim(), dog.breed());

java.util.function.Function<Dog, String> label =
    displayName.compose(normalizeDog);
~~~

**normalizeDog** chạy trước, sau đó **displayName**. Đầu ra Dog của normalizeDog được sử dụng như Animal.

### 9.2. Function.andThen

Chữ ký khái niệm:

~~~java
<V> Function<T, V> andThen(
    Function<? super R, ? extends V> after
)
~~~

after cần chấp nhận **giá trị do hàm gốc trả ra**. Nó được phép nhận một kiểu rộng hơn R và trả kiểu hẹp hơn V.

~~~java
java.util.function.Function<Dog, Dog> trimName =
    dog -> new Dog(dog.name().trim(), dog.breed());

java.util.function.Function<Animal, String> nameOf =
    Animal::name;

java.util.function.Function<Dog, String> getTrimmedName =
    trimName.andThen(nameOf);
~~~

**nameOf nhận Animal**, một supertype của Dog, nên sau trimName trả Dog nó vẫn dùng được.

### 9.3. Predicate.and, Consumer.andThen và Comparator

Các API hợp thành khác cũng dựa trên tương thích kiểu:

~~~java
java.util.function.Predicate<Animal> hasName =
    a -> a.name() != null;

java.util.function.Predicate<Dog> dogHasName =
    dog -> dog.name() != null;

java.util.function.Predicate<Dog> both =
    dogHasName.and(hasName);
~~~

Predicate.and có tham số **Predicate<? super T>** vì nó đưa T vào predicate sau. **Consumer<T>.andThen(Consumer<? super T>)** tương tự. **Comparator<T>.thenComparing(Comparator<? super T>)** có thể tận dụng comparator nhận supertype.

### 9.4. Khi nào generic không cần wildcard?

Không phải mọi tham số đều cần **? super / ? extends**. Chữ ký nội bộ chỉ có một dạng T/R cụ thể đôi khi rõ và đủ; wildcard làm API phức tạp hơn nếu không có biến thể gọi thực tế. Dùng wildcard để thể hiện **những quan hệ thay thế có ích với caller**, không thêm nó vào mọi type argument theo một mẫu máy móc.

## 10. Parametric polymorphism: tổng quát đến đâu?

### 10.1. Hàm generic không tự biết cấu trúc của T

Xét:

~~~typescript
function identity<T>(value: T): T {
  return value;
}

console.log(identity(5));      // 5
console.log(identity("hello")); // hello
~~~

Hàm identity không cần biết T là số, chuỗi hay object. Nó chỉ có thể sử dụng những thao tác **được hệ kiểu cho phép trên T**.

### 10.2. Generic constraints mở ra thao tác cụ thể

~~~typescript
function getName<T extends { name: string }>(
  value: T
): string {
  return value.name;
}

console.log(getName({ name: "Milo", breed: "Shiba" }));
// Milo

// Không hợp lệ vì thiếu name:
// getName({ breed: "Shiba" });
~~~

Ràng buộc **T extends {name:string}** giới hạn kiểu đầu vào vào những giá trị có name. Đây là **đánh đổi có chủ đích**: bớt tổng quát hơn identity nhưng làm được một công việc cụ thể hơn.

### 10.3. “Generic” không có nghĩa “xử lý mọi giá trị bằng mọi thao tác”

Hàm:

~~~typescript
function bigger<T>(left: T, right: T): T {
  // Không thể tự giả định có phép so sánh có nghĩa cho mọi T.
  return left;
}
~~~

Không thể từ chữ **T** suy ra một thứ tự nghiệp vụ có nghĩa cho số, tiền, chuỗi, ngày và record. Hãy **truyền comparator**:

~~~typescript
type Compare<T> = (a: T, b: T) => number;

function maximum<T>(
  left: T,
  right: T,
  compare: Compare<T>
): T {
  return compare(left, right) >= 0
    ? left
    : right;
}

const max = maximum(5, 10, (a, b) => a - b);
console.log(max); // 10
~~~

Đây là một **hàm bậc cao generic**: phần tổng quát xử lý việc chọn một kết quả; caller cung cấp **luật so sánh có nghĩa cho T**.

### 10.4. Free theorems và giới hạn suy luận

Trong một hệ kiểu lý tưởng với **parametricity mạnh**, một hàm **∀T. T → T** mà thuần túy, toàn phần và không có primitive đặc biệt thường bị ràng buộc rất chặt: nó không thể tự tạo một giá trị T bất kỳ từ hư vô, không thể đọc field riêng của T và về thực chất phải **trả lại giá trị đã nhận**.

Nhưng **TypeScript/Java thực tế không phải hệ thống chứng minh hoàn hảo của parametricity**:

- Có **exception, nontermination** và side effects.
- Có ép kiểu/unchecked cast, **any**, reflection, instanceof.
- Có **null, undefined**, generic constraints và runtime APIs đặc biệt.
- Có thể đọc global state hoặc gửi I/O ngay cả khi kiểu là generic.

Vì vậy kiểu generic **gợi một số luật có thể suy luận**, nhưng không phải giấy chứng nhận rằng implementation tuân thủ chúng.

### 10.5. Hàm generic vẫn có thể có side effect

~~~typescript
function logAndReturn<T>(value: T): T {
  console.log("received");
  return value;
}
~~~

Chữ ký giống identity nhưng logAndReturn ghi console. Kiểu **T → T** không có trường effect để phân biệt.

### 10.6. Type argument không phải dữ liệu runtime

~~~typescript
function repeat<T>(value: T, count: number): T[] {
  return Array.from({ length: count }, () => value);
}
~~~

Ở runtime JavaScript, thông tin **T** đã bị loại khỏi code biên dịch; không thể kỳ vọng một biểu thức kiểu **T** tự động tạo validator hoặc constructor cho T. Nếu muốn parse JSON thành T, phải nhận một **decoder** làm dữ liệu thực thi:

~~~typescript
type Decoder<T> = (raw: unknown) => T;

function decodeAll<T>(
  values: ReadonlyArray<unknown>,
  decode: Decoder<T>
): T[] {
  return values.map(decode);
}
~~~

Hàm decodeAll generic về điều phối, còn decoder cụ thể chịu trách nhiệm kiểm tra từng loại dữ liệu.

## 11. Kiểu dữ liệu có cả đọc và ghi: vì sao thường invariant?

### 11.1. Producer covariance

Trong TypeScript ở chế độ strict, một kiểu chỉ **cung cấp** T thông qua một function property thường covariant:

~~~typescript
type Source<T> = Readonly<{
  get: () => T;
}>;

type Animal = Readonly<{ name: string }>;
type Dog = Readonly<{ name: string; breed: string }>;

const dogSource: Source<Dog> = {
  get: () => ({ name: "Milo", breed: "Shiba" })
};

const animalSource: Source<Animal> = dogSource;
~~~

animalSource chỉ đọc một Animal, nên kết quả Dog là đủ. Nếu Source có thể nhận dữ liệu vào, quan hệ sẽ thay đổi.

### 11.2. Consumer contravariance

~~~typescript
type Sink<T> = Readonly<{
  accept: (value: T) => void;
}>;

const animalSink: Sink<Animal> = {
  accept: animal => console.log(animal.name)
};

const dogSink: Sink<Dog> = animalSink;
~~~

Sink<Animal> xử lý được Dog, vì vậy nó dùng được ở nơi chỉ gửi Dog. **Function-valued property** được dùng để tránh ngoại lệ bivariance của method signature.

### 11.3. Một Cell vừa đọc vừa ghi

~~~typescript
type Cell<T> = Readonly<{
  get: () => T;
  set: (value: T) => void;
}>;
~~~

T xuất hiện ở **kết quả của get (covariant)** và **tham số của set (contravariant)**. Vì cần thỏa cả hai chiều, không thể tự cho Cell<Dog> thành Cell<Animal> hoặc ngược lại trong kiểm tra strict thông thường.

Nếu Cell<Dog> được xem là Cell<Animal>, người dùng có thể set một Animal không có breed. Nếu Cell<Animal> được xem là Cell<Dog>, người dùng có thể get ra một Animal không có breed. Hai hướng đều có vấn đề.

### 11.4. Java List<T> cũng vừa nhận vừa trả T

~~~java
java.util.List<Dog> dogs =
    new java.util.ArrayList<Dog>();

// Java không cho:
// java.util.List<Animal> animals = dogs;
~~~

Điều này nhất quán với việc List vừa cho **get** vừa cho **add**. Java buộc caller chọn **? extends Animal** khi chủ yếu đọc hoặc **? super Dog** khi chủ yếu ghi.

### 11.5. ReadonlyArray và giới hạn readonly

TypeScript cho phép dùng **ReadonlyArray<Dog>** ở nhiều chỗ cần **ReadonlyArray<Animal>**, vì API chỉ đọc không cho thêm một Animal không phải Dog:

~~~typescript
const dogs: ReadonlyArray<Dog> = [
  { name: "Milo", breed: "Shiba" }
];

const animals: ReadonlyArray<Animal> = dogs;
console.log(animals[0].name); // Milo
~~~

Nhưng ReadonlyArray là một **ràng buộc ở cấp kiểm tra kiểu**, không clone sâu và không làm object ở runtime tự bất biến. Dữ liệu có thể bị sửa qua một alias mutable khác nếu có. Cần phân biệt **read-only view**, **immutability của giá trị** và **snapshot nhất quán**.

### 11.6. Cẩn trọng với Array<T> mutable của TypeScript

TypeScript mang nhiều tính thực dụng và có một số góc cạnh không hoàn toàn sound. Đặc biệt, việc cho gán giữa một số kiểu **Array** theo quan hệ phần tử có thể dẫn tới tình huống ghi qua alias làm mất bảo đảm kiểu:

~~~typescript
const dogsMutable: Dog[] = [
  { name: "Milo", breed: "Shiba" }
];

// Ví dụ minh họa lỗ hổng thực dụng của Array covariance:
const animalsAlias: Animal[] = dogsMutable;
animalsAlias.push({ name: "Turtle" });

// Đọc như Dog nhưng phần tử thứ hai không có breed:
// dogsMutable[1].breed.toUpperCase(); // Runtime error.
~~~

Vì vậy **đừng dựa vào việc compiler chấp nhận phép gán để suy ra mọi mutation đều an toàn**. Khi không cần ghi, ưu tiên **ReadonlyArray<T>** và thiết kế ownership rõ; khi cần ghi, tránh chia sẻ alias dưới hai cách nhìn subtype không tương thích.

### 11.7. Invariance không phải một khuyết điểm của thiết kế

Nhiều API muốn đọc/ghi cùng một kiểu T vì đó là **bất biến của container**. Việc compiler từ chối gán không phải “thiếu tổng quát”, mà bảo vệ người dùng khỏi những đường cập nhật không hợp lệ. Một thiết kế tốt sẽ tách **ReadOnlyView**, **Writer** và **MutableCell** khi nhu cầu thật sự khác nhau.

## 12. Các kiểu đặc biệt: union, unknown, never và null

### 12.1. Union làm rộng tập giá trị

Trong TypeScript:

~~~typescript
type Identifier = string | number;

const identifierToText =
  (id: Identifier): string => String(id);

const stringToText =
  (id: string): string => id.toUpperCase();

const acceptsOnlyStrings: (id: string) => string =
  identifierToText; // An toàn: hàm nhận cả number.

// Không an toàn ở chiều ngược:
// const acceptsIdentifiers: (id: Identifier) => string =
//   stringToText;
~~~

**string <: string | number**, nên một hàm nhận **string | number** có thể thay cho hàm chỉ cần nhận string. Đây là contravariance biểu hiện qua union.

### 12.2. unknown và any không giống nhau

~~~typescript
function stringifyUnknown(value: unknown): string {
  if (typeof value === "string") return value;
  if (typeof value === "number") return String(value);
  return "unsupported";
}
~~~

**unknown** cho phép nhận giá trị thuộc nhiều kiểu, nhưng buộc kiểm tra/narrow trước khi dùng khả năng riêng. **any** thường bỏ qua kiểm tra kiểu, khiến compiler không còn chặn những lời gọi không an toàn. Với dữ liệu đến từ JSON, ưu tiên **unknown + decoder** thay vì **any**.

### 12.3. never là kiểu không có giá trị

~~~typescript
function fail(message: string): never {
  throw new Error(message);
}
~~~

Một hàm trả never **không hoàn tất bằng một giá trị**: nó có thể throw hoặc không bao giờ kết thúc. Theo quan hệ kiểu TypeScript, never có thể dùng ở nhiều chỗ yêu cầu kiểu kết quả khác vì không có giá trị trả sai kiểu. Nhưng điều đó **không hứa một lời gọi sẽ thành công**.

### 12.4. strictNullChecks giúp tách trường hợp thiếu dữ liệu

~~~typescript
function uppercaseName(
  name: string | null
): string {
  if (name === null) {
    throw new Error("Thiếu tên");
  }
  return name.toUpperCase();
}
~~~

Một callback chỉ nhận **string** không thể dùng an toàn ở nơi caller có thể đưa **string | null**. Ngược lại, callback biết xử lý string | null có thể dùng khi chỉ cần string.

### 12.5. Type guards khác boolean predicate thông thường

~~~typescript
function isDog(value: Animal): value is Dog {
  return "breed" in value &&
    typeof (value as Dog).breed === "string";
}
~~~

Đây là một **type predicate**: nếu trả true, compiler có thể narrow Animal thành Dog. Nhưng **type guard do lập trình viên viết có thể sai** và TypeScript không tự chứng minh điều kiện runtime bảo đảm tất cả invariant của Dog. Nếu dữ liệu không tin cậy, validate kiểu field và domain rules đầy đủ.

Combinator generic kiểu **(T) => boolean** không tự giữ thông tin thu hẹp của **value is S**. Muốn hợp thành type guards mà vẫn giữ mối quan hệ kiểu, cần khai báo overloads/signatures thích hợp và test kỹ.

### 12.6. Optional và overloaded function cũng là giới hạn thực tế

TypeScript cho phép tham số tùy chọn, overloads, generic function signatures và rest parameters; mỗi loại có quy tắc tương thích riêng ngoài câu chuyện variance. Đừng chỉ nhìn **kiểu đầu tiên và cuối cùng** của một callback rồi bỏ qua **bao nhiêu tham số caller truyền, tham số nào có thể thiếu và overload nào được hỗ trợ**.

## 13. Java type erasure và giới hạn của generic types tại runtime

### 13.1. Generic type arguments thường bị xóa ở runtime

Java triển khai phần lớn generics qua **type erasure**. Chẳng hạn:

~~~java
java.util.List<String> names =
    new java.util.ArrayList<String>();
java.util.List<Integer> numbers =
    new java.util.ArrayList<Integer>();

System.out.println(
    names.getClass() == numbers.getClass()
); // true trong ví dụ dùng ArrayList.
~~~

**ArrayList<String>** và **ArrayList<Integer>** đều có runtime class là ArrayList. Không thể kỳ vọng getClass trả về loại phần tử generic của một List.

### 13.2. Không dùng instanceof với type argument cụ thể

~~~java
Object raw = java.util.Arrays.asList("a", "b");

if (raw instanceof java.util.List<?>) {
    System.out.println("Đây là List");
}

// Không hợp lệ:
// if (raw instanceof java.util.List<String>) { ... }
~~~

**List<?>** kiểm tra object là một List nhưng **không xác thực mọi phần tử đều String**. Muốn nhận dữ liệu từ JSON hay message broker, hãy validate/cast từng phần tử với một decoder thích hợp.

### 13.3. Vì sao không thể new T?

~~~java
// Không hợp lệ với T generic chưa reified:
// static <T> T create() {
//     return new T();
// }
~~~

Runtime không có constructor T tổng quát. Nếu cần tạo object, truyền một **factory/Supplier<T>**:

~~~java
static <T> T make(
        java.util.function.Supplier<? extends T> factory) {
    return java.util.Objects.requireNonNull(
        factory, "factory"
    ).get();
}
~~~

Hàm make generic chỉ điều phối **việc gọi một khả năng được cung cấp**. Nó không biết cách khởi tạo mọi kiểu T và cũng không thể đảm bảo factory không ném exception hoặc không gọi I/O.

### 13.4. Class<T> chỉ giúp một phần

~~~java
static <T> T checkedCast(
        Object value, Class<T> clazz) {
    return clazz.cast(value);
}

String text = checkedCast("abc", String.class);
~~~

**Class<T>** cung cấp một runtime type token hữu ích cho các kiểu reifiable như String. Nhưng **List<String>** không có một Class<List<String>> đơn giản tương đương kiểm tra từng phần tử. Nếu cần JSON decoding cho generic collections, phải sử dụng thông tin kiểu cấu trúc hoặc decoder thích hợp theo library.

### 13.5. Raw type và unchecked casts phá bảo đảm

~~~java
java.util.List<String> names =
    new java.util.ArrayList<String>();

// Mã cố tình không an toàn, KHÔNG nên dùng:
// java.util.List raw = names;
// raw.add(Integer.valueOf(42));
// String first = names.get(0); // ClassCastException.
~~~

Một cast hoặc raw type có thể che lỗi lúc biên dịch, nhưng không tạo ra một giá trị thực sự thuộc kiểu đã khai báo. **Không sửa lỗi variance bằng unchecked cast** nếu bạn chưa chứng minh invariant của dữ liệu.

### 13.6. Generic collections và primitive types

Java generic type parameters là reference types, không nhận trực tiếp primitive int/long:

~~~java
java.util.function.Function<Integer, Integer> boxed =
    value -> value + 1;

java.util.function.IntUnaryOperator primitive =
    value -> value + 1;
~~~

**IntUnaryOperator**, **LongPredicate**, **ToLongFunction<T>** và primitive streams có thể tránh một số đường boxing/unboxing. Nhưng không tự cho rằng mọi lời gọi generic đều chậm: JIT, workload, allocation và hiệu ứng ngoại vi quyết định chi phí thực tế.

### 13.7. Mô hình kiểu trước, benchmark sau

Một API dùng **Function<? super T, ? extends R>** có thể tổng quát và an toàn. Nếu profiler cho thấy boxing hoặc một chuỗi callback là điểm nóng, cân nhắc primitive specialization/hot loop **sau khi có bằng chứng**. Không nên hy sinh hợp đồng kiểu chỉ để đoán có vài lệnh máy được tiết kiệm.

## 14. Function types không mã hóa đầy đủ lỗi, hiệu ứng và đồng thời

### 14.1. Hai hàm cùng type nhưng có hành vi khác

~~~typescript
type Price = (subtotal: number) => number;

const pureTax: Price =
  subtotal => Math.floor(subtotal * 0.1);

const timeDependent: Price = subtotal =>
  subtotal + new Date().getSeconds();
~~~

Hai hàm đều mang kiểu **number → number**. Nhưng timeDependent đọc clock, không còn được quyết định hoàn toàn bởi subtotal. Nếu cần tái hiện kết quả, hãy truyền **thời điểm đã chốt** như một giá trị tường minh.

### 14.2. Kiểu kết quả thông thường không thể hiện lỗi dự kiến

~~~typescript
function parseQuantity(raw: string): number {
  const quantity = Number(raw);
  if (!Number.isSafeInteger(quantity) || quantity <= 0) {
    throw new Error("Quantity không hợp lệ");
  }
  return quantity;
}
~~~

Kiểu **(string) => number** không thể hiện khả năng ném exception. Nếu lỗi nhập liệu là tình huống bình thường, dùng **Result** làm dữ liệu:

~~~typescript
type Result<T, E> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; error: E }>;

function parseQuantityResult(
  raw: string
): Result<number, string> {
  const quantity = Number(raw);
  if (!/^[0-9]+$/.test(raw) ||
      !Number.isSafeInteger(quantity) ||
      quantity <= 0) {
    return {
      ok: false,
      error: "Quantity phải là số nguyên dương"
    };
  }
  return { ok: true, value: quantity };
}
~~~

Bằng cách trả **Result<number,string>**, lỗi được phân biệt trong type. Tuy nhiên, một implementation vẫn có thể throw bug hoặc tạo effect ngoài; Result không tự bảo đảm tuyệt đối.

### 14.3. Async thay đổi kiểu kết quả nhưng không bảo đảm an toàn nghiệp vụ

~~~typescript
type LoadAnimal =
  (id: string) => Promise<Animal>;

type LoadDog =
  (id: string) => Promise<Dog>;
~~~

Promise<Dog> có thể sử dụng như Promise<Animal> ở những vị trí chỉ cần đọc kết quả như Animal. Nhưng **Promise không tự xử lý timeout, cancellation, retries hay idempotency**; những hợp đồng đó thuộc thiết kế orchestration/gateway.

### 14.4. Biến thiên của callback không nói gì về thread safety

Java có thể nhận **Consumer<? super Dog>**, nhưng consumer được cung cấp vẫn có thể cập nhật ArrayList chia sẻ mà không đồng bộ. Kiểu wildcard cho biết **những đầu vào nào có thể truyền**, không nói callback an toàn khi chạy trên parallel stream.

### 14.5. Hàm tổng quát không tự kiểm tra nguồn dữ liệu

Một API HTTP có thể nhận:

~~~json
{
  "name": "Milo",
  "breed": 123
}
~~~

TypeScript cho biến nhận kiểu Dog không tự đổi 123 thành string. Java generic mapper cũng không tự xác nhận JSON. Trước khi gọi những hàm chỉ nhận Dog, boundary phải kiểm tra **shape, type, miền dữ liệu và nguồn tin cậy**.

### 14.6. Type correctness khác business correctness

Một hàm **(Order) → Money** có thể làm tròn thuế sai, áp mức giá hết hạn hoặc tính nhầm currency dù hoàn toàn đúng kiểu. Cần phân biệt:

| Lớp bảo đảm | Câu hỏi |
| --- | --- |
| Type compatibility | Có truyền đúng kiểu tham số/kết quả không? |
| Domain invariants | Giá trị có hợp lệ về tiền tệ, thời gian, trạng thái không? |
| Effect discipline | Có đọc/ghi thế giới ngoài ở nơi được phép không? |
| Consistency | Snapshot, version và concurrency có phù hợp không? |
| Runtime correctness | Với dữ liệu thực, code có ném lỗi/timeout không? |
| Business rules | Thuật toán có thực hiện đúng chính sách đã duyệt không? |

Không nên xem type system là đối thủ của validation: chúng giải quyết **những lớp lỗi khác nhau** và bổ sung cho nhau.

## 15. Ví dụ nghiệp vụ: giới thiệu dữ liệu và yêu cầu hàm

Giả sử ứng dụng quản lý danh sách động vật tại một cơ sở chăm sóc. API nhận danh sách Dog nhưng có thể dùng nhiều phép kiểm tra/biến đổi:

- **Một rule tổng quát cho Animal**: kiểm tra name đã được cung cấp.
- **Một rule chuyên cho Dog**: kiểm tra breed có thuộc danh sách hỗ trợ.
- **Một phép hiển thị tổng quát**: chuyển Animal thành string.
- **Một factory chuyên biệt**: trả Dog.

Điều cần thiết kế là **những callback nào có thể đưa vào pipeline** mà không dùng cast, và khi nào một rule thật sự không áp dụng được.

### 15.1. Quy tắc cấp kiểu không đồng nhất quy tắc miền

Một hàm nhận Animal chỉ có quyền giả định các field của Animal. Nó có thể xử lý Dog **về mặt kiểu**, nhưng nếu doanh nghiệp yêu cầu riêng breed để xác định mức phí, ta không được đưa một rule chỉ kiểm tra name vào rồi khẳng định toàn bộ kiểm tra breed đã xong.

### 15.2. Hướng dữ liệu trong pipeline

~~~mermaid
flowchart TD
    I["List Dog"] --> F["filter: Predicate Animal hoặc Predicate Dog"]
    F --> M["map: Function Animal → Dog"]
    M --> D["display: Function Animal → String"]
    D --> O["List String"]
~~~

Pipeline trên có thể hoạt động vì **Dog là Animal** và callback nhận Animal có thể dùng cho Dog. Nhưng khi callback đòi field Dog, nó không thể mặc nhiên được dùng cho một List<Animal> chứa nhiều loại khác.

### 15.3. Ranh giới dữ liệu đầu vào

Trước khi dựng Dog, dữ liệu JSON phải được validate: name/breed là string không rỗng, và nếu dùng enum breed, giá trị phải thuộc danh sách được phép. Những bước này không phải hệ quả của generic variance; chúng thuộc **decoder và domain validation**.

### 15.4. Một ví dụ tốt không cần deep inheritance

Ta dùng Animal/Dog để giải thích subtype. Trong nhiều domain thật, **sum types và composition** có thể tốt hơn một class hierarchy lớn. Variance vẫn quan trọng với **union/discriminated union, interfaces, read-only views và callback types**, không bắt buộc thiết kế mọi thực thể bằng kế thừa.

## 16. Chương trình TypeScript độc lập: kiểm tra chiều variance

Đặt khối mã này trong file thực hành **FunctionVarianceDemo.ts** của một project TypeScript đã bật **strict**. Code chỉ dùng thư viện chuẩn và console để báo kết quả. Các phép gán không an toàn được **comment** để chương trình có thể type-check; bạn có thể bỏ comment từng dòng để quan sát lỗi compiler trong môi trường học riêng.

~~~typescript
type Animal = Readonly<{
  name: string;
}>;

type Dog = Readonly<{
  name: string;
  breed: string;
}>;

type Predicate<T> = (value: T) => boolean;
type Transformer<A, B> = (value: A) => B;
type Handler<T> = (value: T) => void;
type Factory<T> = () => T;

function decodeDog(raw: unknown): Dog {
  if (raw === null || typeof raw !== "object") {
    throw new Error("Dog phải là object");
  }
  const object = raw as Record<string, unknown>;
  if (typeof object.name !== "string" ||
      object.name.trim().length === 0 ||
      typeof object.breed !== "string" ||
      object.breed.trim().length === 0) {
    throw new Error("Dog cần name và breed hợp lệ");
  }
  return Object.freeze({
    name: object.name,
    breed: object.breed
  });
}

function filterValues<T>(
  values: ReadonlyArray<T>,
  predicate: Predicate<T>
): T[] {
  return values.filter(predicate);
}

function mapValues<T, R>(
  values: ReadonlyArray<T>,
  transform: Transformer<T, R>
): R[] {
  return values.map(transform);
}

function assertEqual(
  description: string,
  actual: string | number,
  expected: string | number
): void {
  if (actual !== expected) {
    throw new Error(
      description + ": expected " + expected +
      ", got " + actual
    );
  }
}

function main(): void {
  const dogs: ReadonlyArray<Dog> = [
    decodeDog({ name: "Milo", breed: "Shiba" }),
    decodeDog({ name: "Luna", breed: "Husky" }),
    decodeDog({ name: "Bao", breed: "Shiba" })
  ];

  // 1. Nhận rộng: Predicate<Animal> xử lý được Dog.
  const hasName: Predicate<Animal> =
    animal => animal.name.trim().length > 0;
  const shiba: Predicate<Dog> =
    dog => dog.breed === "Shiba";

  const testAnyDog: Predicate<Dog> = hasName;
  assertEqual("Consumer contravariance",
    Number(testAnyDog(dogs[0])), 1);

  // 2. Không được dùng rule chỉ biết Dog cho mọi Animal.
  // const forAllAnimals: Predicate<Animal> = shiba;

  const namedDogs = filterValues(dogs, hasName);
  const shibaDogs = filterValues(dogs, shiba);
  assertEqual("Filter name", namedDogs.length, 3);
  assertEqual("Filter Shiba", shibaDogs.length, 2);

  // 3. Trả hẹp: Factory<Dog> dùng nơi chỉ cần Animal.
  const makeDog: Factory<Dog> =
    () => decodeDog({ name: "Kai", breed: "Shiba" });
  const makeAnimal: Factory<Animal> = makeDog;
  assertEqual("Producer covariance",
    makeAnimal().name, "Kai");

  // 4. Một function nhận Animal và trả Dog có thể được
  //    dùng tại vị trí cần Dog -> Animal.
  const animalToDog: Transformer<Animal, Dog> =
    animal => decodeDog({
      name: animal.name,
      breed: "Unspecified"
    });

  const dogToAnimal: Transformer<Dog, Animal> =
    animalToDog;
  assertEqual("Input/output variance",
    dogToAnimal(dogs[0]).name, "Milo");

  // 5. Một handler nhận Animal dùng được với Dog.
  const describeAnimal: Handler<Animal> =
    animal => console.log("Name:", animal.name);
  const describeDog: Handler<Dog> = describeAnimal;
  describeDog(dogs[0]);

  // 6. Map và read-only view của dữ liệu subtype.
  const dogLabels = mapValues(
    dogs,
    (animal: Animal) => animal.name
  );
  assertEqual("Map label", dogLabels[0], "Milo");

  const animalsView: ReadonlyArray<Animal> = dogs;
  assertEqual("Readonly covariance",
    animalsView.length, 3);

  // Không an toàn trong strict function property types:
  // const handlerOnlyDog: Handler<Dog> =
  //   dog => console.log(dog.breed);
  // const handlerAllAnimal: Handler<Animal> = handlerOnlyDog;

  // 7. Kiểm tra bất biến sau gọi hàm.
  assertEqual("Original data unchanged",
    dogs[0].breed, "Shiba");

  console.log("PASS: function variance (TypeScript strict)");
}

main();
~~~

### 16.1. Tại sao chương trình kiểm tra cả hai chiều?

Chương trình dùng **Predicate<Animal> ở nơi cần Predicate<Dog>** để minh họa contravariance, rồi dùng **Factory<Dog> ở nơi cần Factory<Animal>** để minh họa covariance. Một Transformer vừa nhận vừa trả kết hợp cả hai quy tắc.

### 16.2. Vì sao cần các dòng gây lỗi kiểu được comment?

Một tài liệu giáo dục nên minh họa **compiler từ chối gì**, nhưng chương trình độc lập không được cố tình chứa lỗi làm toàn bộ ví dụ không chạy được. Vì vậy các dòng bị cấm được để ở dạng comment, kèm lý do. Khi tự luyện tập, bỏ comment **từng dòng một** dưới strict để xem thông báo lỗi.

### 16.3. TypeScript type không thay thế decoder

Hàm **decodeDog(raw: unknown)** kiểm tra runtime các field cần thiết rồi dựng object bất biến bề mặt. Nếu chỉ viết **raw as Dog**, mọi dữ liệu sai từ JSON có thể lọt vào chương trình. Type assertion trong decoder chỉ giúp đọc field từ object sau khi đã kiểm tra nó là object; **tính đúng đắn đến từ điều kiện runtime**, không đến từ phép ép kiểu.

### 16.4. Không tự tạo “Dog” từ Animal trong nghiệp vụ thật

Hàm animalToDog minh họa quan hệ đầu vào/đầu ra bằng việc dựng Dog có breed giả. Trong một domain thật, nếu không có thông tin breed, nên **trả Result/Option hoặc xác định chính sách dữ liệu thiếu** thay vì điền giá trị "Unspecified" rồi khẳng định luôn tạo được Dog có nghĩa.

### 16.5. Đúng kiểu không chứng minh không thay đổi dữ liệu

ReadonlyArray và Readonly giới hạn các thao tác sửa tại compile time, nhưng không làm source có deep immutability hoặc transactional snapshot. Ví dụ tạo các object đơn giản bằng Object.freeze; với nested objects, cần chiến lược sở hữu/copy/freeze phù hợp.

## 17. Chương trình Java 8 độc lập: wildcard và hàm bậc cao

Đặt toàn bộ code sau trong **FunctionVarianceJavaDemo.java** nếu muốn thử bằng Java 8 trở lên. Chương trình tự kiểm tra kết quả và không cần thư viện ngoài JDK. Không dùng record/sealed class hay Predicate.not để giữ tính tương thích Java 8.

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Objects;
import java.util.function.Consumer;
import java.util.function.Function;
import java.util.function.Predicate;
import java.util.function.Supplier;

public final class FunctionVarianceJavaDemo {
    private FunctionVarianceJavaDemo() { }

    interface Animal {
        String name();
    }

    static final class Dog implements Animal {
        private final String name;
        private final String breed;

        Dog(String name, String breed) {
            if (name == null || name.trim().isEmpty() ||
                breed == null || breed.trim().isEmpty()) {
                throw new IllegalArgumentException(
                    "Name và breed bắt buộc"
                );
            }
            this.name = name;
            this.breed = breed;
        }

        @Override
        public String name() {
            return name;
        }

        String breed() {
            return breed;
        }
    }

    static <T> List<T> filterValues(
            List<T> input,
            Predicate<? super T> accepted) {
        Objects.requireNonNull(input, "input");
        Objects.requireNonNull(accepted, "accepted");
        List<T> result = new ArrayList<T>();
        for (T value : input) {
            if (accepted.test(value)) {
                result.add(value);
            }
        }
        return result;
    }

    static <T, R> List<R> mapValues(
            List<T> input,
            Function<? super T, ? extends R> transform) {
        Objects.requireNonNull(input, "input");
        Objects.requireNonNull(transform, "transform");
        List<R> result = new ArrayList<R>();
        for (T value : input) {
            result.add(transform.apply(value));
        }
        return result;
    }

    static <T> T create(
            Supplier<? extends T> factory) {
        return Objects.requireNonNull(
            factory, "factory"
        ).get();
    }

    static void assertEqual(
            String what, Object actual, Object expected) {
        if (!Objects.equals(actual, expected)) {
            throw new AssertionError(
                what + ": expected " + expected +
                ", got " + actual
            );
        }
    }

    public static void main(String[] args) {
        List<Dog> dogs = Arrays.asList(
            new Dog("Milo", "Shiba"),
            new Dog("Luna", "Husky"),
            new Dog("Bao", "Shiba")
        );

        // 1. Predicate<Animal> đọc được Dog.
        Predicate<Animal> hasName =
            animal -> !animal.name().trim().isEmpty();
        Predicate<Dog> isShiba =
            dog -> "Shiba".equals(dog.breed());

        Predicate<? super Dog> dogNameRule = hasName;
        assertEqual("Contravariant input",
            dogNameRule.test(dogs.get(0)), true);

        List<Dog> named = filterValues(dogs, hasName);
        List<Dog> shibas = filterValues(dogs, isShiba);
        assertEqual("Filter by supertype", named.size(), 3);
        assertEqual("Filter specific", shibas.size(), 2);

        // 2. Supplier<Dog> dùng nơi cần Animal.
        Supplier<Dog> dogFactory =
            () -> new Dog("Kai", "Shiba");
        Supplier<? extends Animal> animalFactory =
            dogFactory;
        Animal created = create(animalFactory);
        assertEqual("Covariant output", created.name(), "Kai");

        // 3. Function<Animal,Dog> phù hợp wildcard
        //    nhận Dog và cho kết quả Animal.
        Function<Animal, Dog> remake =
            animal -> new Dog(animal.name(), "Unspecified");

        Function<? super Dog, ? extends Animal> adapted =
            remake;
        Animal transformed = adapted.apply(dogs.get(0));
        assertEqual("Input/output variance",
            transformed.name(), "Milo");

        List<Animal> mapped =
            FunctionVarianceJavaDemo
                .<Dog, Animal>mapValues(dogs, remake);
        assertEqual("Map list", mapped.size(), 3);

        // 4. Consumer<Animal> chấp nhận Dog.
        Consumer<Animal> printName =
            animal -> System.out.println(animal.name());
        Consumer<? super Dog> printDog = printName;
        printDog.accept(dogs.get(0)); // Milo

        // 5. Java generic List là invariant, nhưng
        //    read-only upper-bound view đọc được Animal.
        List<? extends Animal> animalsView = dogs;
        assertEqual(
            "Read upper bound",
            animalsView.get(1).name(), "Luna"
        );

        // 6. Function.andThen dùng wildcard của after.
        Function<Dog, Dog> trim = dog ->
            new Dog(dog.name().trim(), dog.breed());
        Function<Animal, String> animalName =
            Animal::name;

        Function<Dog, String> label =
            trim.andThen(animalName);
        assertEqual("andThen", label.apply(dogs.get(0)),
            "Milo");

        Function<Dog, String> labelViaCompose =
            animalName.compose(trim);
        assertEqual("compose",
            labelViaCompose.apply(dogs.get(1)), "Luna");

        // Cố ý không hợp lệ do Java invariance:
        // Function<Dog, Animal> direct = remake;
        // List<Animal> invalid = dogs;

        System.out.println("PASS: Java function variance");
    }
}
~~~

### 17.1. Điều gì chứng minh contravariance?

**filterValues** dùng **Predicate<? super T>**. Khi T=Dog, nó nhận được Predicate<Animal> vì predicate đó có thể kiểm tra bất kỳ Dog nào. **Consumer<? super Dog>** cũng nhận Consumer<Animal> theo chiều tương tự.

### 17.2. Điều gì chứng minh covariance?

**Supplier<? extends Animal>** nhận Supplier<Dog>, vì mỗi Dog được sản xuất đều sử dụng như Animal được. Kết quả từ mapper **? extends R** cũng có thể được thêm vào List<R>.

### 17.3. Vì sao không gán trực tiếp Function<Animal,Dog>?

Các type arguments của **Function<T,R>** trong Java invariant ở phép gán generic thông thường. Muốn một method tiêu thụ chúng linh hoạt, phải viết **wildcards trong chữ ký phù hợp**, hoặc một adapter đã được thiết kế đúng; không ép kiểu không kiểm soát.

### 17.4. Vì sao cần hai overload-free phương thức?

**filterValues** và **mapValues** có vai trò khác: filter giữ nguyên kiểu phần tử T, map chuyển sang R. Nếu cố viết một HOF xử lý mọi biến thể và trả Object, compiler mất thông tin mà caller cần. Generic abstraction hiệu quả nhất khi **sự tổng quát có ranh giới rõ và các thao tác được tách theo ý nghĩa**.

### 17.5. Có thể nâng cấp mà không đánh đổi tính đúng

Trong ứng dụng thực, cần kiểm tra việc callback có thể trả null/throw, chính sách collection rỗng, xử lý object mutable và giới hạn tài nguyên. Có thể dùng Stream.filter/map hoặc vòng for; variance của callback không buộc phải chọn một cách duyệt cụ thể.

## 18. Thiết kế API: nên tổng quát ở điểm nào?

### 18.1. Một thứ tự suy nghĩ dễ bảo vệ

Khi thiết kế API nhận hàm, hãy lần lượt trả lời:

1. **Caller được gửi vào loại giá trị nào?** Nếu là Dog, callback phải có khả năng nhận mọi Dog mà API có thể cung cấp.
2. **Caller cần gì từ kết quả?** Nếu chỉ cần Animal, callback trả Dog hoặc subtype khác của Animal có thể hợp lệ.
3. **Có thật sự nhiều loại dữ liệu/biến thể không?** Nếu không, một hàm chuyên biệt có thể dễ đọc hơn generic.
4. **Có cần mutation không?** Nếu chỉ đọc, có thể dùng readonly/upper bounds; nếu ghi, phân biệt consumer và producer.
5. **Có phụ thuộc miền nghiệp vụ không?** Cần constraints, type guards, comparators hoặc policy values chứ không chỉ ký tự T.
6. **Dữ liệu có đến từ thế giới ngoài không?** Phải decode/validate trước khi tin kiểu đã khai báo.
7. **Hàm có side effects không?** Phải xác định nơi thực thi, exception, async, retry, thread safety và lifecycle.

Không bắt đầu bằng việc tối đa hóa số type variables hay wildcard trong chữ ký.

### 18.2. Ba kiểu API tiêu biểu

| Nhu cầu | TypeScript | Java | Đánh đổi |
| --- | --- | --- | --- |
| Chỉ đọc dữ liệu subtype | ReadonlyArray<Animal> | List<? extends Animal> | Không được ghi tùy ý |
| Gửi Dog vào callback | (dog: Dog) => void, nhận hàm xử lý Animal | Consumer<? super Dog> | Callback không được đòi kiểu hẹp quá |
| Nhận giá trị Animal từ factory | () => Animal, cho phép factory trả Dog | Supplier<? extends Animal> | Kết quả phải đáp ứng Animal |
| Biến đổi Dog thành Animal | (Dog) => Animal, cho phép (Animal) => Dog trong strict function type | Function<? super Dog, ? extends Animal> | Cần đúng cả hai chiều |
| Vừa đọc vừa ghi T | Cell<T> có get/set | List<T> hoặc interface mutable | Thường invariant |
| Hợp thành hai hàm | compose<A,B,C> | Function.compose/andThen | Kiểu trung gian phải khớp |

### 18.3. Khi nào chấp nhận API ít tổng quát hơn?

~~~typescript
function findShiba(
  dogs: ReadonlyArray<Dog>
): Dog[] {
  return dogs.filter(dog => dog.breed === "Shiba");
}
~~~

Nếu ứng dụng chỉ tìm Dog theo breed, một hàm **chuyên biệt và có tên** là hợp lý. Không cần tạo framework **find<T,P,R>** với hàng chục callback, đặc biệt khi người đọc phải đi qua nhiều lớp generic chỉ để hiểu một điều kiện đơn giản.

### 18.4. Tách chiến lược khỏi dữ liệu nhưng đừng che các điều kiện bắt buộc

Một HOF nhận Predicate<Animal> có thể tái sử dụng khi kiểm tra tên. Nhưng nếu chính sách **bắt buộc kiểm tra breed của Dog**, một Predicate<Animal> chỉ kiểm tra tên **không đáp ứng đủ nghiệp vụ** dù hợp lệ về type. Cần ghép thêm predicate Dog-specific:

~~~typescript
const hasName = (a: Animal) => a.name.trim().length > 0;
const hasBreed = (d: Dog) => d.breed.trim().length > 0;

const validDog = (dog: Dog) =>
  hasName(dog) && hasBreed(dog);
~~~

**Tính đúng kiểu của callback** cho phép dùng hàm, nhưng **tính đầy đủ của chính sách** do đặc tả và test xác định.

### 18.5. Generic constraints hay truyền hành vi?

Nếu thao tác chỉ cần field name, constraint **T extends {name:string}** là đủ. Nếu thao tác cần sắp xếp theo thứ tự tùy domain, truyền **Comparator<T>**/Compare<T> làm hành vi sẽ linh hoạt hơn:

~~~typescript
type Compare<T> = (a: T, b: T) => number;

function sortedCopy<T>(
  values: ReadonlyArray<T>,
  compare: Compare<T>
): T[] {
  return [...values].sort(compare);
}
~~~

sortedCopy không biết cách so T và **không cần biết**. Caller có thể chọn thứ tự theo name, breed hoặc priority. Điều kiện là comparator phải nhất quán và không phá dữ liệu ngoài; trong JavaScript, Array.sort sửa mảng nó được gọi nên code tạo **bản sao mảng** trước.

### 18.6. Readonly không đồng nghĩa đồng thời an toàn

Một nguồn dữ liệu được đưa qua ReadonlyArray nhưng còn có alias mutable ở thread/tác vụ khác có thể thay đổi trong lúc xử lý. Tương tự, **List<? extends Animal>** ở Java không bảo vệ các object Animal bên trong trước việc bị sửa ở nơi khác. Khi cần một quyết định nhất quán, phải xây **snapshot/ownership protocol** phù hợp.

### 18.7. Kiểu đầu ra có cần biểu diễn lỗi không?

Nếu parse Dog có thể thất bại vì thiếu breed, kiểu **Animal → Dog** có thể che giấu giả định rằng luôn tạo được Dog. Một API trung thực hơn:

~~~typescript
type ParseDog =
  (raw: unknown) => Result<Dog, string>;
~~~

Nếu hoạt động có I/O, có thể cần **Promise<Result<Dog,E>>**. Việc đưa Result/Promise vào kiểu là một phần thiết kế hợp đồng, không phải “giảm tổng quát” một cách tiêu cực.

### 18.8. Bảng tự đánh giá lựa chọn

| Câu hỏi | Nếu có | Khuyến nghị |
| --- | --- | --- |
| Callback phải xử lý nhiều subtype? | Có | Nhận kiểu rộng; dùng contravariance hoặc ? super |
| Caller chỉ cần một supertype của kết quả? | Có | Cho phép output hẹp; dùng covariance hoặc ? extends |
| Container vừa đọc vừa ghi? | Có | Thận trọng với invariance, tách interface nếu cần |
| Code cần field cụ thể? | Có | Generic constraint hoặc type guard |
| Input từ JSON? | Có | unknown + decoder, không ép kiểu tùy tiện |
| Nhiều hiệu ứng khó kiểm soát? | Có | Tách shell/core, Result, lifecycle và concurrency |
| Thay đổi một quy tắc nhỏ? | Có | HOF với kiểu hàm đủ rõ, tránh framework thừa |
| Nhu cầu runtime reflection? | Có | Truyền type token/decoder, xem giới hạn erasure |

## 19. Kiểm thử kiểu và những anti-pattern cần nhận diện

### 19.1. Test cần cả các phép gán được và bị từ chối

Trong TypeScript ở chế độ strict, một bộ kiểm tra compile-time có thể sử dụng **@ts-expect-error** cho những phép gán cố tình sai:

~~~typescript
type Animal = { name: string };
type Dog = Animal & { breed: string };
type Handler<T> = (value: T) => void;

const anyAnimal: Handler<Animal> = a => {
  console.log(a.name);
};
const onlyDog: Handler<Dog> = d => {
  console.log(d.breed);
};

const safe: Handler<Dog> = anyAnimal;

// @ts-expect-error: Dog handler không xử lý mọi Animal.
const unsafe: Handler<Animal> = onlyDog;
~~~

**@ts-expect-error** giúp test compiler dự kiến báo lỗi ở dòng bên dưới. Nếu lỗi biến mất, TypeScript cảnh báo directive không còn cần thiết; đây là cách bảo vệ type-level contract trong một dự án có compiler tương thích.

### 19.2. Không đồng nhất compile-time tests với runtime tests

Một phép gán đúng kiểu không chứng minh body callback đúng. Các thử nghiệm bổ sung cần:

- Gọi callback với **subtype cụ thể** và kiểm tra kết quả.
- Đưa input thiếu field ở **boundary**, xác nhận decoder từ chối.
- Kiểm tra **collection đầu vào không bị sửa** khi API cam kết không mutate.
- Test **null, undefined, số vượt giới hạn, string rỗng** theo domain.
- Nếu callback trả Result/Promise, test cả **lỗi dự kiến và rejection**.
- Với parallel execution, test ownership/synchronization thay vì chỉ thấy unit test một thread chạy đúng.

### 19.3. Một số thuộc tính có thể kiểm tra

Với các hàm **thuần túy, toàn phần và kiểu tương thích**:

1. **Identity:** compose(identity,f)(x) tương đương f(x).
2. **Associativity:** compose(h,compose(g,f))(x) tương đương compose(compose(h,g),f)(x).
3. **Map identity:** map(values,identity) cho các phần tử tương đương values.
4. **Map composition:** map(map(values,f),g) tương đương map(values,compose(g,f)) về kết quả.
5. **Filter supertype predicate:** filter trên Dog bằng một Predicate<Animal> phải quyết định theo các field Animal mà nó cam kết dùng.
6. **Readonly:** một API map/filter không mutate collection đầu vào theo hợp đồng đã viết.
7. **Factories:** một Supplier<Dog> dùng ở vị trí Supplier<Animal> luôn trả giá trị thỏa hợp đồng Animal, nếu factory thực thi thành công.

Những luật này cần **tiền điều kiện**: không có side effects làm đổi lần gọi, dữ liệu ổn định, số học hợp lệ và không có callback throw không dự kiến. Không dùng property-based tests làm bằng chứng thay thế cho validation nguồn JSON hay quyền truy cập.

### 19.4. Anti-pattern: cho rằng Function<Dog,R> xử lý được Animal

~~~java
java.util.function.Function<Dog, String> breed =
    Dog::breed;

// Không đúng:
// java.util.function.Function<Animal, String> f = breed;
~~~

Hàm cần breed không thể nhận một Animal thiếu breed. Khi một API chỉ có Animal, cần type guard, kiểm tra loại thực hoặc đổi hợp đồng đầu vào.

### 19.5. Anti-pattern: ép Function để vượt qua Java invariance

Không dùng raw Function hoặc unchecked cast để buộc **Function<Animal,Dog>** thành **Function<Dog,Animal>** chỉ vì bạn biết hai kiểu liên quan. Cách diễn đạt đúng là **chữ ký API dùng wildcard** hoặc adapter có đầu vào/đầu ra cụ thể và được kiểm thử.

### 19.6. Anti-pattern: áp PECS sai chiều

~~~java
// Không diễn đạt đúng nhu cầu:
// static void check(Dog dog, Predicate<? extends Dog> p)
//     { p.test(dog); }
~~~

Predicate<? extends Dog> có thể là Predicate<SomeSpecialDog> chỉ nhận loại hẹp; method không biết chắc nó xử lý được mọi Dog. Với hàm **nhận Dog**, thường cần **Predicate<? super Dog>**.

### 19.7. Anti-pattern: nhầm output của Supplier với input

Supplier không nhận giá trị T do caller cung cấp; nó **trả T**. Vì thế **Supplier<? extends Animal>** phù hợp để nhận factory trả Dog. Viết **Supplier<? super Dog>** cho một API cần Animal output là diễn đạt nhầm chiều.

### 19.8. Anti-pattern: nghĩ generic type bảo toàn ở runtime

Java không thể xác nhận List<String> chỉ bằng instanceof List<String>; TypeScript interface không còn ở runtime JavaScript. Nếu dữ liệu từ mạng có sai field, **type annotation và erased generics không sửa dữ liệu**.

### 19.9. Anti-pattern: dùng any để “sửa” type error

~~~typescript
// Không kiểm tra đầu vào:
// const unsafe: any = apiPayload;
// const dog: Dog = unsafe;
// dog.breed.toUpperCase();
~~~

Kiểu any có thể làm compiler im lặng nhưng không thêm breed cho payload. Dùng **unknown + decoder** để tránh false confidence.

### 19.10. Anti-pattern: bỏ qua method bivariance

TypeScript cho phép một số method assignments quá linh hoạt để giữ tương thích lịch sử. Nếu API tiếp nhận callback từ bên ngoài, có thể ưu tiên **function property signatures** trong strict mode để bảo vệ chiều đầu vào tốt hơn.

### 19.11. Anti-pattern: dùng mutable Array dưới nhiều kiểu phần tử

Một Dog[] có thể bị nhìn như Animal[] trong một số đường gán TypeScript và bị thêm phần tử thiếu breed. Đừng mutate qua alias không kiểm soát; sử dụng **ReadonlyArray** cho dữ liệu chỉ đọc hoặc tạo bản sao có quyền sở hữu rõ.

### 19.12. Anti-pattern: hiểu readonly là deep immutable

**Readonly<Dog>** chỉ hạn chế gán field ở mức kiểu; nếu field chứa object/list mutable, nested state vẫn có thể thay đổi qua alias. Một pure computation cần xem **ownership và dữ liệu lồng nhau**.

### 19.13. Anti-pattern: tin type guard không cần kiểm thử

Một function khai báo **value is Dog** có thể luôn trả true dù value không có breed. Compiler tin thông tin type guard do tác giả cung cấp; runtime sẽ không thêm validation thay bạn. Luôn kiểm tra shape và invariant cụ thể.

### 19.14. Anti-pattern: dùng subclass thay cho domain validation

Kiểu Dog extends Animal không bảo đảm name/breed không rỗng hoặc mức phí phù hợp. Constructor hoặc decoder phải bảo vệ các giá trị domain; ngay cả immutable object cũng có thể chứa **dữ liệu sai nhưng không thể sửa**.

### 19.15. Anti-pattern: HOF generic chứa effect ẩn

~~~java
// Không pure nếu database được gọi trong callback:
// Function<Animal, Boolean> rule = a -> gateway.allowed(a);
~~~

Mặc dù type hợp lệ, callback có thể thất bại do mạng hoặc bị gọi nhiều lần. Nên tải dữ liệu ở shell rồi truyền snapshot khi cần tính toán tái hiện được.

### 19.16. Anti-pattern: tạo type parameter không cần thiết

Nếu một API chỉ làm việc với String và không có biến thể thật, dùng generic **T** rồi ép T thành String làm code khó hiểu hơn. Tổng quát chỉ có giá trị khi **caller thật sự có thêm khả năng sử dụng an toàn**.

### 19.17. Anti-pattern: nhầm subtype với chuyển đổi dữ liệu

Dog <: Animal không có nghĩa **Animal có thể tự chuyển thành Dog**. Muốn xây Dog từ Animal phải có thông tin breed hoặc policy xử lý thiếu dữ liệu. Cast không thay việc làm giàu dữ liệu.

### 19.18. Anti-pattern: mặc định return covariance giải quyết lỗi

Một hàm Supplier<Dog> có thể ném exception hoặc trả null nếu contract lỏng. Việc dùng nó ở nơi cần Supplier<Animal> nói về **kiểu kết quả khi có kết quả hợp lệ**, không bảo đảm hoạt động luôn thành công.

### 19.19. Anti-pattern: tối ưu hiệu năng bằng mất type safety

Đo overhead của boxing/callback bằng benchmark đại diện; nếu cần primitive specialization, sử dụng **IntUnaryOperator/ToLongFunction** thay vì raw Function hoặc unchecked casts. Type safety thường có giá trị lâu dài hơn một micro-optimization chưa được đo.

### 19.20. Anti-pattern: coi kiểu hàm là đầy đủ đặc tả nghiệp vụ

Hàm **Order → Money** chưa nói loại tiền, thuế, thời điểm hiệu lực, rounding, ngoại lệ và I/O. Một chữ ký tốt cần đi cùng **domain types, invariants, Result/effect boundaries và tests** để biến sự tương thích cú pháp thành phần mềm đáng tin.

## 20. Bài tập thực hành

Các bài tập có chủ đích kết hợp **định nghĩa, suy luận kiểu, refactor API và phát hiện giới hạn**. Với bài yêu cầu đánh giá phép gán, giả định **TypeScript bật strict/strictFunctionTypes** và các kiểu Animal/Dog như trong bài; với Java, giả định **Java 8+** và **Dog implements Animal**. Nếu ví dụ không phải chương trình độc lập, hãy xét nó trong ngữ cảnh các khai báo tương ứng.

### Bài 1 — Đọc function type

Giải thích ý nghĩa của **(text: string) => number** và **(seed: number) => (value: number) => number**. Hàm thứ hai trả số ngay hay trả một hàm khác?

### Bài 2 — First-class function và HOF

Cho một hàm f nhận number trả string và hàm g nhận f làm tham số. Hàm nào là higher-order function? Việc có function type cho biết f thuần túy không?

### Bài 3 — Subtype cơ bản

Dog có name và breed; Animal chỉ có name. Phép gán nào là an toàn: **Animal = Dog** hay **Dog = Animal**? Giải thích bằng field breed.

### Bài 4 — Đầu vào contravariant

Với TypeScript strict:

~~~typescript
type Handler<T> = (value: T) => void;
declare const handleAnimal: Handler<Animal>;
declare const handleDog: Handler<Dog>;
~~~

Phép gán nào hợp lệ: **Handler<Dog> = handleAnimal** hay **Handler<Animal> = handleDog**? Vì sao?

### Bài 5 — Đầu ra covariant

Với **Factory<T> = () => T**, phép gán nào hợp lệ: **Factory<Animal> = Factory<Dog>** hay **Factory<Dog> = Factory<Animal>**?

### Bài 6 — Vừa input vừa output

Một API cần **Dog → Animal**. Nó có thể nhận một hàm **Animal → Dog** không? Hãy chỉ rõ hai chiều cho phép.

### Bài 7 — Nơi TypeScript không kiểm tra chặt như mong đợi

Vì sao một interface có **method handle(value: T): void** có thể cho phép những phép gán bivariant dù bật strictFunctionTypes? Hãy nêu cách khai báo callback khác để kiểm tra đầu vào chặt hơn.

### Bài 8 — Function property và method

Giải thích khác biệt về kiểm tra variance giữa:

~~~typescript
interface A<T> {
  run(value: T): void;
}
interface B<T> {
  run: (value: T) => void;
}
~~~

Nếu một API cần nhận callback xử lý mọi Animal, bạn ưu tiên dạng nào trong strict?

### Bài 9 — Java generic invariance

Vì sao **Function<Animal,Dog>** không được gán trực tiếp vào **Function<Dog,Animal>** trong Java, dù về kiểu hàm thuần túy có quan hệ thay thế an toàn? Dùng kỹ thuật nào để cho method nhận linh hoạt?

### Bài 10 — Chữ ký của callback Java

Viết chữ ký tham số Java cho một method nhận **Dog** và một hàm có thể nhận Dog rồi trả thứ gì sử dụng như **Animal**. Hãy dùng **? super** và **? extends** đúng vị trí.

### Bài 11 — Predicate Java

Một method nhận **Predicate<? super Dog>**. Nó có thể nhận Predicate<Animal> không? Có thể nhận Predicate<Object> không? Predicate<SpecialDog> có tự dùng được không?

### Bài 12 — Supplier Java

Một method cần một factory trả Animal. Chữ ký **Supplier<? extends Animal>** có nhận Supplier<Dog> không? Vì sao **Supplier<? super Dog>** không nói đúng ý định của yêu cầu?

### Bài 13 — PECS với List

Bạn có **List<Dog>**, muốn đưa vào method chỉ đọc mọi phần tử như Animal. Dùng kiểu tham số nào? Nếu muốn method thêm một Dog vào collection nhận, dùng kiểu nào?

### Bài 14 — Vì sao List mutable invariant?

Giả sử Java cho **List<Dog>** gán thành **List<Animal>**. Caller có thể thực hiện một thao tác nào dẫn tới List<Dog> chứa dữ liệu không phải Dog?

### Bài 15 — Mapper generic

Giải thích chữ ký:

~~~java
static <T, R> List<R> mapValues(
    List<T> items,
    Function<? super T, ? extends R> mapper
)
~~~

Ở đầu vào callback, vì sao cần **super T**? Ở đầu ra vì sao cần **extends R**?

### Bài 16 — Java compose/andThen

Cho **Function<Dog,Dog> normalize** và **Function<Animal,String> displayName**. Có thể gọi **normalize.andThen(displayName)** không? Có thể gọi **displayName.compose(normalize)** không? Kết quả có kiểu ý niệm nào?

### Bài 17 — Generic constraints

Vì sao một hàm generic **getName<T>(value:T)** không nên tự giả định value.name tồn tại? Hãy viết ràng buộc TypeScript cho các kiểu có name:string.

### Bài 18 — Truyền comparator

Bạn muốn viết **maximum<T>(a,b)** cho bất kỳ kiểu T. Vì sao không thể tự dùng phép so sánh có ý nghĩa cho mọi T? Hãy nêu chữ ký nhận Compare<T> để caller cung cấp thứ tự.

### Bài 19 — ReadonlyArray và Mutable Cell

Vì sao **ReadonlyArray<Dog>** có thể được dùng làm **ReadonlyArray<Animal>**? Vì sao một Cell<T> với cả get():T và set(T) không nên có cùng phép biến thiên thuận?

### Bài 20 — TypeScript mutable Array

Giả sử **Dog[]** được nhìn như **Animal[]** và một đoạn code thêm Animal không có breed. Điều gì xảy ra nếu sau đó một hàm đọc phần tử mới như Dog? ReadonlyArray giảm nguy cơ này bằng cách nào và có giới hạn gì?

### Bài 21 — unknown, any và validation

Một API nhận JSON có type field breed là number nhưng được ép bằng **as Dog**. Compiler đã tạo ra một Dog hợp lệ chưa? Nên viết decode/validate như thế nào?

### Bài 22 — never và lỗi

Hàm có kiểu **() => never** có thể đứng ở vị trí cần **() => Animal** về quan hệ kiểu không? Điều đó có nghĩa lời gọi sẽ luôn trả Animal hợp lệ không?

### Bài 23 — Java erasure

Vì sao ở runtime không thể dùng **instanceof List<String>** để xác thực một object là danh sách String? Nếu dữ liệu đến từ JSON, còn cần bước gì?

### Bài 24 — Function type và side effects

Hai callback cùng có kiểu **(Order) => Money**. Một callback thuần túy, callback kia gọi remote API để lấy tỷ giá. Kiểu hàm có phát hiện sự khác biệt không? Đề xuất cách tách shell và core.

### Bài 25 — Tính tổng quát có giới hạn

Một người viết generic helper **create<T>(): T** rồi dự định tạo mọi T mà không có tham số. Vì sao thiết kế này không có đủ thông tin? Đề xuất chữ ký dùng factory/decoder và phân biệt tạo giá trị với decode JSON.

### Bài 26 — Thiết kế API cuối bài

Một dịch vụ có danh sách **Dog**, cần:

- lọc bằng cả predicate chung cho Animal và predicate riêng cho Dog;
- chuyển Dog thành nhãn string bằng một hàm nhận Animal;
- không cho sửa danh sách gốc;
- báo lỗi nếu dữ liệu JSON thiếu breed;
- có thể thay chính sách kiểm tra theo request nhưng không đọc I/O trong filter.

Hãy thiết kế chữ ký TypeScript và Java 8 phù hợp, giải thích chiều variance, ranh giới validation, bất biến dữ liệu và ít nhất **sáu test** quan trọng.

## 21. Gợi ý đáp án và giải thích

### Bài 1 — Đọc kiểu hàm

**(text:string) => number** là hàm nhận một string và trả number. **(seed:number) => (value:number) => number** nhận seed rồi **trả một hàm** nhận value và trả number. Lời gọi lần đầu chưa bắt buộc tính ra số cuối cùng; ví dụ:

~~~typescript
const makeAdder =
  (seed: number) => (value: number) => seed + value;

const addThree = makeAdder(3);
console.log(addThree(5)); // 8
~~~

Hình dạng **A → (B → C)** là kiểu hàm trả hàm, khác lời gọi trực tiếp **(A,B) → C**, dù có thể viết adapter giữa chúng.

### Bài 2 — First-class và HOF

**g** là HOF vì nhận một function value **f**. Nếu f chỉ nhận một number và trả string, bản thân f không phải HOF theo định nghĩa này. Chữ ký number → string **không nói** f có ghi log, đọc clock hoặc gọi network hay không; đó là thuộc tính hành vi cần kiểm soát riêng.

### Bài 3 — Subtype thông thường

Phép gán **Animal = Dog** an toàn vì một Dog có mọi thuộc tính Animal đòi hỏi. **Dog = Animal** không an toàn vì Animal có thể thiếu breed. Nếu cần Dog từ Animal, phải có **validation/type guard** hoặc phép chuyển đổi có đủ dữ liệu, không chỉ một cast.

### Bài 4 — Input contravariance

Trong TypeScript strict, **Handler<Dog> = handleAnimal** hợp lệ: handleAnimal nhận được mọi Animal, bao gồm Dog. **Handler<Animal> = handleDog** không hợp lệ vì caller có thể gửi Animal không phải Dog. Đầu vào hàm thay thế theo **chiều ngược** với subtype dữ liệu.

### Bài 5 — Return covariance

**Factory<Animal> = Factory<Dog>** hợp lệ: factory tạo Dog trả một Animal hợp lệ. Chiều ngược **Factory<Dog> = Factory<Animal>** không hợp lệ vì factory thứ hai có thể trả một Animal không có breed; caller cần Dog sẽ bị sai giả định.

### Bài 6 — Input + output variance

Hàm **Animal → Dog** có thể thay cho **Dog → Animal** nếu kiểu hàm hỗ trợ quan hệ contravariant/covariant phù hợp:

1. Hàm nhận **Animal**, rộng hơn Dog mà caller đưa vào.
2. Hàm trả **Dog**, hẹp hơn Animal mà caller cần.

Điều này đúng về **tính tương thích kiểu**. Trong TypeScript strict với function types thông thường, phép gán tương ứng được phép; trong Java với **Function<T,R>**, cần wildcard ở API để khai thác quan hệ này.

### Bài 7 — Method bivariance

TypeScript có ngoại lệ lịch sử: tham số của **method signatures** có thể được kiểm tra bivariant ngay cả khi bật strictFunctionTypes. Vì vậy một object method chỉ nhận Dog có thể lọt vào nơi hứa nhận Animal. Để diễn đạt callback nghiêm ngặt hơn, dùng:

~~~typescript
interface AnimalHandler {
  handle: (value: Animal) => void;
}
~~~

Thay vì dùng **handle(value: Animal): void** nếu an toàn variance là mục tiêu chính. Ngoại lệ method không làm các phép gán không an toàn trở thành an toàn runtime.

### Bài 8 — Method và function property

**A<T>.run(value:T):void** là method declaration, có thể được kiểm tra bivariant theo ngoại lệ. **B<T>.run:(value:T)=>void** là function-valued property, được kiểm tra contravariant ở tham số trong strictFunctionTypes khi áp dụng điều kiện phù hợp. Với API nhận callback cần xử lý **mọi Animal**, ưu tiên dạng **B<Animal>** để tránh việc Dog-only handler bị chấp nhận nhầm.

### Bài 9 — Java invariance

**Function<Animal,Dog>** không gán trực tiếp thành **Function<Dog,Animal>** trong Java vì các generic type arguments **invariant** theo cơ chế gán tham chiếu. Một method chỉ cần áp hàm lên Dog và đọc kết quả như Animal có thể khai báo:

~~~java
Function<? super Dog, ? extends Animal>
~~~

Chữ ký này nhận được Function<Animal,Dog> mà không cần raw type hoặc unchecked cast.

### Bài 10 — Chữ ký callback Java

~~~java
static Animal transformDog(
        Dog dog,
        java.util.function.Function<
            ? super Dog, ? extends Animal
        > transform) {
    return transform.apply(dog);
}
~~~

**? super Dog** yêu cầu hàm nhận ít nhất Dog; **? extends Animal** cho phép nó trả Animal hoặc subtype. Nếu caller đưa vào Dog hợp lệ và implementation tuân hợp đồng, phép gọi và sử dụng kết quả là an toàn về kiểu.

### Bài 11 — Predicate<? super Dog>

**Predicate<Animal>** hợp lệ; **Predicate<Object>** cũng hợp lệ vì cả Animal và Object có thể nhận Dog. **Predicate<SpecialDog>** không tự dùng được cho một method có thể đưa vào Dog bất kỳ: nó chỉ biết xử lý SpecialDog, một subtype có thể cần những field mà Dog thông thường thiếu.

Quy tắc cần nhớ: predicate **nhận** T nên ta cần một callback **chấp nhận T hoặc supertype của T**.

### Bài 12 — Supplier<? extends Animal>

**Supplier<Dog>** cung cấp một Dog, cũng là Animal, nên phù hợp với **Supplier<? extends Animal>**. **Supplier<? super Dog>** nói rằng Supplier có thể là của Dog/Animal/Object, nên kết quả có thể chỉ là Object và không bảo đảm sử dụng như Animal mà không kiểm tra thêm. Với API cần Animal result, **extends Animal** là cách diễn đạt đúng.

### Bài 13 — PECS

Để đọc List<Dog> như Animal:

~~~java
static void inspect(
        java.util.List<? extends Animal> source) {
    for (Animal a : source) {
        System.out.println(a.name());
    }
}
~~~

Để thêm Dog vào container:

~~~java
static void append(
        java.util.List<? super Dog> target,
        Dog dog) {
    target.add(dog);
}
~~~

**Producer Extends** vì source cung cấp phần tử đọc ra; **Consumer Super** vì target nhận các Dog được ghi vào.

### Bài 14 — Java List mutable invariant

Nếu cho phép List<Dog> trở thành List<Animal>, caller có thể thêm một đối tượng **Cat implements Animal** vào danh sách đó. Khi đoạn code khác lấy phần tử theo kiểu Dog và gọi breed, invariant bị phá. Java từ chối phép gán để ngăn đường mutation không an toàn.

### Bài 15 — Chữ ký mapValues

**? super T** ở đầu vào: mapper có thể nhận T hoặc loại rộng hơn; khi mapValues đưa giá trị T vào, lời gọi luôn hợp lệ. **? extends R** ở đầu ra: mapper có thể trả R hoặc subtype, nên giá trị luôn có thể thêm vào List<R>.

Nếu thay thành Function<? extends T,? super R>, input có thể nhận quá hẹp, output có thể trả quá rộng; cả hai đều đi ngược nhu cầu của mapValues.

### Bài 16 — compose và andThen

Cả hai đều có thể dùng:

~~~java
java.util.function.Function<Dog, String> first =
    normalize.andThen(displayName);

java.util.function.Function<Dog, String> second =
    displayName.compose(normalize);
~~~

**normalize** trả Dog, **displayName** chấp nhận Animal (supertype của Dog), nên kiểu trung gian tương thích. Hai kết quả đều mang kiểu ý niệm **Dog → String**. Thứ tự thực thi là normalize trước, displayName sau.

### Bài 17 — Generic constraint

T không mang giả định rằng có field name. Nếu muốn đọc field đó, cần ràng buộc:

~~~typescript
function getName<T extends { name: string }>(
  value: T
): string {
  return value.name;
}
~~~

Một kiểu thiếu name sẽ bị từ chối ở compile time nếu không ép kiểu sai. JSON từ ngoài vẫn cần validation runtime.

### Bài 18 — Comparator do caller cung cấp

Không có một quan hệ thứ tự duy nhất cho mọi T. Hàm có thể nhận:

~~~typescript
type Compare<T> = (left: T, right: T) => number;

function maximum<T>(
  left: T, right: T, compare: Compare<T>
): T {
  return compare(left, right) >= 0
    ? left
    : right;
}
~~~

Caller quyết định kiểu nào được xếp trước. Comparator cần hợp đồng nhất quán; không nên mặc định mọi object đều có toán tử **greater-than** mang ý nghĩa domain.

### Bài 19 — ReadonlyArray và Cell

ReadonlyArray<Dog> được dùng để đọc như ReadonlyArray<Animal> vì mọi Dog đều có field của Animal và người dùng không được thêm một Animal không phải Dog qua API chỉ đọc đó.

Cell<T> vừa **trả T** qua get (covariance) vừa **nhận T** qua set (contravariance), nên thông thường là **invariant** khi kiểm tra function-valued properties trong TypeScript strict. Nếu gán Cell<Dog> thành Cell<Animal>, caller có thể set một Animal không phải Dog.

### Bài 20 — Mutable array aliasing

Nếu một **Animal[] alias** chỉ vào **Dog[]**, có thể thêm một Animal chỉ có name. Khi đọc phần tử ấy như Dog, truy cập breed có thể cho undefined và lời gọi phương thức string sau đó ném lỗi. ReadonlyArray ngăn việc push qua **góc nhìn readonly**, nhưng không ngăn alias mutable khác sửa cùng mảng và không tự deep-freeze các phần tử.

### Bài 21 — unknown và decoder

**as Dog** không tạo field breed hay đổi number thành string. Một decoder tối thiểu:

~~~typescript
type Dog = Readonly<{ name: string; breed: string }>;

function decodeDog(raw: unknown): Dog {
  if (raw === null || typeof raw !== "object") {
    throw new Error("Không phải object");
  }
  const item = raw as Record<string, unknown>;
  if (typeof item.name !== "string" ||
      item.name.trim() === "" ||
      typeof item.breed !== "string" ||
      item.breed.trim() === "") {
    throw new Error("Dog không hợp lệ");
  }
  return { name: item.name, breed: item.breed };
}
~~~

Ở một hệ thống thật, thêm các quy tắc domain (enum breed, độ dài, nguồn/actor, version) theo nhu cầu. Kiểu Dog ở compile time không thể xác thực payload HTTP.

### Bài 22 — Hàm trả never

Trong TypeScript, hàm **() => never** thường có thể được dùng khi một chỗ gọi yêu cầu **() => Animal** do never không tạo ra giá trị sai kiểu. Nhưng **không có nghĩa nó sẽ trả một Animal**; hàm có thể luôn ném exception hoặc chạy vô hạn. Đây là ví dụ cho thấy **subtyping của kiểu kết quả không hứa termination**.

### Bài 23 — Java type erasure

Ở runtime, phần lớn type arguments generic không tồn tại dưới dạng có thể kiểm tra với instanceof. **List<String>** và **List<Integer>** thường có cùng runtime class khi cùng implementation ArrayList. **instanceof List<?>** chỉ xác định object là List; muốn biết nội dung là String phải kiểm tra **từng phần tử** hoặc dùng decoder của thư viện JSON có thông tin type token/descriptor phù hợp.

### Bài 24 — Kiểu hàm và side effect

Hai hàm có cùng kiểu **Order → Money** nhưng Java/TypeScript thông thường không thể phân biệt hàm thuần với hàm gọi HTTP chỉ bằng chữ ký đó. Thiết kế rõ hơn:

~~~text
Application shell:
  rateSnapshot = exchangeRateGateway.load(...)
  policySnapshot = loadTrustedPolicy(...)
  order = validate(rawOrder)

Pure core:
  quote = calculateMoney(order, rateSnapshot, policySnapshot)

Shell:
  audit, persist, publish event nếu hợp đồng yêu cầu
~~~

Nếu gateway có timeout, trả lỗi có kiểu hoặc xử lý exception/retry ở shell. Core nhận snapshot đã chốt, không query lại ở mỗi bước tính toán.

### Bài 25 — Generic create không đủ thông tin

Một hàm **create<T>():T** không có đầu vào không biết **constructor, dữ liệu khởi tạo hoặc hợp đồng của T**. Trong Java còn có type erasure; trong TypeScript generic T không tồn tại như runtime constructor.

Nếu muốn tạo T từ factory:

~~~typescript
function create<T>(factory: () => T): T {
  return factory();
}
~~~

Nếu muốn decode JSON thành T:

~~~typescript
function decode<T>(
  raw: unknown,
  decoder: (value: unknown) => T
): T {
  return decoder(raw);
}
~~~

**Factory** được giao khả năng tạo object; **decoder** phải kiểm tra dữ liệu đã có. Hai nhiệm vụ không nên bị gộp thành một generic cast.

### Bài 26 — Thiết kế API cuối bài

Một phương án TypeScript:

~~~typescript
type Animal = Readonly<{ name: string }>;
type Dog = Readonly<{ name: string; breed: string }>;
type Predicate<T> = (value: T) => boolean;

function filterDogs(
  dogs: ReadonlyArray<Dog>,
  rule: Predicate<Dog>
): Dog[] {
  return dogs.filter(rule);
}

function labelDogs(
  dogs: ReadonlyArray<Dog>,
  label: (animal: Animal) => string
): string[] {
  return dogs.map(label);
}

const hasName: Predicate<Animal> =
  animal => animal.name.trim().length > 0;
const isShiba: Predicate<Dog> =
  dog => dog.breed === "Shiba";

const dogs: ReadonlyArray<Dog> = [
  { name: "Milo", breed: "Shiba" },
  { name: "Luna", breed: "Husky" }
];

const named = filterDogs(dogs, hasName);
const shibas = filterDogs(dogs, isShiba);
const labels = labelDogs(dogs, a => a.name);
~~~

Ở đây **Predicate<Animal>** dùng an toàn trong vị trí **Predicate<Dog>** dưới TypeScript strict, vì nó xử lý mọi Dog. Hàm label nhận Animal cũng an toàn khi map trên Dog. ReadonlyArray không cho code sửa danh sách qua tham số; **decoder** vẫn cần đứng ở boundary trước khi xây dogs từ JSON.

Một chữ ký Java 8:

~~~java
static List<Dog> filterDogs(
    List<Dog> dogs,
    Predicate<? super Dog> rule
);

static List<String> labelDogs(
    List<Dog> dogs,
    Function<? super Dog, ? extends String> label
);
~~~

Đây là **các chữ ký mô tả thiết kế**, không phải Java source chạy độc lập vì chưa có thân phương thức/import. Predicate<? super Dog> chấp nhận predicate chung cho Animal hoặc riêng cho Dog. Function<? super Dog, ? extends String> chấp nhận Function<Animal,String> và tạo kết quả String. Nếu không cần việc trả subtype của String (String là final), có thể chỉ dùng **Function<? super Dog,String>**; việc thêm wildcard chỉ có ích khi thật sự diễn đạt một quan hệ cần thiết.

Tối thiểu nên kiểm thử:

1. Một **Predicate<Animal>** chọn Dog đúng theo field Animal.
2. Một **Predicate<Dog>** chọn Dog đúng theo breed.
3. Một hàm nhận Animal **map được mọi Dog** thành nhãn.
4. Danh sách rỗng trả **danh sách rỗng** mà không lỗi.
5. JSON có breed kiểu number bị **decoder từ chối**.
6. JSON thiếu name/breed hoặc chuỗi rỗng bị **decoder từ chối**.
7. Input collection **không bị sửa** sau filter/map.
8. Callback ném lỗi được **truyền ra hoặc xử lý theo hợp đồng**, không nuốt thành dữ liệu giả.
9. Khi dùng policy snapshot theo request, hai lời gọi trên cùng snapshot có quyết định nhất quán nếu callback thuần túy.
10. Các phép gán callback cố tình sai kiểu bị compiler từ chối trong cấu hình strict/Java generics phù hợp.

Điểm cần nhớ: **variance làm chữ ký linh hoạt hơn mà vẫn giữ quan hệ kiểu; validation và đặc tả nghiệp vụ bảo vệ ý nghĩa của dữ liệu**.

## 22. Tổng kết: tổng quát vừa đủ, an toàn theo chiều dữ liệu

### 22.1. Bản đồ tư duy

~~~mermaid
flowchart TD
    A["Kiểu hàm A → B"] --> B["Subtyping và substitutability"]
    B --> C["Input: contravariant"]
    B --> D["Output: covariant"]
    C --> E["TypeScript strict function properties"]
    C --> F["Java ? super T"]
    D --> G["Factory / Supplier output"]
    D --> H["Java ? extends R"]
    E --> I["Generic HOF / map / filter"]
    F --> I
    G --> I
    H --> I
    I --> J["Parametricity + constraints"]
    J --> K["Runtime validation"]
    J --> L["Effects và domain invariants"]
    K --> M["API rõ, kiểm thử được"]
    L --> M
~~~

### 22.2. Bảng ghi nhớ khi chuyển từ TypeScript sang Java

| Nhu cầu | TypeScript strict | Java 8+ |
| --- | --- | --- |
| Hàm xử lý Dog | (dog: Dog) => void | Consumer<Dog> |
| Dùng hàm xử lý Animal ở nơi nhận Dog | Gán Handler<Animal> sang Handler<Dog> (function type) | Consumer<? super Dog> |
| Factory cần Animal nhưng trả Dog | Factory<Dog> sang Factory<Animal> | Supplier<? extends Animal> |
| Mapper nhận Dog/trả Animal | (Dog) => Animal, thay được bằng (Animal) => Dog | Function<? super Dog, ? extends Animal> |
| Đọc danh sách subtype | ReadonlyArray<Animal> từ ReadonlyArray<Dog> | List<? extends Animal> |
| Thêm Dog vào danh sách | Writer/Sink<Dog> phù hợp | List<? super Dog> |
| Dữ liệu vừa đọc vừa ghi | Cell<T> thường invariant nếu dùng function properties | List<T> invariant |
| Giới hạn runtime type | Kiểu TS bị loại ở JS runtime | Java generic type erasure |
| Callback an toàn về side effects | Không tự bảo đảm | Không tự bảo đảm |

Các so sánh này nêu **mục tiêu và quan hệ thay thế**; từng ngôn ngữ có ngoại lệ kỹ thuật như **method bivariance của TypeScript** hoặc type inference/rules cho overloads của Java. Hãy đọc chữ ký API thực, không suy luận một cách mù quáng từ bảng.

### 22.3. Checklist trước khi phát hành một HOF generic

1. **Kiểu đầu vào:** Callback thực sự chấp nhận mọi giá trị caller có thể đưa vào?
2. **Kiểu đầu ra:** Kết quả bảo đảm ít nhất mức caller cần?
3. **Variance:** Trong TS strict đã xem function property/method exception? Trong Java đã đặt super/extends đúng chiều?
4. **Generic constraints:** Có đòi field/operation mà T chưa được ràng buộc?
5. **Mutation:** Một collection có bị chia sẻ giữa các kiểu phần tử không tương thích?
6. **Snapshot:** Readonly/covariant view có còn alias mutable từ nơi khác?
7. **Null/unknown:** Dữ liệu đầu vào có thực sự đáp ứng kiểu sau decode không?
8. **Type erasure:** Có nhầm type parameter với thông tin runtime để validate hoặc tạo object?
9. **Lỗi:** Những exception, Result hoặc Promise có được mô hình tường minh theo yêu cầu?
10. **Effects:** Callback có đọc clock/network, sửa state, dùng chung tài nguyên hay không?
11. **Test:** Có test cho gán đúng/sai ở compile time và kết quả thật ở runtime?
12. **Domain:** Bảo đảm nghiệp vụ đã được kiểm tra ngoài sự tương thích kiểu?
13. **Tính dễ hiểu:** Mức tổng quát mang lại ích lợi thực tế hay chỉ tạo thêm lớp abstraction?

### 22.4. Năm nguyên tắc rút gọn

**Một:** Kiểu hàm **A → B** nói hàm nhận A và trả B, không tự nói hàm pure, total, nhanh hoặc không lỗi.

**Hai:** Muốn thay một callback an toàn, hãy nghĩ **nhận rộng hơn và trả hẹp hơn**. Đó là bản chất của **contravariance input và covariance output**.

**Ba:** **Java generic invariance** không phủ định luật kiểu hàm. Java dùng **bounded wildcard ở nơi sử dụng**, đặc biệt **Function<? super T, ? extends R>**, để mở rộng hợp đồng cho đúng nhu cầu.

**Bốn:** Sự tổng quát có giới hạn. Một T không có sẵn tất cả field, constructor, thứ tự so sánh hay decoder; muốn thêm khả năng, phải dùng **constraints, callbacks, factories, comparators hoặc runtime metadata**.

**Năm:** Hệ kiểu là một **hàng rào có giá trị**, không phải lớp bảo vệ duy nhất. Runtime validation, ownership/immutability, ranh giới effects và kiểm thử mới giúp hệ thống thực hiện đúng điều đã hứa.

### 22.5. Kết luận

**Kiểu hàm và quan hệ biến thiên** cho ta một cách suy luận có nguyên tắc về những nơi callback có thể được truyền: **đầu vào nên chấp nhận đủ rộng, đầu ra nên cam kết đủ cụ thể**. TypeScript thể hiện điều này trực tiếp trong function types khi kiểm tra strict; Java khai thác nó qua **functional interfaces, generics và ? super / ? extends** ở chữ ký sử dụng. Những quy tắc này giúp viết hàm bậc cao và pipeline có thể tái sử dụng mà không cần ép kiểu nguy hiểm.

Nhưng **tổng quát không phải vô hạn**. Kiểu T không bảo đảm có thể so sánh, tạo mới, serialize, decode hay xử lý mọi bất biến nghiệp vụ. Một callback đúng kiểu vẫn có thể có side effect, throw, trả dữ liệu sai hoặc đọc thông tin đã lỗi thời. Lựa chọn thiết kế tốt nhất là **tổng quát vừa đủ ở điểm biến thiên thực sự**, dùng dữ liệu bất biến và kiểu rõ để suy luận, rồi kiểm chứng phần còn lại bằng **runtime validation, domain rules và test**.
